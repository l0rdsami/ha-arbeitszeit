from __future__ import annotations

import json
import logging
import uuid
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from enum import Enum
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_AUTO_STOP,
    DEFAULT_AWAY_DELAY,
    DETECTION_LOG_MAX,
    DETECTION_TICK_SECONDS,
    LEARNER_SAVE_MINUTES,
    OPT_AUTO_STOP,
    OPT_AWAY_DELAY,
    OPT_MODE,
    SIGNAL_DETECTION,
)
from .core import tracker
from .core.detection import (
    Calibration,
    DetectionConfig,
    DetectionState,
    Evaluation,
    LearnerState,
    RawSignals,
    RelearnPart,
    evaluate,
    learn,
    learn_laptop_inputs,
    make_sample,
    reset_learning,
)
from .core.model import (
    Absence,
    AbsenceKind,
    AbsenceSource,
    DetectionLogEntry,
    DetectionMode,
    Session,
    SessionKind,
    SessionSource,
    ShadowSession,
    TrackerSnapshot,
    TrackerState,
)
from .core.shadow import review_text
from .notifier import async_send, notify_script, spawn_send
from .store import LearnerStore

if TYPE_CHECKING:
    from collections.abc import Callable

    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

DETECTION_SOURCES = (
    "presence",
    "pc_online",
    "pc_agent",
    "power",
    "laptop_tracker",
    "monitors",
    "amp",
    "amp_music",
)
EINSATZ_OPTIONS = ("einsatz_alarm", "einsatz_end")
EINSATZ_EVENTS = (
    tracker.EventName.EINSATZ_STARTED,
    tracker.EventName.EINSATZ_ENDED,
    tracker.EventName.EINSATZ_CHECK,
)
UNKNOWN = ("unknown", "unavailable")
PERSON_UNKNOWN_AFTER = timedelta(minutes=10)
PERSON_UNKNOWN_REASON = "Person unbekannt – Grundlast lernt nicht"  # noqa: RUF001
PINS = {"base_w": "base_pinned", "sleep_delta_w": "sleep_delta_pinned"}
KVM_KEY = "kvm"
ADOPT_DROPS = (
    tracker.TimerName.AWAY,
    tracker.TimerName.AUTO_STOP,
    tracker.TimerName.DESK_RETURN,
)


def _picked(options: Any, keys: tuple[str, ...]) -> dict[str, str]:
    return {key: options[key] for key in keys if options.get(key)}


def configured_sources(options: Any) -> dict[str, str]:
    return _picked(options, DETECTION_SOURCES)


def einsatz_sensors(options: Any) -> dict[str, str]:
    return _picked(options, EINSATZ_OPTIONS)


def engine_wanted(options: Any) -> bool:
    return bool(configured_sources(options) or einsatz_sensors(options))


def detection_mode(options: Any) -> DetectionMode:
    return DetectionMode(options.get(OPT_MODE, DetectionMode.SHADOW))


def detection_signature(options: Any) -> tuple[Any, ...]:
    return (
        tuple(sorted(configured_sources(options).items())),
        tuple(sorted(einsatz_sensors(options).items())),
        options.get("person") or None,
        options.get("office_zone") or None,
        detection_mode(options),
        options.get(OPT_AWAY_DELAY, DEFAULT_AWAY_DELAY),
        options.get(OPT_AUTO_STOP, DEFAULT_AUTO_STOP),
        options.get("base_w"),
        options.get("sleep_delta_w"),
    )


def verdict_of(sig: tracker.Signals) -> str:
    if sig.pc_active:
        return "pc_aktiv"
    if sig.start_ok:
        return "arbeit"
    if None in (sig.at_desk, sig.laptop_in_use, sig.pc_active):
        return "unbekannt"
    return "keine_arbeit"


def signal_values(sig: tracker.Signals) -> dict[str, bool | None]:
    names = ("at_desk", "laptop_online", "laptop_in_use", "pc_active", "start_ok")
    return {name: getattr(sig, name) for name in names}


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _known(state: Any) -> str | None:
    return None if state is None or state.state in UNKNOWN else state.state


def _binary(state: Any) -> bool | None:
    return {"on": True, "off": False}.get(_known(state))


def _number(state: Any) -> float | None:
    try:
        return float(_known(state))
    except TypeError, ValueError:
        return None


def _home(state: Any) -> bool | None:
    value = _known(state)
    return None if value is None else value == "home"


def _json(state: Any) -> dict | None:
    try:
        parsed = json.loads(_known(state))
    except TypeError, ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _monitor_inputs(state: Any) -> dict[str, str] | None:
    parsed = _json(state)
    if parsed is None:
        return None
    return {str(k): str(v) for k, v in parsed.items() if k != KVM_KEY}


def _kvm(state: Any) -> str | None:
    if _known(state) is None:
        return None
    value = (_json(state) or {}).get(KVM_KEY)
    if value is None:
        value = state.attributes.get(KVM_KEY)
    value = str(value).lower()
    return value if value in ("pc", "laptop") else None


class Engine:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self.hass: HomeAssistant = runtime.hass
        options = runtime.entry.options
        self.sources = configured_sources(options)
        self.einsatz = einsatz_sensors(options)
        self.person: str | None = options.get("person") or None
        self.office_zone: str | None = options.get("office_zone") or None
        self._person_unknown_since: datetime | None = None
        self.extra_reasons: tuple[str, ...] = ()
        self.mode = detection_mode(options)
        self.signature = detection_signature(options)
        self.det_cfg = DetectionConfig(tz=runtime.tz)
        self.tracker_cfg = tracker.TrackerConfig(
            tz=runtime.tz,
            away_delay=timedelta(
                minutes=options.get(OPT_AWAY_DELAY, DEFAULT_AWAY_DELAY)
            ),
            auto_stop=timedelta(minutes=options.get(OPT_AUTO_STOP, DEFAULT_AUTO_STOP)),
        )
        self.snapshot = TrackerSnapshot()
        self.calib = self._file_calib = Calibration()
        self.learner = LearnerState()
        self.det_state = DetectionState()
        self.last: Evaluation | None = None
        self.verdict: str | None = None
        self._learner_store = LearnerStore(self.hass)
        self._timers: dict[str, Callable[[], None]] = {}
        self._due: Callable[[], None] | None = None
        self._unsubs: list[Callable[[], None]] = []
        self._started = False
        self._real_ids: set[str] = set()
        self._real_breaks: set[str] = set()

    @property
    def data(self):
        return self.runtime.data

    @property
    def live(self) -> bool:
        return self.mode is DetectionMode.LIVE

    @property
    def shadow(self) -> bool:
        return self.mode is DetectionMode.SHADOW

    @property
    def tracks_real_session(self) -> bool:
        sid = self.snapshot.open_session_id
        return sid is not None and any(s.id == sid for s in self.data.sessions)

    @property
    def reports_state(self) -> bool:
        return self.live or self.tracks_real_session

    async def async_start(self) -> None:
        options = self.runtime.entry.options
        self.calib, self.learner = await self._learner_store.async_load()
        self._file_calib = self.calib
        for option, flag in PINS.items():
            if options.get(option) is not None:
                self.calib = replace(
                    self.calib, **{option: float(options[option]), flag: True}
                )
        now = dt_util.utcnow()
        self.snapshot = self.data.snapshot or TrackerSnapshot()
        if self.live:
            self._reconcile()
        result = tracker.restore(
            self.snapshot,
            now,
            self.tracker_cfg,
            self._new_id,
            einsatz_alarm=self._einsatz("einsatz_alarm"),
        )
        self._started = True
        self._apply(result, now)
        self.runtime.refresh()
        self._evaluate(now)
        watched = [*self.sources.values(), *self.einsatz.values()]
        watched += [e for e in (self.person, self.office_zone) if e]
        self._unsubs += [
            async_track_state_change_event(self.hass, watched, self._on_event),
            async_track_time_interval(
                self.hass, self._on_event, timedelta(seconds=DETECTION_TICK_SECONDS)
            ),
        ]

    def _clear_timers(self) -> None:
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()

    async def async_stop(self) -> None:
        self._started = False
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._clear_timers()
        if self._due is not None:
            self._due()
            self._due = None
        await self.runtime.store.async_save()
        await self._save_learner()

    def _persistable(self) -> Calibration:
        return replace(
            self.calib,
            **{
                name: getattr(self._file_calib, name)
                for name, flag in PINS.items()
                if getattr(self.calib, flag)
            },
        )

    async def _save_learner(self) -> None:
        await self._learner_store.async_save(self._persistable(), self.learner)

    def monitor_serials(self) -> list[str]:
        return sorted(
            set(_monitor_inputs(self._source("monitors")) or {})
            | set(self.det_state.monitors)
            | set(self.calib.laptop_inputs)
            | set(self.calib.unusable_monitors)
        )

    def monitor_inputs(self) -> dict[str, str] | None:
        return _monitor_inputs(self._source("monitors")) or None

    async def relearn(self, part: RelearnPart) -> None:
        self.calib, self.learner = reset_learning(self.calib, self.learner, part)
        await self._save_learner()

    async def learn_laptop_inputs(self, before: dict[str, str]) -> bool:
        after = self.monitor_inputs()
        if after is None:
            return False
        learned = learn_laptop_inputs(self.calib, before, after)
        if learned == self.calib:
            return False
        self.calib = learned
        await self._save_learner()
        self._evaluate(dt_util.utcnow())
        return True

    def _get(self, entity_id: str | None) -> Any:
        return None if entity_id is None else self.hass.states.get(entity_id)

    def _source(self, key: str) -> Any:
        return self._get(self.sources.get(key))

    def _einsatz(self, key: str) -> bool | None:
        return _binary(self._get(self.einsatz.get(key)))

    def _read(self, at: datetime) -> RawSignals:
        monitors = self._source("monitors")
        person_home = _home(self._get(self.person))
        self._watch_person(at, person_home)
        has_tracker = "laptop_tracker" in self.sources
        return RawSignals(
            at=at,
            presence=_binary(self._source("presence")),
            laptop_trackers=(_home(self._source("laptop_tracker")),)
            if has_tracker
            else (),
            person_configured=self.person is not None,
            person_home=person_home,
            in_office_zone=self._in_office_zone(),
            agent_alive=_binary(self._source("pc_agent")),
            pc_online=_binary(self._source("pc_online")),
            power_w=_number(self._source("power")),
            denon_state=getattr(self._source("amp"), "state", None),
            denon_music_state=getattr(self._source("amp_music"), "state", None),
            kvm=_kvm(monitors),
            monitors=_monitor_inputs(monitors),
            einsatz_alarm=self._einsatz("einsatz_alarm"),
            einsatz_end=self._einsatz("einsatz_end"),
        )

    def _in_office_zone(self) -> bool | None:
        person, zone = self._get(self.person), self._get(self.office_zone)
        if zone is None or _known(person) is None:
            return None
        name = zone.attributes.get("friendly_name") or zone.name
        return person.state.casefold() == str(name).casefold()

    def _watch_person(self, at: datetime, person_home: bool | None) -> None:
        if self.person is None or person_home is not None:
            self._person_unknown_since = None
            self.extra_reasons = ()
            return
        since = self._person_unknown_since = self._person_unknown_since or at
        long_enough = at - since >= PERSON_UNKNOWN_AFTER
        self.extra_reasons = (PERSON_UNKNOWN_REASON,) if long_enough else ()

    @callback
    def _on_event(self, _event: Event | datetime) -> None:
        self._evaluate(dt_util.utcnow())

    def _evaluate(self, at: datetime) -> None:
        if not self._started:
            return
        raw = self._read(at)
        ev = self.last = evaluate(raw, self.det_cfg, self.calib, self.det_state)
        self.det_state = ev.state
        self._learn(raw, ev)
        verdict = verdict_of(ev.signals)
        if verdict != self.verdict:
            self.verdict = verdict
            self._log(at, verdict, signal_values(ev.signals))
        self._run(ev.signals, at)
        self._plan_next(at, ev)
        async_dispatcher_send(self.hass, SIGNAL_DETECTION)

    def _plan_next(self, at: datetime, ev: Evaluation) -> None:
        cfg, due = self.det_cfg, []
        if samples := ev.state.power:
            if samples[0][0] > at - cfg.power_window:
                due.append(samples[0][0] + cfg.power_window)
            elif len(samples) > 1:
                due.append(samples[1][0] + cfg.power_window)
        since = ev.state.kvm_laptop_since
        if since is not None and at - since < cfg.kvm_debounce:
            due.append(since + cfg.kvm_debounce)
        if self._due is not None:
            self._due()
            self._due = None
        if due and (when := min(due)) > at:
            self._due = async_track_point_in_utc_time(self.hass, self._on_due, when)

    @callback
    def _on_due(self, when: datetime) -> None:
        self._due = None
        self._evaluate(max(dt_util.utcnow(), when))

    def _learn(self, raw: RawSignals, ev: Evaluation) -> None:
        result = learn(self.calib, self.learner, make_sample(raw, ev), self.det_cfg)
        if result.learner.last_at != self.learner.last_at:
            self._learner_store.schedule_save(
                lambda: (self._persistable(), self.learner), LEARNER_SAVE_MINUTES * 60
            )
        self.calib, self.learner = result.calib, result.learner
        if result.notice:
            self._notify(result.notice)

    def _notify(self, message: str) -> None:
        title, entry = "Arbeitszeit: Erkennung", self.runtime.entry

        async def send() -> None:
            if await async_send(
                self.hass, entry, title, message, {"channel": "Arbeitszeit"}
            ):
                return
            if notify_script(entry) is not None:
                return
            try:
                await self.hass.services.async_call(
                    "persistent_notification",
                    "create",
                    {
                        "title": title,
                        "message": message,
                        "notification_id": "arbeitszeit_calibration",
                    },
                )
            except Exception:
                _LOGGER.warning("Could not send the notice: %s", message)

        spawn_send(self.hass, entry, send(), "notice")

    @staticmethod
    def _new_id() -> str:
        return uuid.uuid4().hex

    def _run(self, event: tracker.Event, at: datetime) -> list[tracker.Effect]:
        pending, effects = [event], []
        while pending:
            result = tracker.step(
                self.snapshot, pending.pop(0), self.tracker_cfg, self._new_id
            )
            effects += result.effects
            pending += self._apply(result, at)
        return effects

    def manual_start(self, start: datetime) -> str | None:
        at = dt_util.utcnow()
        effects = self._run(tracker.ManualStart(at, start), at)
        opened = (e for e in effects if isinstance(e, tracker.OpenSession))
        return next((e.session_id for e in opened), None)

    def manual_stop(self, end: datetime) -> bool:
        at = dt_util.utcnow()
        effects = self._run(tracker.ManualStop(at, end), at)
        return any(isinstance(e, tracker.CloseSession) for e in effects)

    def _action(self, kind: tracker.ActionKind, **extra: Any) -> list[tracker.Effect]:
        at = dt_util.utcnow()
        return self._run(tracker.UserAction(kind, at, **extra), at)

    @staticmethod
    def _logged(effects: list[tracker.Effect], kind: str) -> bool:
        return any(isinstance(e, tracker.Log) and e.kind == kind for e in effects)

    def confirm_einsatz(self, alarm_at: datetime) -> str:
        effects = self._action(tracker.ActionKind.CONFIRM_EINSATZ, alarm_at=alarm_at)
        if any(isinstance(e, tracker.ConfirmEinsatz) for e in effects):
            return "confirmed"
        return "no_match" if self._logged(effects, "einsatz_no_match") else "noop"

    def user_action(
        self, kind: tracker.ActionKind, break_id: str | None = None
    ) -> bool:
        sid = self.snapshot.open_session_id
        manual = any(
            s.id == sid and s.source is SessionSource.MANUAL for s in self.data.sessions
        )
        if kind is tracker.ActionKind.DISCARD and manual:
            kind = tracker.ActionKind.DELETE
        return not self._logged(self._action(kind, break_id=break_id), "ignored_action")

    def answer_break(self, break_id: str, deduct: bool) -> bool:
        if break_id not in self.snapshot.pending_breaks:
            return False
        kind = (
            tracker.ActionKind.BREAK_DEDUCT if deduct else tracker.ActionKind.BREAK_KEEP
        )
        self._action(kind, break_id=break_id)
        return True

    MARKED = ("sessions", "shadow_sessions", "detection_log", "absences")

    def checkpoint(self) -> tuple[Any, ...]:
        return (self.snapshot, *(getattr(self.data, n) for n in self.MARKED))

    def rollback(self, mark: tuple[Any, ...]) -> None:
        self.snapshot = self.data.snapshot = mark[0]
        vars(self.data).update(zip(self.MARKED, mark[1:], strict=True))
        self._clear_timers()
        for name, deadline in self.snapshot.timers.items():
            self._set_timer(name, deadline)

    def _reconcile(self) -> None:
        data, snap = self.data, self.snapshot
        manual = self.runtime.open_work()
        if snap.open_session_id is not None:
            running = next(
                (
                    s
                    for s in data.shadow_sessions
                    if s.session.id == snap.open_session_id and s.session.end is None
                ),
                None,
            )
            if running is None:
                return
            data.shadow_sessions = [s for s in data.shadow_sessions if s != running]
            if manual is None:
                data.sessions = [*data.sessions, running.session]
            else:
                self._adopt(manual)
        elif manual is not None and snap.state is TrackerState.IDLE:
            self._adopt(manual)
        else:
            return
        self.runtime.store.schedule_save()

    def _adopt(self, session: Session) -> None:
        snap = self.snapshot

        def kept(timers: dict) -> dict:
            return {n: d for n, d in timers.items() if n not in ADOPT_DROPS}

        self.snapshot = self.data.snapshot = replace(
            snap,
            state=TrackerState.WORKING,
            open_session_id=session.id,
            open_session_start=session.start,
            away_since=None,
            away_cause=None,
            asked_at=None,
            hold_away=None,
            timers=kept(snap.timers),
            timer_origins=kept(snap.timer_origins),
        )

    def _on_timer(self, name: str, deadline: datetime) -> None:
        self._timers.pop(name, None)
        at = max(dt_util.utcnow(), deadline)
        self._run(tracker.TimerFired(name, at), at)

    def _set_timer(self, name: str, deadline: datetime) -> None:
        self._cancel_timer(name)
        self._timers[name] = async_track_point_in_utc_time(
            self.hass, callback(lambda _when: self._on_timer(name, deadline)), deadline
        )

    def _cancel_timer(self, name: str) -> None:
        if cancel := self._timers.pop(name, None):
            cancel()

    def _apply(self, result: tracker.StepResult, at: datetime) -> list[tracker.Event]:
        data = self.data
        follow_up: list[tracker.Event] = []
        changed = False
        if self.shadow:
            self._real_ids = {s.id for s in data.sessions}
            self._real_breaks = {b.id for s in data.sessions for b in s.breaks}
        for effect in result.effects:
            match effect:
                case tracker.OpenSession():
                    self._open(effect)
                    changed = True
                case tracker.ConfirmEinsatz():
                    changed |= self._update(
                        effect.session_id, lambda s: replace(s, confirmed=True)
                    )
                case tracker.CloseSession() if self._find(effect.session_id):
                    self._close(effect)
                    changed = True
                case tracker.DiscardSession():
                    changed |= self._discard(effect.session_id)
                case tracker.AddBreak():
                    brk = effect.brk
                    self._update(
                        effect.session_id,
                        lambda s, brk=brk: replace(s, breaks=[*s.breaks, brk]),
                    )
                    changed = True
                case tracker.SetBreakStatus():
                    changed |= self._set_break_status(effect)
                case tracker.MarkBuerotag():
                    changed |= self._mark_buerotag(effect.day)
                case tracker.SetTimer():
                    self._set_timer(effect.name, effect.deadline)
                case tracker.CancelTimer():
                    self._cancel_timer(effect.name)
                case tracker.Emit():
                    follow_up += self._emit(effect, at)
                case tracker.Log():
                    self._log(at, effect.kind, _plain(effect.data))
        previous = self.snapshot
        self.snapshot = data.snapshot = result.snapshot
        if changed:
            self._save_now()
        elif result.snapshot != previous:
            self.runtime.store.schedule_save()
        if changed or result.snapshot != previous:
            self.runtime.refresh()
        return follow_up

    def _mark_buerotag(self, day: date) -> bool:
        data = self.data
        if any(a.date == day for a in data.absences):
            return False
        absence = Absence(
            uuid.uuid4().hex, day, AbsenceKind.BUEROTAG, AbsenceSource.ZONE
        )
        data.absences = sorted([*data.absences, absence], key=lambda a: a.date)
        self._notify(
            f"Bürotag erkannt: {day.strftime('%d.%m.')} zählt nicht. "
            "Rückgängig über die Abwesenheiten."
        )
        return True

    def _save_now(self) -> None:
        async def save() -> None:
            try:
                await self.runtime.store.async_save()
            except Exception:
                _LOGGER.exception("Could not save the detected sessions")

        self.runtime.entry.async_create_background_task(
            self.hass, save(), "arbeitszeit_save"
        )

    def _find(self, session_id: str) -> Session | None:
        data = self.data
        every = [s.session for s in data.shadow_sessions] + data.sessions
        return next((s for s in every if s.id == session_id), None)

    def _open(self, effect: tracker.OpenSession) -> None:
        data = self.data
        session = Session(
            effect.session_id,
            effect.kind,
            effect.start,
            source=effect.source,
            confirmed=effect.confirmed,
        )
        if self.shadow and effect.kind is SessionKind.WORK:
            data.shadow_sessions = [*data.shadow_sessions, ShadowSession(session)]
        else:
            data.sessions = [*data.sessions, session]

    def _update(self, session_id: str, change: Callable[[Session], Session]) -> bool:
        data = self.data
        for i, shadow in enumerate(data.shadow_sessions):
            if shadow.session.id == session_id:
                data.shadow_sessions = [*data.shadow_sessions]
                data.shadow_sessions[i] = replace(
                    shadow, session=change(shadow.session)
                )
                return True
        for i, session in enumerate(data.sessions):
            if session.id == session_id:
                data.sessions = [*data.sessions]
                data.sessions[i] = change(session)
                return True
        return False

    def _close(self, effect: tracker.CloseSession) -> None:
        if effect.end <= self._find(effect.session_id).start:
            self._discard(effect.session_id)
            return
        self._update(effect.session_id, lambda s: replace(s, end=effect.end))
        if not self.shadow:
            return
        data = self.data
        for i, shadow in enumerate(data.shadow_sessions):
            if shadow.session.id != effect.session_id:
                continue
            closed = replace(shadow, cause=effect.reason.value)
            data.shadow_sessions = [*data.shadow_sessions]
            data.shadow_sessions[i] = closed
            session = closed.session
            self.hass.bus.async_fire(
                "arbeitszeit_shadow_review",
                _plain(
                    {
                        "session_id": session.id,
                        "start": session.start,
                        "end": session.end,
                        "breaks": [
                            {"start": b.start, "end": b.end} for b in session.breaks
                        ],
                        "text": review_text(closed, self.runtime.tz),
                    }
                ),
            )

    def _discard(self, session_id: str) -> bool:
        data = self.data
        before = len(data.shadow_sessions) + len(data.sessions)
        data.shadow_sessions = [
            s for s in data.shadow_sessions if s.session.id != session_id
        ]
        data.sessions = [s for s in data.sessions if s.id != session_id]
        return len(data.shadow_sessions) + len(data.sessions) != before

    def _set_break_status(self, effect: tracker.SetBreakStatus) -> bool:
        owner = next(
            (
                s
                for s in self.data.sessions
                if any(b.id == effect.break_id for b in s.breaks)
            ),
            None,
        )
        return owner is not None and self._update(
            owner.id,
            lambda s: replace(
                s,
                breaks=[
                    replace(b, status=effect.status) if b.id == effect.break_id else b
                    for b in s.breaks
                ],
            ),
        )

    def _emit(self, effect: tracker.Emit, at: datetime) -> list[tracker.Event]:
        payload = effect.payload
        real = (
            payload.get("session_id") or self.snapshot.open_session_id
        ) in self._real_ids or payload.get("break_id") in self._real_breaks
        if not self.shadow or effect.event in EINSATZ_EVENTS or real:
            self.hass.bus.async_fire(
                f"arbeitszeit_{effect.event.value}", _plain(payload)
            )
            return []
        if effect.event is tracker.EventName.BREAK_QUESTION:
            return [
                tracker.UserAction(
                    tracker.ActionKind.BREAK_KEEP, at, break_id=str(payload["break_id"])
                )
            ]
        return []

    def _log(self, at: datetime, verdict: str, signals: dict[str, Any]) -> None:
        data = self.data
        entry = DetectionLogEntry(
            at,
            verdict,
            {
                k: v if v is None or isinstance(v, bool | int | float | str) else str(v)
                for k, v in signals.items()
            },
            self.mode,
        )
        data.detection_log = [*data.detection_log, entry][-DETECTION_LOG_MAX:]
        self.runtime.store.schedule_save()
