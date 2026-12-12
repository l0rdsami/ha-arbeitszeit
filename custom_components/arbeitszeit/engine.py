"""Detection at run time: sensor listeners, timers, restore and shadow mode.

Wires the pure cores to Home Assistant and holds none of their rules:
`core.detection` turns readings into signals, `core.tracker` is the state machine
(timers included, which this module only schedules), `core.shadow` is the review.

Every reading, every timer and every periodic tick ends in one `step` of the
tracker whose effects are carried out here. In shadow mode (the default and a
permanent setting) a detected session is stored separately as a `ShadowSession`
and nothing is announced on the bus except the review request; in live mode the
session is a real one and the tracker's events go out as they are.
"""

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
    from zoneinfo import ZoneInfo

    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

# option key -> RawSignals field it feeds (Einsatz and zone come later); the
# person is no input of its own: it only says who is home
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
UNKNOWN = ("unknown", "unavailable")
# a configured person whose state is missing or unknown for this long is shown in
# the reasons: without a known person the base load is not learned
PERSON_UNKNOWN_AFTER = timedelta(minutes=10)
PERSON_UNKNOWN_REASON = "Person unbekannt – Grundlast lernt nicht"  # noqa: RUF001
PINS = {"base_w": "base_pinned", "sleep_delta_w": "sleep_delta_pinned"}


EINSATZ_OPTIONS = ("einsatz_alarm", "einsatz_end")
EINSATZ_EVENTS = (
    tracker.EventName.EINSATZ_STARTED,
    tracker.EventName.EINSATZ_ENDED,
    tracker.EventName.EINSATZ_CHECK,
)


def einsatz_sensors(options: Any) -> dict[str, str]:
    """The Einsatz sensors that are set up (alarm = start/end, end = fallback)."""
    return {key: options[key] for key in EINSATZ_OPTIONS if options.get(key)}


def engine_wanted(options: Any) -> bool:
    """Does anything need the tracker: a detection source or an Einsatz sensor?"""
    return bool(configured_sources(options) or einsatz_sensors(options))


def configured_sources(options: Any) -> dict[str, str]:
    """The detection inputs the user has set up (empty: manual mode only)."""
    return {key: options[key] for key in DETECTION_SOURCES if options.get(key)}


KVM_KEY = "kvm"
# Live mode is on: the manual services, the switch and the button go through the
# tracker (`Engine.manual_start` / `manual_stop` / `user_action`), so a detected
# live session is never overwritten by a late tracker close.
LIVE_AVAILABLE = True


def detection_mode(options: Any) -> DetectionMode:
    mode = DetectionMode(options.get(OPT_MODE, DetectionMode.SHADOW))
    return mode if LIVE_AVAILABLE else DetectionMode.SHADOW


def detection_signature(options: Any) -> tuple[Any, ...]:
    """What the running detection was built from; a change needs a reload."""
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
    """One word for the diagnostics sensor and the detection log."""
    if sig.pc_active:
        return "pc_aktiv"
    if sig.start_ok:
        return "arbeit"
    if sig.at_desk is None or sig.laptop_in_use is None or sig.pc_active is None:
        return "unbekannt"
    return "keine_arbeit"


def signal_values(sig: tracker.Signals) -> dict[str, bool | None]:
    return {
        "at_desk": sig.at_desk,
        "laptop_online": sig.laptop_online,
        "laptop_in_use": sig.laptop_in_use,
        "pc_active": sig.pc_active,
        "start_ok": sig.start_ok,
    }


def _plain(value: Any) -> Any:
    """A bus-event payload: datetimes as UTC ISO strings, enums as their value."""
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _binary(state: Any, on: str, off: str) -> bool | None:
    if state is None or state.state in UNKNOWN:
        return None
    if state.state == on:
        return True
    return False if state.state == off else None


def _number(state: Any) -> float | None:
    if state is None or state.state in UNKNOWN:
        return None
    try:
        return float(state.state)
    except ValueError:
        return None


def _text(state: Any) -> str | None:
    return None if state is None else state.state


def _tracker_home(state: Any) -> bool | None:
    if state is None or state.state in UNKNOWN:
        return None
    return state.state == "home"


def _monitor_inputs(state: Any) -> dict[str, str] | None:
    """serial -> input from the JSON in the sensor's state; None = unavailable."""
    if state is None or state.state in UNKNOWN:
        return None
    try:
        parsed = json.loads(state.state)
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    return {
        str(serial): str(value)
        for serial, value in parsed.items()
        if serial != KVM_KEY  # the KVM position is not a monitor
    }


def _kvm(state: Any) -> str | None:
    """The KVM position: the "kvm" key of the JSON state (an attribute also works)."""
    if state is None or state.state in UNKNOWN:
        return None
    value: Any = None
    try:
        parsed = json.loads(state.state)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        value = parsed.get(KVM_KEY)
    if value is None:
        value = state.attributes.get(KVM_KEY)
    value = str(value).lower()
    return value if value in ("pc", "laptop") else None


class Engine:
    """Listens to the sensors and drives the tracker."""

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
        if DetectionMode(options.get(OPT_MODE, DetectionMode.SHADOW)) != self.mode:
            _LOGGER.warning(
                "Detection mode live is not available yet; running in shadow mode"
            )
        self.signature = detection_signature(options)
        tz: ZoneInfo = runtime.tz
        self.det_cfg = DetectionConfig(tz=tz)
        self.tracker_cfg = tracker.TrackerConfig(
            tz=tz,
            away_delay=timedelta(
                minutes=options.get(OPT_AWAY_DELAY, DEFAULT_AWAY_DELAY)
            ),
            auto_stop=timedelta(minutes=options.get(OPT_AUTO_STOP, DEFAULT_AUTO_STOP)),
        )
        self.snapshot = TrackerSnapshot()
        self.calib = Calibration()
        self.learner = LearnerState()
        self.det_state = DetectionState()
        self.last: Evaluation | None = None
        self.verdict: str | None = None
        self._learner_store = LearnerStore(self.hass)
        # the learned values as the file holds them: a pin overrides them while it
        # lasts, but never replaces them in the file
        self._file_calib = Calibration()
        self._timers: dict[str, Callable[[], None]] = {}
        self._due: Callable[[], None] | None = None
        self._unsubs: list[Callable[[], None]] = []
        self._started = False
        self._real_ids: set[str] = set()
        self._real_breaks: set[str] = set()

    # -- start / stop --------------------------------------------------------

    async def async_start(self) -> None:
        """Restore the tracker and the learner, then read every sensor once."""
        options = self.runtime.entry.options
        self.calib, self.learner = await self._learner_store.async_load()
        self._file_calib = self.calib
        for option, flag in PINS.items():
            if options.get(option) is not None:  # pinned: no learning for it
                self.calib = replace(
                    self.calib, **{option: float(options[option]), flag: True}
                )
        now = dt_util.utcnow()
        self.snapshot = self.runtime.data.snapshot or TrackerSnapshot()
        self._reconcile()
        result = tracker.restore(
            self.snapshot,
            now,
            self.tracker_cfg,
            self._new_id,
            einsatz_alarm=self._einsatz_reading("einsatz_alarm"),
        )
        self._started = True
        self._apply(result, now)
        self.runtime.refresh()
        # The first reading after a restart decides what a kept start debounce
        # does (T3 guard); it also fills the power window again.
        self._evaluate(now)
        self._unsubs.append(
            async_track_state_change_event(
                self.hass,
                [
                    *self.sources.values(),
                    *self.einsatz.values(),
                    *([self.person] if self.person else []),
                    *([self.office_zone] if self.office_zone else []),
                ],
                self._on_state,
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._on_tick, timedelta(seconds=DETECTION_TICK_SECONDS)
            )
        )

    async def async_stop(self) -> None:
        """Stop listening and write everything (snapshot, learner)."""
        self._started = False
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()
        if self._due is not None:
            self._due()
            self._due = None
        await self.runtime.async_save()
        await self._save_learner()

    def _persistable(self) -> Calibration:
        """The calibration as it goes into the file: pins stay out of it."""
        changes = {
            name: getattr(self._file_calib, name)
            for name, flag in (
                ("base_w", "base_pinned"),
                ("sleep_delta_w", "sleep_delta_pinned"),
            )
            if getattr(self.calib, flag)
        }
        return replace(self.calib, **changes)

    async def _save_learner(self) -> None:
        await self._learner_store.async_save(self._persistable(), self.learner)

    def monitor_serials(self) -> list[str]:
        """Every monitor serial the detection knows (for redaction).

        The latest poll, the detection's merged map (it keeps a serial for one poll
        after it vanished from the JSON) and the learned calibration all name
        monitors, and so can the reasons.
        """
        known = set(_monitor_inputs(self._state("monitors")) or {})
        known |= set(self.det_state.monitors)
        known |= set(self.calib.laptop_inputs)
        known |= set(self.calib.unusable_monitors)
        return sorted(known)

    # -- options flow actions ------------------------------------------------------

    def monitor_inputs(self) -> dict[str, str] | None:
        """serial -> input right now; None = no reading (unavailable, empty)."""
        return _monitor_inputs(self._state("monitors")) or None

    async def relearn(self, part: RelearnPart) -> None:
        """„Neu einlernen“: forget the samples of one part, keep its values."""
        self.calib, self.learner = reset_learning(self.calib, self.learner, part)
        await self._save_learner()

    async def learn_laptop_inputs(self, before: dict[str, str]) -> bool:
        """„Laptop-Eingang einlernen“: store what changed since `before`.

        False when nothing changed or the monitors give no reading.
        """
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

    # -- readings ------------------------------------------------------------

    def _state(self, key: str) -> Any:
        entity = self.sources.get(key)
        return None if entity is None else self.hass.states.get(entity)

    def _read(self, at: datetime) -> RawSignals:
        monitors = self._state("monitors")
        tracker_home = _tracker_home(self._state("laptop_tracker"))
        person_home = _tracker_home(
            self.hass.states.get(self.person) if self.person else None
        )
        self._watch_person(at, person_home)
        return RawSignals(
            at=at,
            presence=_binary(self._state("presence"), "on", "off"),
            laptop_trackers=()
            if "laptop_tracker" not in self.sources
            else (tracker_home,),
            person_configured=self.person is not None,
            person_home=person_home,
            in_office_zone=self._in_office_zone(),
            agent_alive=_binary(self._state("pc_agent"), "on", "off"),
            pc_online=_binary(self._state("pc_online"), "on", "off"),
            power_w=_number(self._state("power")),
            denon_state=_text(self._state("amp")),
            denon_music_state=_text(self._state("amp_music")),
            kvm=_kvm(monitors),
            monitors=_monitor_inputs(monitors),
            einsatz_alarm=self._einsatz_reading("einsatz_alarm"),
            einsatz_end=self._einsatz_reading("einsatz_end"),
        )

    def _einsatz_reading(self, key: str) -> bool | None:
        entity = self.einsatz.get(key)
        return _binary(
            None if entity is None else self.hass.states.get(entity), "on", "off"
        )

    def _in_office_zone(self) -> bool | None:
        """Does the person's state name the office zone? None = cannot tell.

        A person's state is the *name* of the zone they are in, which can differ
        from the zone's entity id, so the name of the zone entity is compared.
        """
        if self.person is None or self.office_zone is None:
            return None
        person = self.hass.states.get(self.person)
        zone = self.hass.states.get(self.office_zone)
        if person is None or zone is None or person.state in UNKNOWN:
            return None
        name = zone.attributes.get("friendly_name") or zone.name
        return person.state.casefold() == str(name).casefold()

    def _watch_person(self, at: datetime, person_home: bool | None) -> None:
        """Note a configured person that stays unknown (no sample is taken then)."""
        if self.person is None or person_home is not None:
            self._person_unknown_since = None
            self.extra_reasons = ()
            return
        if self._person_unknown_since is None:
            self._person_unknown_since = at
        long_enough = at - self._person_unknown_since >= PERSON_UNKNOWN_AFTER
        self.extra_reasons = (PERSON_UNKNOWN_REASON,) if long_enough else ()

    @callback
    def _on_state(self, event: Event) -> None:
        self._evaluate(dt_util.utcnow())

    @callback
    def _on_tick(self, _now: datetime) -> None:
        self._evaluate(dt_util.utcnow())

    def _evaluate(self, at: datetime) -> None:
        if not self._started:
            return
        raw = self._read(at)
        ev = evaluate(raw, self.det_cfg, self.calib, self.det_state)
        self.det_state = ev.state
        self.last = ev
        self._learn(raw, ev)
        verdict = verdict_of(ev.signals)
        if verdict != self.verdict:
            self.verdict = verdict
            self._log(at, verdict, dict(signal_values(ev.signals)), self.mode)
        self._step(ev.signals, at)
        self._plan_next(at, ev)
        async_dispatcher_send(self.hass, SIGNAL_DETECTION)

    def _plan_next(self, at: datetime, ev: Evaluation) -> None:
        """Wake up when a wait inside the detection ends (no reading comes then).

        The 2-minute power window and the 60 s KVM wait end without any sensor
        changing, so the state-change listener alone would miss them.
        """
        cfg = self.det_cfg
        due: list[datetime] = []
        samples = ev.state.power
        if samples:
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

    # -- learning --------------------------------------------------------------

    def _learn(self, raw: RawSignals, ev: Evaluation) -> None:
        result = learn(self.calib, self.learner, make_sample(raw, ev), self.det_cfg)
        if result.learner.last_at != self.learner.last_at:
            # a sample was taken: one delayed write (the data is taken when it
            # runs, and HA flushes it on shutdown), not one per reading
            self._learner_store.schedule_save(
                lambda: (self._persistable(), self.learner), LEARNER_SAVE_MINUTES * 60
            )
        self.calib, self.learner = result.calib, result.learner
        if result.notice:
            self._notify(result.notice)

    def _notify(self, message: str) -> None:
        """Through the notify script; a persistent notice only without a script."""
        title = "Arbeitszeit: Erkennung"
        entry = self.runtime.entry

        async def send() -> None:
            if await async_send(
                self.hass, entry, title, message, {"channel": "Arbeitszeit"}
            ):
                return
            if notify_script(entry) is not None:
                return  # the script failed and said so; no second notice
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

    # -- tracker -----------------------------------------------------------------

    @staticmethod
    def _new_id() -> str:
        return uuid.uuid4().hex

    def _step(self, event: tracker.Event, at: datetime) -> list[tracker.Effect]:
        """Feed one event; returns every effect it (and its follow-ups) caused."""
        pending: list[tracker.Event] = [event]
        effects: list[tracker.Effect] = []
        while pending:
            result = tracker.step(
                self.snapshot, pending.pop(0), self.tracker_cfg, self._new_id
            )
            effects.extend(result.effects)
            pending.extend(self._apply(result, at))
        return effects

    # -- what the user does (services, switch, button, notification taps) --------

    def manual_start(self, start: datetime) -> str | None:
        """T4: open a session at `start`; its id, None if the tracker is not idle."""
        at = dt_util.utcnow()
        effects = self._step(tracker.ManualStart(at, start), at)
        return next(
            (e.session_id for e in effects if isinstance(e, tracker.OpenSession)), None
        )

    def manual_stop(self, end: datetime) -> bool:
        """T15: close the open session at `end`; False if there is none."""
        at = dt_util.utcnow()
        effects = self._step(tracker.ManualStop(at, end), at)
        return any(isinstance(e, tracker.CloseSession) for e in effects)

    def confirm_einsatz(self, alarm_at: datetime) -> str:
        """Late confirmation of the call whose alarm was at `alarm_at` (±2 min).

        "confirmed", "noop" (it was confirmed already) or "no_match". It never
        touches a work session (IMPLEMENTATION §5.4).
        """
        at = dt_util.utcnow()
        effects = self._step(
            tracker.UserAction(
                tracker.ActionKind.CONFIRM_EINSATZ, at, alarm_at=alarm_at
            ),
            at,
        )
        if any(isinstance(e, tracker.ConfirmEinsatz) for e in effects):
            return "confirmed"
        if any(
            isinstance(e, tracker.Log) and e.kind == "einsatz_no_match" for e in effects
        ):
            return "no_match"
        return "noop"

    def user_action(
        self, kind: tracker.ActionKind, break_id: str | None = None
    ) -> bool:
        """One of the notification's answers; False if the tracker refused it.

        A late or foreign answer changes nothing (IMPLEMENTATION §5.3). Discarding a
        session the user started by hand is a deletion, not a false detection.
        """
        at = dt_util.utcnow()
        if kind is tracker.ActionKind.DISCARD and self._open_is_manual():
            kind = tracker.ActionKind.DELETE
        effects = self._step(tracker.UserAction(kind, at, break_id=break_id), at)
        return not any(
            isinstance(e, tracker.Log) and e.kind == "ignored_action" for e in effects
        )

    def _open_is_manual(self) -> bool:
        sid = self.snapshot.open_session_id
        return any(
            s.id == sid and s.source is SessionSource.MANUAL
            for s in self.runtime.data.sessions
        )

    def checkpoint(self) -> tuple[Any, ...]:
        """What a failed save has to put back (the lists are replaced, never edited)."""
        data = self.runtime.data
        return (
            self.snapshot,
            data.sessions,
            data.shadow_sessions,
            data.detection_log,
            data.absences,
        )

    def rollback(self, mark: tuple[Any, ...]) -> None:
        """Undo the changes of the engine since `checkpoint`, timers included."""
        data = self.runtime.data
        (
            self.snapshot,
            data.sessions,
            data.shadow_sessions,
            data.detection_log,
            data.absences,
        ) = mark
        data.snapshot = self.snapshot
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()
        for name, deadline in self.snapshot.timers.items():
            self._set_timer(name, deadline)

    def _is_real(self, session_id: str | None) -> bool:
        return session_id is not None and any(
            s.id == session_id for s in self.runtime.data.sessions
        )

    @property
    def tracks_real_session(self) -> bool:
        """Does the tracker run a real session (live, or kept after going shadow)?"""
        return self._is_real(self.snapshot.open_session_id)

    @property
    def live(self) -> bool:
        return self.mode is DetectionMode.LIVE

    @property
    def reports_state(self) -> bool:
        """Status shows the tracker in live mode and while it runs a real session."""
        return self.live or self.tracks_real_session

    def _reconcile(self) -> None:
        """A mode switch while a session runs must neither lose nor double it.

        Going live: the running detected session (it lives among the shadow
        sessions) moves to the real ones, same id and start; a real session that
        was started by hand in shadow mode and that the tracker does not know is
        taken over by it. Going shadow changes nothing: the running real session
        stays the tracker's and ends as a real one; only new detections are shadow.
        """
        data = self.runtime.data
        snap = self.snapshot
        if not self.live:
            return
        sid = snap.open_session_id
        manual = self.runtime.open_work()
        if sid is not None:
            running = next(
                (
                    s
                    for s in data.shadow_sessions
                    if s.session.id == sid and s.session.end is None
                ),
                None,
            )
            if running is not None:
                data.shadow_sessions = [s for s in data.shadow_sessions if s != running]
                if manual is None:
                    data.sessions = [*data.sessions, running.session]
                else:
                    # one open session at any time: the manual one covers the time,
                    # the detection is dropped without a review and the tracker
                    # continues with the manual session, its start unchanged
                    self._adopt(manual)
                self.runtime.schedule_save()
        elif manual is not None and snap.state is TrackerState.IDLE:
            self._adopt(manual)
            self.runtime.schedule_save()

    def _adopt(self, session: Session) -> None:
        """The tracker takes over a real session it did not start (plain WORKING)."""
        snap = self.snapshot
        dropped = (
            tracker.TimerName.AWAY,
            tracker.TimerName.AUTO_STOP,
            tracker.TimerName.DESK_RETURN,
        )
        self.snapshot = self.runtime.data.snapshot = replace(
            snap,
            state=TrackerState.WORKING,
            open_session_id=session.id,
            open_session_start=session.start,
            away_since=None,
            away_cause=None,
            asked_at=None,
            hold_away=None,
            timers={n: d for n, d in snap.timers.items() if n not in dropped},
            timer_origins={
                n: d for n, d in snap.timer_origins.items() if n not in dropped
            },
        )

    def _on_timer(self, name: str, deadline: datetime) -> None:
        self._timers.pop(name, None)
        at = max(dt_util.utcnow(), deadline)
        self._step(tracker.TimerFired(name, at), at)

    def _set_timer(self, name: str, deadline: datetime) -> None:
        self._cancel_timer(name)

        @callback
        def fire(_when: datetime) -> None:
            self._on_timer(name, deadline)

        self._timers[name] = async_track_point_in_utc_time(self.hass, fire, deadline)

    def _cancel_timer(self, name: str) -> None:
        if cancel := self._timers.pop(name, None):
            cancel()

    def _apply(self, result: tracker.StepResult, at: datetime) -> list[tracker.Event]:
        """Carry out the effects; returns events to feed back (shadow answers)."""
        data = self.runtime.data
        follow_up: list[tracker.Event] = []
        changed = False
        if self.shadow:
            self._real_ids = {s.id for s in data.sessions}
            self._real_breaks = {b.id for s in data.sessions for b in s.breaks}
        for effect in result.effects:
            match effect:
                case tracker.OpenSession() if effect.kind is SessionKind.WORK:
                    self._open(effect)
                    changed = True
                case tracker.OpenSession():  # a call (the work case is above)
                    self._open_call(effect)
                    changed = True
                case tracker.ConfirmEinsatz():
                    changed |= self._update(
                        effect.session_id, lambda s: replace(s, confirmed=True)
                    )
                case tracker.CloseSession() if self._is_known(effect.session_id):
                    self._close(effect)
                    changed = True
                case tracker.DiscardSession():
                    changed |= self._discard(effect.session_id)
                case tracker.AddBreak():
                    self._add_break(effect)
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
                    follow_up.extend(self._emit(effect, at))
                case tracker.Log():
                    self._log(at, effect.kind, _plain(effect.data), self.mode)
        previous = self.snapshot
        self.snapshot = data.snapshot = result.snapshot
        if changed:
            self._saved_now()
            self.runtime.refresh()
        elif result.snapshot != previous:
            self.runtime.schedule_save()
            self.runtime.refresh()
        return follow_up

    def _mark_buerotag(self, day: date) -> bool:
        """The day counts as a Bürotag, unless an entry for that day exists."""
        data = self.runtime.data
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

    def _saved_now(self) -> None:
        async def save() -> None:
            try:
                await self.runtime.async_save()
            except Exception:
                _LOGGER.exception("Could not save the detected sessions")

        self.runtime.entry.async_create_background_task(
            self.hass, save(), "arbeitszeit_save"
        )

    # -- sessions (shadow or live) --------------------------------------------

    @property
    def shadow(self) -> bool:
        return self.mode is DetectionMode.SHADOW

    def _is_known(self, session_id: str) -> bool:
        data = self.runtime.data
        return any(s.session.id == session_id for s in data.shadow_sessions) or any(
            s.id == session_id for s in data.sessions
        )

    def _open(self, effect: tracker.OpenSession) -> None:
        data = self.runtime.data
        session = Session(
            id=effect.session_id,
            kind=SessionKind.WORK,
            start=effect.start,
            source=effect.source,
        )
        if self.shadow:
            data.shadow_sessions = [*data.shadow_sessions, ShadowSession(session)]
        else:
            data.sessions = [*data.sessions, session]

    def _open_call(self, effect: tracker.OpenSession) -> None:
        """A call is a fact, not a detection: real in shadow mode too."""
        self.runtime.data.sessions = [
            *self.runtime.data.sessions,
            Session(
                id=effect.session_id,
                kind=SessionKind.EINSATZ,
                start=effect.start,
                source=effect.source,
                confirmed=effect.confirmed,
            ),
        ]

    def _update(self, session_id: str, change: Callable[[Session], Session]) -> bool:
        """Apply `change` to the session wherever it lives; False if unknown."""
        data = self.runtime.data
        for index, shadow in enumerate(data.shadow_sessions):
            if shadow.session.id == session_id:
                updated = list(data.shadow_sessions)
                updated[index] = replace(shadow, session=change(shadow.session))
                data.shadow_sessions = updated
                return True
        for index, session in enumerate(data.sessions):
            if session.id == session_id:
                real = list(data.sessions)
                real[index] = change(session)
                data.sessions = real
                return True
        return False

    def _close(self, effect: tracker.CloseSession) -> None:
        data = self.runtime.data
        start = next(
            (
                s.session.start
                for s in data.shadow_sessions
                if s.session.id == effect.session_id
            ),
            None,
        ) or next((s.start for s in data.sessions if s.id == effect.session_id), None)
        if start is not None and effect.end <= start:
            self._discard(effect.session_id)  # nothing happened: no empty session
            return
        self._update(effect.session_id, lambda s: replace(s, end=effect.end))
        if self.shadow:
            self._finish_shadow(effect)

    def _finish_shadow(self, effect: tracker.CloseSession) -> None:
        data = self.runtime.data
        for index, shadow in enumerate(data.shadow_sessions):
            if shadow.session.id != effect.session_id:
                continue
            closed = replace(shadow, cause=effect.reason.value)
            updated = list(data.shadow_sessions)
            updated[index] = closed
            data.shadow_sessions = updated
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
        data = self.runtime.data
        shadows = [s for s in data.shadow_sessions if s.session.id != session_id]
        real = [s for s in data.sessions if s.id != session_id]
        found = len(shadows) != len(data.shadow_sessions) or len(real) != len(
            data.sessions
        )
        data.shadow_sessions, data.sessions = shadows, real
        return found

    def _add_break(self, effect: tracker.AddBreak) -> None:
        self._update(
            effect.session_id,
            lambda s: replace(s, breaks=[*s.breaks, effect.brk]),
        )

    def _set_break_status(self, effect: tracker.SetBreakStatus) -> bool:
        # a detected shadow session's breaks are the review's business: they are
        # not among the real sessions, so this finds only real ones
        data = self.runtime.data
        for session in data.sessions:
            if any(b.id == effect.break_id for b in session.breaks):
                return self._update(
                    session.id,
                    lambda s: replace(
                        s,
                        breaks=[
                            replace(b, status=effect.status)
                            if b.id == effect.break_id
                            else b
                            for b in s.breaks
                        ],
                    ),
                )
        return False

    def answer_break(self, break_id: str, deduct: bool) -> bool:
        """Answer „Pause abziehen?“ (the panel's alternative to the notification).

        False if the question is not open (any more).
        """
        if break_id not in self.snapshot.pending_breaks:
            return False
        at = dt_util.utcnow()
        kind = (
            tracker.ActionKind.BREAK_DEDUCT if deduct else tracker.ActionKind.BREAK_KEEP
        )
        self._step(tracker.UserAction(kind, at, break_id=break_id), at)
        return True

    def _concerns_real(self, effect: tracker.Emit) -> bool:
        """Is the event about a real session (one kept after going shadow)?

        Decided on the sessions as they were before this step's effects: a discard
        has already removed its session when its event comes.
        """
        payload = effect.payload
        session = payload.get("session_id") or self.snapshot.open_session_id
        if session in self._real_ids:
            return True
        return payload.get("break_id") in self._real_breaks

    def _emit(self, effect: tracker.Emit, at: datetime) -> list[tracker.Event]:
        if (
            not self.shadow
            or effect.event in EINSATZ_EVENTS
            or self._concerns_real(effect)
        ):
            self.hass.bus.async_fire(
                f"arbeitszeit_{effect.event.value}", _plain(effect.payload)
            )
            return []
        if effect.event is tracker.EventName.BREAK_QUESTION:
            # nobody answers in shadow mode, and the tracker keeps a break
            # pending until somebody does: close the question right away
            return [
                tracker.UserAction(
                    tracker.ActionKind.BREAK_KEEP,
                    at,
                    break_id=str(effect.payload["break_id"]),
                )
            ]
        return []

    # -- detection log -----------------------------------------------------------

    def _log(
        self,
        at: datetime,
        verdict: str,
        signals: dict[str, Any],
        mode: DetectionMode,
    ) -> None:
        data = self.runtime.data
        entry = DetectionLogEntry(
            at=at,
            verdict=verdict,
            signals={
                k: v if isinstance(v, bool | int | float | str) or v is None else str(v)
                for k, v in signals.items()
            },
            mode=mode,
        )
        data.detection_log = [*data.detection_log, entry][-DETECTION_LOG_MAX:]
        self.runtime.schedule_save()

    # -- what the entities show ----------------------------------------------------

    @property
    def tracker_state(self) -> TrackerState:
        return self.snapshot.state
