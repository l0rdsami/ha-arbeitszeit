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
    BreakStatus,
    DetectionLogEntry,
    Discarded,
    EinsatzPhase,
    Session,
    SessionKind,
    SessionSource,
    TrackerSnapshot,
    TrackerState,
)
from .notifier import spawn_send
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
UNKNOWN = ("unknown", "unavailable")
PERSON_UNKNOWN_AFTER = timedelta(minutes=10)
PERSON_UNKNOWN_REASON = "Person unbekannt – Grundlast lernt nicht"
PINS = {"base_w": "base_pinned", "sleep_delta_w": "sleep_delta_pinned"}
KVM_KEY = "kvm"
ADOPT_DROPS = (
    tracker.TimerName.AWAY,
    tracker.TimerName.AUTO_STOP,
    tracker.TimerName.DESK_RETURN,
)

SESSION_TIMERS = (*ADOPT_DROPS, tracker.TimerName.CHECK)
SESSION_FIELDS = (
    "state",
    "away_since",
    "away_cause",
    "asked_at",
    "hold_away",
    "desk_floor",
)


def picked(options: Any, keys: tuple[str, ...]) -> dict[str, str]:
    return {key: options[key] for key in keys if options.get(key)}


def engine_wanted(options: Any) -> bool:
    return bool(picked(options, DETECTION_SOURCES) or picked(options, EINSATZ_OPTIONS))


def detection_signature(options: Any) -> tuple[Any, ...]:
    return (
        tuple(sorted(picked(options, DETECTION_SOURCES).items())),
        tuple(sorted(picked(options, EINSATZ_OPTIONS).items())),
        options.get("person") or None,
        options.get("office_zone") or None,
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


def _plain(data: dict[str, Any]) -> dict[str, Any]:
    return {
        k: v.astimezone(UTC).isoformat()
        if isinstance(v, datetime)
        else v.value
        if isinstance(v, Enum)
        else v
        for k, v in data.items()
    }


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


def _monitors(state: Any) -> tuple[dict[str, str] | None, str | None]:
    if _known(state) is None:
        return None, None
    try:
        parsed = json.loads(state.state)
    except ValueError:
        parsed = None
    if not isinstance(parsed, dict):
        parsed = None
    kvm = (parsed or {}).get(KVM_KEY)
    kvm = str(state.attributes.get(KVM_KEY) if kvm is None else kvm).lower()
    inputs = (
        None
        if parsed is None
        else {str(k): str(v) for k, v in parsed.items() if k != KVM_KEY}
    )
    return inputs, kvm if kvm in ("pc", "laptop") else None


def _until(s: Session, end: datetime) -> Session:
    breaks = [replace(b, end=min(b.end, end)) for b in s.breaks if b.start < end]
    return replace(s, end=min(s.end or end, end), breaks=breaks)


class Engine:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self.hass: HomeAssistant = runtime.hass
        options = runtime.entry.options
        self.sources = picked(options, DETECTION_SOURCES)
        self.einsatz = picked(options, EINSATZ_OPTIONS)
        self.person: str | None = options.get("person") or None
        self.office_zone: str | None = options.get("office_zone") or None
        self._person_unknown_since: datetime | None = None
        self.extra_reasons: tuple[str, ...] = ()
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
        self._held: list[tracker.Emit] = []
        self._started = False
        self._paused = False

    @property
    def data(self):
        return self.runtime.data

    def reasons(self) -> list[str]:
        found = self.last.reasons if self.last else ()
        return [*found, *self.extra_reasons]

    @property
    def start_paused(self) -> bool:
        snap, ev = self.snapshot, self.last
        return bool(
            ev
            and ev.signals.start_ok
            and snap.state is TrackerState.IDLE
            and snap.rearm_required
            and snap.einsatz.phase is EinsatzPhase.NONE
        )

    @property
    def tracks_real_session(self) -> bool:
        sid = self.snapshot.open_session_id
        return sid is not None and any(
            s.id == sid and s.end is None for s in self.data.sessions
        )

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
        self._reconcile()
        result = tracker.restore(
            self.snapshot,
            now,
            self.tracker_cfg,
            lambda: uuid.uuid4().hex,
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
            set(_monitors(self._source("monitors"))[0] or {})
            | set(self.det_state.monitors)
            | set(self.calib.laptop_inputs)
            | set(self.calib.unusable_monitors)
        )

    def monitor_inputs(self) -> dict[str, str] | None:
        return _monitors(self._source("monitors"))[0] or None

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

    def _state_or(self, key: str, unconfigured: str) -> str | None:
        if key not in self.sources:
            return unconfigured
        return getattr(self._source(key), "state", None)

    def _einsatz(self, key: str) -> bool | None:
        return _binary(self._get(self.einsatz.get(key)))

    def _read(self, at: datetime) -> RawSignals:
        monitors, kvm = _monitors(self._source("monitors"))
        person_home = _home(self._get(self.person))
        self._watch_person(at, person_home)
        return RawSignals(
            at=at,
            presence=_binary(self._source("presence")),
            presence_since=getattr(self._source("presence"), "last_changed", None),
            laptop_home=_home(self._source("laptop_tracker")),
            person_configured=self.person is not None,
            person_home=person_home,
            in_office_zone=self._in_office_zone(),
            agent_alive=_binary(self._source("pc_agent")),
            pc_online=_binary(self._source("pc_online")),
            power_w=_number(self._source("power")),
            denon_state=self._state_or("amp", "off"),
            denon_music_state=self._state_or("amp_music", "idle"),
            kvm=kvm,
            monitors=monitors,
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
        if (paused := self.start_paused) != self._paused:
            self._paused = paused
            self.runtime.refresh()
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
        if ev.desk_due is not None:
            due.append(ev.desk_due)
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
        spawn_send(
            self.hass,
            self.runtime.entry,
            "notice",
            message,
            {"channel": "Arbeitszeit"},
            "Arbeitszeit: Erkennung",
        )

    def _run(
        self, event: tracker.Event, at: datetime, hold: bool = False
    ) -> tuple[tracker.Effect, ...]:
        result = tracker.step(
            self.snapshot,
            event,
            self.tracker_cfg,
            lambda: uuid.uuid4().hex,
            self._covered,
        )
        self._apply(result, at, hold)
        return result.effects

    def _covered(self, start: datetime) -> datetime:
        ends = [
            s.end
            for s in self.data.sessions
            if s.kind is SessionKind.WORK and s.end and s.end > start
        ]
        return max([start, *ends])

    def manual_start(self, start: datetime) -> str | None:
        effects = self._action(tracker.ActionKind.MANUAL_START, moment=start)
        opened = (e for e in effects if isinstance(e, tracker.OpenSession))
        return next((e.session_id for e in opened), None)

    def manual_stop(self, end: datetime) -> bool:
        effects = self._action(tracker.ActionKind.MANUAL_STOP, moment=end)
        return any(isinstance(e, tracker.CloseSession) for e in effects)

    def _action(
        self, kind: tracker.ActionKind, **extra: Any
    ) -> tuple[tracker.Effect, ...]:
        at = dt_util.utcnow()
        return self._run(tracker.UserAction(kind, at, **extra), at, hold=True)

    @staticmethod
    def _logged(effects, kind: str) -> bool:
        return any(isinstance(e, tracker.Log) and e.kind == kind for e in effects)

    def confirm_einsatz(self, alarm_at: datetime) -> str:
        effects = self._action(tracker.ActionKind.CONFIRM_EINSATZ, moment=alarm_at)
        if any(isinstance(e, tracker.ConfirmEinsatz) for e in effects):
            return "confirmed"
        return "no_match" if self._logged(effects, "einsatz_no_match") else "noop"

    def put_session(self, edited: Session) -> None:
        self.data.sessions = [
            edited if s.id == edited.id else s for s in self.data.sessions
        ]

    def end_einsatz(self, end: datetime) -> bool:
        effects = self._action(tracker.ActionKind.EINSATZ_ENDED, moment=end)
        return any(isinstance(e, tracker.CloseSession) for e in effects)

    def user_action(
        self,
        kind: tracker.ActionKind,
        break_id: str | None = None,
        session_id: str | None = None,
        asked: int | None = None,
    ) -> bool:
        sid = self.snapshot.open_session_id
        manual = any(
            s.id == sid and s.source is SessionSource.MANUAL for s in self.data.sessions
        )
        if kind is tracker.ActionKind.DISCARD and manual and session_id in (None, sid):
            kind = tracker.ActionKind.DELETE
        effects = self._action(
            kind, break_id=break_id, session_id=session_id, asked=asked
        )
        return not self._logged(effects, "ignored_action")

    def discard_tapped(self, session_id: str) -> bool:
        before = next((s for s in self.data.sessions if s.id == session_id), None)
        snapshot = self.snapshot
        done = self.user_action(tracker.ActionKind.DISCARD, session_id=session_id)
        if done and before is not None:
            self.data.last_discard = Discarded(before, dt_util.utcnow(), snapshot)
        return done

    def revive(self, session: Session, live: bool = True) -> None:
        self.data.sessions = [*self.data.sessions, session]
        if live:
            self._adopt(session)
        snap = self.snapshot
        waiting = tuple(
            b.id
            for b in session.breaks
            if b.status is BreakStatus.PENDING and b.id not in snap.pending_breaks
        )
        self.snapshot = self.data.snapshot = replace(
            snap,
            rearm_required=snap.rearm_required and not live,
            pending_breaks=(*snap.pending_breaks, *waiting),
            break_sessions={
                **snap.break_sessions,
                **dict.fromkeys(waiting, session.id),
            },
        )
        if live and (old := self.data.last_discard.snapshot) is not None:
            timers = {n: d for n, d in old.timers.items() if n in SESSION_TIMERS}
            origins = {n: d for n, d in old.timer_origins.items() if n in timers}
            self.snapshot = self.data.snapshot = replace(
                self.snapshot,
                **{name: getattr(old, name) for name in SESSION_FIELDS},
                timers={**self.snapshot.timers, **timers},
                timer_origins={**self.snapshot.timer_origins, **origins},
            )
            for name, deadline in timers.items():
                self._set_timer(name, deadline)
        self.data.last_discard = None

    def answer_break(self, break_id: str, deduct: bool) -> bool:
        if break_id not in self.snapshot.pending_breaks:
            return False
        kind = (
            tracker.ActionKind.BREAK_DEDUCT if deduct else tracker.ActionKind.BREAK_KEEP
        )
        self._action(kind, break_id=break_id)
        return True

    def edit_open(self, edited: Session) -> None:
        sessions = [edited if s.id == edited.id else s for s in self.data.sessions]
        self.data.sessions = sessions
        self.snapshot = self.data.snapshot = replace(
            self.snapshot,
            open_session_start=edited.start,
            open_session_source=edited.source,
        )
        if edited.end is not None:
            self._action(tracker.ActionKind.MANUAL_STOP, moment=edited.end)

    def recut(
        self,
        sessions: list[Session],
        snapshot: tracker.TrackerSnapshot,
        pieces: dict[str, list[Session]],
    ) -> None:
        sid = self.snapshot.open_session_id
        runs = self.tracks_real_session and sid in pieces
        left = pieces[sid] if runs else []
        if runs and (away := snapshot.away_since):
            here = [p for p in left if p.start < away]
            if not (here and here[-1] is left[-1] and left[-1].end is None):
                here = [_until(p, away) for p in here]
                if here:
                    here[-1] = replace(here[-1], id=sid)
                gone = {p.id for p in left}
                sessions = [s for s in sessions if s.id not in gone] + here
                left = here
        self.data.sessions = sessions
        self.snapshot = self.data.snapshot = snapshot
        if not runs:
            return
        if left:
            self.edit_open(left[-1])
        else:
            start = self.snapshot.open_session_start
            self._action(tracker.ActionKind.MANUAL_STOP, moment=start)

    def edit_call(self, edited: Session) -> None:
        self.put_session(edited)
        snap = self.snapshot
        call = next(
            (c for c in snap.calls if c.session_id == edited.id and c.ended_at is None),
            None,
        )
        if call is not None and snap.einsatz.phase is EinsatzPhase.PENDING:
            cut = None if edited.start == call.alarm_at else edited.start
            einsatz = replace(snap.einsatz, cut_at=cut)
            self.snapshot = self.data.snapshot = replace(snap, einsatz=einsatz)

    def release(self) -> None:
        held, self._held = self._held, []
        for effect in held:
            self._emit(effect)
        self.runtime.refresh()

    MARKED = ("sessions", "detection_log", "absences", "last_discard")

    def checkpoint(self) -> tuple[Any, ...]:
        return (self.snapshot, *(getattr(self.data, n) for n in self.MARKED))

    def rollback(self, mark: tuple[Any, ...]) -> None:
        self.snapshot = self.data.snapshot = mark[0]
        vars(self.data).update(zip(self.MARKED, mark[1:], strict=True))
        self._held.clear()
        self._clear_timers()
        for name, deadline in self.snapshot.timers.items():
            self._set_timer(name, deadline)

    def _reconcile(self) -> None:
        snap = self.snapshot
        sid, manual = snap.open_session_id, self.runtime.open_work()
        if sid is not None and self.tracks_real_session:
            return
        closed = any(s.id == sid for s in self.data.sessions)
        if manual is not None and (sid is not None or snap.state is TrackerState.IDLE):
            self._adopt(manual)
        elif closed:
            self._adopt(None)
        elif sid is not None and snap.open_session_start is not None:
            found = Session(
                sid,
                SessionKind.WORK,
                snap.open_session_start,
                source=SessionSource.DETECTED,
            )
            self.data.sessions = [*self.data.sessions, found]
        else:
            return
        self.runtime.store.schedule_save()

    def _adopt(self, session: Session | None) -> None:
        snap = self.snapshot

        def kept(timers: dict) -> dict:
            return {n: d for n, d in timers.items() if n not in ADOPT_DROPS}

        self.snapshot = self.data.snapshot = replace(
            snap,
            state=TrackerState.IDLE if session is None else TrackerState.WORKING,
            open_session_id=session and session.id,
            open_session_start=session and session.start,
            away_since=None,
            away_cause=None,
            asked_at=None,
            hold_away=None,
            desk_floor=None if session is None else dt_util.utcnow(),
            open_session_source=session and session.source,
            rearm_required=session is None or snap.rearm_required,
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

    def _apply(
        self, result: tracker.StepResult, at: datetime, hold: bool = False
    ) -> None:
        data = self.data
        changed = False
        dropped: set[str] = set()
        for effect in result.effects:
            match effect:
                case tracker.OpenSession():
                    opened = Session(
                        effect.session_id,
                        effect.kind,
                        effect.start,
                        source=effect.source,
                        confirmed=effect.confirmed,
                    )
                    data.sessions = [*data.sessions, opened]
                    changed = True
                case tracker.ConfirmEinsatz():
                    changed |= self._update(
                        effect.session_id, lambda s: replace(s, confirmed=True)
                    )
                case tracker.ClipWork():
                    dropped |= self._clip_work(effect.limit, effect.alarm)
                    changed = True
                case tracker.CloseSession():
                    end = effect.end
                    changed |= self._update(
                        effect.session_id,
                        lambda s, end=end: self._closed(s, end, at),
                    )
                case tracker.DiscardSession():
                    changed |= self._update(effect.session_id, lambda s: None)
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
                    if hold:
                        self._held.append(effect)
                    else:
                        self._emit(effect)
                case tracker.Log():
                    self._log(at, effect.kind, _plain(effect.data))
        previous = self.snapshot
        snapshot = result.snapshot
        if dropped:
            snapshot = replace(
                snapshot,
                pending_breaks=tuple(
                    i for i in snapshot.pending_breaks if i not in dropped
                ),
                break_sessions={
                    k: v for k, v in snapshot.break_sessions.items() if k not in dropped
                },
            )
        self.snapshot = data.snapshot = snapshot
        if hold:
            return
        if changed:
            self._save_now()
        elif snapshot != previous:
            self.runtime.store.schedule_save()
        if changed or snapshot != previous:
            self.runtime.refresh()

    def _clip_work(self, limit: datetime, alarm: datetime) -> set[str]:
        kept: list[Session] = []
        dropped: set[str] = set()
        for s in self.data.sessions:
            if s.kind is not SessionKind.WORK or s.end is None:
                kept.append(s)
                continue
            cut = limit if s.start < limit else alarm
            if s.end <= alarm:
                cut = s.end
            dropped.update(b.id for b in s.breaks if b.start >= cut)
            if s.start < cut:
                kept.append(_until(s, cut))
        self.data.sessions = kept
        return dropped - {b.id for s in kept for b in s.breaks}

    def _mark_buerotag(self, day: date) -> bool:
        data = self.data
        if any(a.date == day for a in data.absences):
            return False
        absence = Absence(
            uuid.uuid4().hex, day, AbsenceKind.BUEROTAG, AbsenceSource.ZONE
        )
        data.absences = sorted([*data.absences, absence], key=lambda a: a.date)
        self._notify(
            f"Bürotag erkannt: {day.strftime('%d.%m.')} hat kein Soll. "
            "Rückgängig über „Abwesenheit oder Bürotag“."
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

    def _edit(
        self,
        match: Callable[[Session], bool],
        change: Callable[[Session], Session | None],
    ) -> bool:
        sessions = self.data.sessions
        i = next((i for i, s in enumerate(sessions) if match(s)), None)
        if i is None:
            return False
        new = change(sessions[i])
        self.data.sessions = [
            *sessions[:i],
            *([] if new is None else [new]),
            *sessions[i + 1 :],
        ]
        return True

    def _update(
        self, session_id: str, change: Callable[[Session], Session | None]
    ) -> bool:
        return self._edit(lambda s: s.id == session_id, change)

    def _closed(self, s: Session, end: datetime, now: datetime) -> Session | None:
        if end <= s.start:
            return None
        closed = replace(s, end=end)
        if (
            s.kind is SessionKind.EINSATZ
            and s.source is SessionSource.DETECTED
            and not s.note
            and s.employer_credit_minutes is None
            and self.runtime.ledger(now).on_free_days(closed)
        ):
            return None
        return closed

    def _set_break_status(self, effect: tracker.SetBreakStatus) -> bool:
        def answered(s: Session) -> Session:
            breaks = [
                replace(b, status=effect.status) if b.id == effect.break_id else b
                for b in s.breaks
            ]
            return replace(s, breaks=breaks)

        found = any(
            b.id == effect.break_id for s in self.data.sessions for b in s.breaks
        )
        self.data.sessions = [answered(s) for s in self.data.sessions]
        return found

    def _emit(self, effect: tracker.Emit) -> None:
        self.hass.bus.async_fire(
            f"arbeitszeit_{effect.event.value}", _plain(effect.payload)
        )

    def _log(self, at: datetime, verdict: str, signals: dict[str, Any]) -> None:
        data = self.data
        entry = DetectionLogEntry(at, verdict, signals)
        data.detection_log = [*data.detection_log, entry][-DETECTION_LOG_MAX:]
        self.runtime.store.schedule_save()
