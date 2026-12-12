"""Session state machine (IMPLEMENTATION §5.3, §5.4, §5.6, §5.6b).

Pure: `step(snapshot, event, config, new_id)` returns the new snapshot and the
effects the runtime has to carry out. No clock, no Home Assistant, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

from .model import (
    AwayCause,
    Break,
    BreakStatus,
    EinsatzCall,
    EinsatzPhase,
    EinsatzSnapshot,
    SessionKind,
    SessionSource,
    TrackerSnapshot,
    TrackerState,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from zoneinfo import ZoneInfo


class TimerName(StrEnum):
    START_DEBOUNCE = "start_debounce"
    AWAY = "away"
    AUTO_STOP = "auto_stop"
    PC_DEBOUNCE = "pc_debounce"
    EINSATZ_CONFIRM = "einsatz_confirm"
    BUERO_ZONE = "buero_zone"
    DESK_RETURN = "desk_return"


# timers that fell due while nobody listened wait for the next reading (T3 guard)
READING_TIMERS = (TimerName.START_DEBOUNCE, TimerName.DESK_RETURN)

# one timer per finished call: "einsatz_expire:<session id>"
EINSATZ_EXPIRE_PREFIX = "einsatz_expire:"


class CloseReason(StrEnum):
    LEFT = "left"  # „Als ich gegangen bin“
    NOW = "now"  # „Jetzt“
    AUTO = "auto"  # no answer to the question
    PC = "pc"
    MANUAL = "manual"
    EINSATZ = "einsatz"  # left home for a call


class EventName(StrEnum):
    """Emitted on the HA bus as `arbeitszeit_<name>`."""

    STARTED = "started"
    LEFT_DESK = "left_desk"
    RESUMED = "resumed"
    BREAK_QUESTION = "break_question"
    BREAK_ANSWERED = "break_answered"
    STOPPED = "stopped"
    DISCARDED = "discarded"
    EINSATZ_STARTED = "einsatz_started"
    EINSATZ_ENDED = "einsatz_ended"
    EINSATZ_CHECK = "einsatz_check"
    BUEROTAG_DETECTED = "buerotag_detected"


class ActionKind(StrEnum):
    STOP_LEFT = "stop_left"
    STOP_NOW = "stop_now"
    CONTINUE = "continue"
    DISCARD = "discard"  # „Stimmt nicht“: a false detection
    DELETE = "delete"  # the user removes a session he started himself
    STOP = "stop"
    BREAK_DEDUCT = "break_deduct"
    BREAK_KEEP = "break_keep"
    EINSATZ_ENDED = "einsatz_ended"  # „Beendet (jetzt)“ after a restart
    CONFIRM_EINSATZ = "confirm_einsatz"  # needs `alarm_at`


@dataclass(frozen=True)
class TrackerConfig:
    tz: ZoneInfo
    away_delay: timedelta = timedelta(minutes=5)
    auto_stop: timedelta = timedelta(minutes=60)
    start_debounce: timedelta = timedelta(minutes=2)
    pc_debounce: timedelta = timedelta(seconds=30)
    einsatz_confirm: timedelta = timedelta(minutes=10)
    einsatz_expire: timedelta = timedelta(hours=24)
    einsatz_match: timedelta = timedelta(minutes=2)
    office_zone_min: timedelta = timedelta(hours=1)
    # presence has to stay on this long before a return to the desk counts
    desk_return_debounce: timedelta = timedelta(minutes=2)


# -- events -------------------------------------------------------------------


@dataclass(frozen=True)
class Signals:
    """Levels from detection; None = unknown (never starts, never stops)."""

    at: datetime
    at_desk: bool | None = None
    laptop_online: bool | None = None
    laptop_in_use: bool | None = None
    pc_active: bool | None = None
    start_ok: bool = False
    # False when `start_ok` is false only for want of a reading: an unknown reading
    # never lifts the re-arm block (T2)
    start_known: bool = True
    person_home: bool | None = None
    einsatz_alarm: bool | None = None
    einsatz_end: bool | None = None  # the `einsatzende` fallback sensor
    in_office_zone: bool | None = None


@dataclass(frozen=True)
class TimerFired:
    name: str
    at: datetime


@dataclass(frozen=True)
class UserAction:
    kind: ActionKind
    at: datetime
    break_id: str | None = None
    alarm_at: datetime | None = None


@dataclass(frozen=True)
class ManualStart:
    at: datetime
    start: datetime


@dataclass(frozen=True)
class ManualStop:
    at: datetime
    end: datetime


Event = Signals | TimerFired | UserAction | ManualStart | ManualStop


# -- effects ------------------------------------------------------------------


@dataclass(frozen=True)
class OpenSession:
    session_id: str
    kind: SessionKind
    start: datetime
    source: SessionSource
    confirmed: bool = True


@dataclass(frozen=True)
class CloseSession:
    session_id: str
    end: datetime
    reason: CloseReason


@dataclass(frozen=True)
class DiscardSession:
    session_id: str
    reason: str


@dataclass(frozen=True)
class ConfirmEinsatz:
    session_id: str


@dataclass(frozen=True)
class AddBreak:
    session_id: str
    brk: Break


@dataclass(frozen=True)
class SetBreakStatus:
    break_id: str
    status: BreakStatus


@dataclass(frozen=True)
class MarkBuerotag:
    day: date


@dataclass(frozen=True)
class SetTimer:
    name: str
    deadline: datetime


@dataclass(frozen=True)
class CancelTimer:
    name: str


@dataclass(frozen=True)
class Emit:
    event: EventName
    payload: dict[str, object]


@dataclass(frozen=True)
class Log:
    kind: str
    data: dict[str, object]


Effect = (
    OpenSession
    | CloseSession
    | DiscardSession
    | ConfirmEinsatz
    | AddBreak
    | SetBreakStatus
    | MarkBuerotag
    | SetTimer
    | CancelTimer
    | Emit
    | Log
)


@dataclass(frozen=True)
class StepResult:
    snapshot: TrackerSnapshot
    effects: tuple[Effect, ...]


def step(
    snapshot: TrackerSnapshot,
    event: Event,
    config: TrackerConfig,
    new_id: Callable[[], str],
) -> StepResult:
    """Apply one event. Due timers fire first, in deadline order."""
    event = _utc_event(event)
    run = _Run(snapshot, config, new_id)
    if isinstance(event, TimerFired):
        run.on_timer_fired(event.name, event.at)
    else:
        # A due start debounce waits for this very reading (T3 guard).
        run.fire_due(event.at, skip=READING_TIMERS)
        if isinstance(event, Signals):
            run.on_signals(event)
        elif isinstance(event, UserAction):
            run.on_action(event)
        elif isinstance(event, ManualStart):
            run.on_manual_start(event)
        else:
            run.on_manual_stop(event)
    return run.result()


def restore(
    snapshot: TrackerSnapshot,
    at: datetime,
    config: TrackerConfig,
    new_id: Callable[[], str],
    *,
    einsatz_alarm: bool | None,
) -> StepResult:
    """Resume after an HA restart (§5.6): fire what fell due, re-arm the rest.

    Timers that fell into the downtime fire with their original deadline, so a
    stop is back-dated to when it really happened, not to the boot time.
    """
    at = at.astimezone(UTC)
    run = _Run(snapshot, config, new_id)
    # A due start debounce is kept for the first reading after the restart: it
    # only opens a session if start_ok still holds (T3 guard), else T2 applies.
    run.fire_due(at, skip=READING_TIMERS)
    ein = run.einsatz
    if (
        ein.phase is not EinsatzPhase.NONE
        and einsatz_alarm is not True
        and not ein.check_pending
    ):
        # The alarm automation's run died with HA: "off" is not an end, and an
        # unknown reading is no reading. Readings are ignored until it ends.
        run.einsatz = replace(ein, check_pending=True)
        run.emit(EventName.EINSATZ_CHECK, alarm_at=ein.alarm_at)
    for name, deadline in sorted(run.timers.items(), key=lambda i: (i[1], i[0])):
        if name in READING_TIMERS and deadline <= at:
            continue
        run.effects.append(SetTimer(name, deadline))
    return run.result()


def _utc(moment: datetime | None) -> datetime | None:
    return None if moment is None else moment.astimezone(UTC)


def _utc_event(event: Event) -> Event:
    """All arithmetic happens on UTC: wall-clock sums are wrong across DST."""
    if isinstance(event, ManualStart):
        return replace(
            event, at=event.at.astimezone(UTC), start=event.start.astimezone(UTC)
        )
    if isinstance(event, ManualStop):
        return replace(
            event, at=event.at.astimezone(UTC), end=event.end.astimezone(UTC)
        )
    if isinstance(event, UserAction):
        return replace(
            event, at=event.at.astimezone(UTC), alarm_at=_utc(event.alarm_at)
        )
    return replace(event, at=event.at.astimezone(UTC))


class _Run:
    """One step: a mutable working copy of the snapshot plus the effects."""

    def __init__(
        self,
        snap: TrackerSnapshot,
        cfg: TrackerConfig,
        new_id: Callable[[], str],
    ) -> None:
        self.cfg = cfg
        self.new_id = new_id
        self.state = snap.state
        self.open_id = snap.open_session_id
        self.away_since = _utc(snap.away_since)
        self.away_cause = snap.away_cause
        self.asked_at = _utc(snap.asked_at)
        self.rearm = snap.rearm_required
        self.einsatz = replace(snap.einsatz, alarm_at=_utc(snap.einsatz.alarm_at))
        self.timers = {n: d.astimezone(UTC) for n, d in snap.timers.items()}
        self.reminder = snap.reminder_sent_week
        self.pending_breaks = list(snap.pending_breaks)
        self.calls = [
            replace(c, alarm_at=c.alarm_at.astimezone(UTC), ended_at=_utc(c.ended_at))
            for c in snap.calls
        ]
        self.zone = replace(snap.zone, since=_utc(snap.zone.since))
        self.hold_away = snap.hold_away
        self.session_start = _utc(snap.open_session_start)
        self.break_sessions = dict(snap.break_sessions)
        self.origins = {n: d.astimezone(UTC) for n, d in snap.timer_origins.items()}
        self.last_home = snap.last_person_home
        self.effects: list[Effect] = []

    def result(self) -> StepResult:
        return StepResult(
            TrackerSnapshot(
                state=self.state,
                open_session_id=self.open_id,
                away_since=self.away_since,
                away_cause=self.away_cause,
                asked_at=self.asked_at,
                rearm_required=self.rearm,
                einsatz=self.einsatz,
                timers=self.timers,
                reminder_sent_week=self.reminder,
                pending_breaks=tuple(self.pending_breaks),
                calls=tuple(self.calls),
                zone=self.zone,
                hold_away=self.hold_away,
                open_session_start=self.session_start,
                break_sessions=self.break_sessions,
                timer_origins=self.origins,
                last_person_home=self.last_home,
            ),
            tuple(self.effects),
        )

    # -- small helpers --------------------------------------------------------

    def emit(self, event: EventName, **payload: object) -> None:
        self.effects.append(Emit(event, payload))

    def log(self, kind: str, **data: object) -> None:
        self.effects.append(Log(kind, data))

    def ignored(self, kind: StrEnum) -> None:
        self.log("ignored_action", action=kind.value, state=self.state.value)

    def set_timer(
        self, name: str, deadline: datetime, origin: datetime | None = None
    ) -> None:
        """`origin` = when a debounced condition first held (back-dating)."""
        self.timers[name] = deadline
        if origin is not None:
            self.origins[name] = origin
        self.effects.append(SetTimer(name, deadline))

    def cancel_timer(self, name: str) -> None:
        self.origins.pop(name, None)
        if self.timers.pop(name, None) is not None:
            self.effects.append(CancelTimer(name))

    @property
    def has_session(self) -> bool:
        return self.open_id is not None

    # -- timers ---------------------------------------------------------------

    def fire_due(self, at: datetime, skip: tuple[str, ...] = ()) -> None:
        """Fire every timer whose deadline is not after `at`, earliest first.

        A reading at exactly the deadline counts as after it (away 5:00 asks).
        """
        while True:
            due = [(d, n) for n, d in self.timers.items() if d <= at and n not in skip]
            if not due:
                return
            deadline, name = min(due)
            del self.timers[name]
            self._timer(name, deadline)

    def on_timer_fired(self, name: str, at: datetime) -> None:
        deadline = self.timers.get(name)
        if deadline is None or deadline > at:  # unknown, stale or early callback
            self.log("ignored_timer", timer=name)
            return
        # Earlier deadlines first, then this one. A start debounce or a desk
        # return that fell due during downtime only fires on its own callback or
        # on a reading (T3 guard): another timer must not decide it blindly.
        skip = tuple(n for n in READING_TIMERS if n != name)
        self.fire_due(at, skip=skip)

    def _timer(self, name: str, deadline: datetime) -> None:
        cfg = self.cfg
        origin = self.origins.pop(name, None)
        if name == TimerName.START_DEBOUNCE:
            if self.state is TrackerState.IDLE:
                self._open_work(
                    origin or deadline - cfg.start_debounce, SessionSource.DETECTED
                )
        elif name == TimerName.DESK_RETURN:
            self._confirm_return(origin or deadline - cfg.desk_return_debounce)
        elif name == TimerName.AWAY:
            if self.state is TrackerState.AWAY and TimerName.DESK_RETURN in self.timers:
                pass  # back at the desk, waiting to be sure: decided when it resolves
            elif self.state is TrackerState.AWAY:
                self.state = TrackerState.ASKING
                self.asked_at = deadline
                self.emit(
                    EventName.LEFT_DESK,
                    since=self.away_since,
                    cause=self.away_cause.value if self.away_cause else None,
                )
                self.set_timer(TimerName.AUTO_STOP, deadline + cfg.auto_stop)
        elif name == TimerName.AUTO_STOP:
            if TimerName.DESK_RETURN in self.timers:
                pass  # same: a pending return decides first
            elif self.state is TrackerState.ASKING:
                self._close_work(self.away_since or deadline, CloseReason.AUTO)
        elif name == TimerName.PC_DEBOUNCE:
            if self.has_session:
                self._close_work(origin or deadline - cfg.pc_debounce, CloseReason.PC)
        elif name == TimerName.EINSATZ_CONFIRM:
            if self.einsatz.phase is EinsatzPhase.PENDING:
                self.einsatz = replace(self.einsatz, phase=EinsatzPhase.ACTIVE)
        elif name == TimerName.BUERO_ZONE:
            self._zone_tick(deadline)
        elif name.startswith(EINSATZ_EXPIRE_PREFIX):
            self._call_expired(name.removeprefix(EINSATZ_EXPIRE_PREFIX))

    # -- work sessions --------------------------------------------------------

    def _open_work(self, start: datetime, source: SessionSource) -> None:
        sid = self.new_id()
        self.effects.append(OpenSession(sid, SessionKind.WORK, start, source))
        self.open_id = sid
        self.session_start = start
        self.state = TrackerState.WORKING
        self.cancel_timer(TimerName.START_DEBOUNCE)
        self.emit(EventName.STARTED, session_id=sid, start=start)

    def _end_work(self) -> str:
        sid = self.open_id
        assert sid is not None
        self.open_id = None
        self.session_start = None
        self.hold_away = None
        self.state = TrackerState.IDLE
        self.away_since = self.away_cause = self.asked_at = None
        for name in (
            TimerName.AWAY,
            TimerName.AUTO_STOP,
            TimerName.PC_DEBOUNCE,
            TimerName.DESK_RETURN,
        ):
            self.cancel_timer(name)
        return sid

    def _close_work(
        self, end: datetime, reason: CloseReason, *, rearm: bool = False
    ) -> None:
        sid = self._end_work()
        self.effects.append(CloseSession(sid, end, reason))
        self.emit(EventName.STOPPED, session_id=sid, end=end, reason=reason.value)
        if rearm:
            self.rearm = True

    def _go_away(self, cause: AwayCause, since: datetime) -> None:
        self.state = TrackerState.AWAY
        self.away_cause = cause
        self.away_since = since
        self.set_timer(TimerName.AWAY, since + self.cfg.away_delay)

    @staticmethod
    def _cleared(cause: AwayCause | None, sig: Signals) -> bool:
        """Has the reason for being away gone (at the desk / laptop in use)?"""
        if cause is AwayCause.IDLE:
            return sig.laptop_in_use is True and sig.at_desk is True
        return sig.at_desk is True

    # -- signals --------------------------------------------------------------

    def on_signals(self, sig: Signals) -> None:
        self._einsatz_signals(sig)
        self._zone_signals(sig)
        self._pc_signals(sig)
        self._session_signals(sig)

    def _pc_signals(self, sig: Signals) -> None:
        if not self.has_session or sig.pc_active is None:
            return
        if sig.pc_active:
            if TimerName.PC_DEBOUNCE not in self.timers:
                self.set_timer(
                    TimerName.PC_DEBOUNCE, sig.at + self.cfg.pc_debounce, sig.at
                )
        else:
            self.cancel_timer(TimerName.PC_DEBOUNCE)

    def _session_signals(self, sig: Signals) -> None:
        if self.state is TrackerState.IDLE:
            self._start_signals(sig)
            return
        self.cancel_timer(TimerName.START_DEBOUNCE)  # nothing left to start
        if self.state is TrackerState.WORKING:
            if self.hold_away is not None:
                # „Weiterarbeiten“: stay put until the cause has cleared once.
                if not self._cleared(self.hold_away, sig):
                    return
                self.hold_away = None
            self._check_away(sig)
        elif self.state in (TrackerState.AWAY, TrackerState.ASKING):
            if self.away_cause is AwayCause.DESK:
                self._desk_return_signals(sig)
            elif self._cleared(self.away_cause, sig):
                self._confirm_return(sig.at)
                self._check_away(sig)

    def _desk_return_signals(self, sig: Signals) -> None:
        """Back at the desk counts once presence has stayed on for the debounce.

        The time of the return is when presence first came back. A reading that
        says the desk is empty again drops it; an unknown one changes nothing.
        """
        due = self.timers.get(TimerName.DESK_RETURN)
        if sig.at_desk is True:
            if due is None:
                self.set_timer(
                    TimerName.DESK_RETURN,
                    sig.at + self.cfg.desk_return_debounce,
                    sig.at,
                )
            elif due <= sig.at:  # the debounce ran out unseen: this reading decides
                origin = self.origins.get(TimerName.DESK_RETURN)
                self.cancel_timer(TimerName.DESK_RETURN)
                self._confirm_return(origin or due - self.cfg.desk_return_debounce)
                self._check_away(sig)
        elif sig.at_desk is False and due is not None:
            self.cancel_timer(TimerName.DESK_RETURN)
            self._rearm_deferred(sig.at)

    def _rearm_deferred(self, now: datetime) -> None:
        """The return fell through: a timer that came due meanwhile fires now,
        with its original deadline (so the question and the stop keep their times).
        """
        cfg = self.cfg
        if self.state is TrackerState.AWAY and TimerName.AWAY not in self.timers:
            assert self.away_since is not None
            self.set_timer(TimerName.AWAY, self.away_since + cfg.away_delay)
        elif self.state is TrackerState.ASKING and (
            TimerName.AUTO_STOP not in self.timers
        ):
            assert self.asked_at is not None
            self.set_timer(TimerName.AUTO_STOP, self.asked_at + cfg.auto_stop)
        self.fire_due(now, skip=READING_TIMERS)

    def _confirm_return(self, at: datetime) -> None:
        """The person is back (T7 / T12), `at` being the moment they returned."""
        if self.state is TrackerState.AWAY:
            self.cancel_timer(TimerName.AWAY)
            self._back_to_work()
        elif self.state is TrackerState.ASKING:
            self._return_during_question(at)

    def _check_away(self, sig: Signals) -> None:
        if sig.at_desk is False:  # T5
            self._go_away(AwayCause.DESK, sig.at)
        elif sig.laptop_in_use is False:  # T6
            self._go_away(AwayCause.IDLE, sig.at)

    def _back_to_work(self) -> None:
        self.cancel_timer(TimerName.DESK_RETURN)
        self.state = TrackerState.WORKING
        self.away_since = self.away_cause = self.asked_at = None

    def _return_during_question(self, at: datetime) -> None:
        assert self.away_since is not None and self.open_id is not None
        brk = Break(self.new_id(), self.away_since, at, BreakStatus.PENDING)
        self.cancel_timer(TimerName.AUTO_STOP)
        self.effects.append(AddBreak(self.open_id, brk))
        self.pending_breaks.append(brk.id)
        self.break_sessions[brk.id] = self.open_id
        self._back_to_work()
        self.emit(EventName.RESUMED)
        self.emit(
            EventName.BREAK_QUESTION, break_id=brk.id, start=brk.start, end=brk.end
        )

    def _start_signals(self, sig: Signals) -> None:
        due = self.timers.get(TimerName.START_DEBOUNCE)
        if due is not None and due <= sig.at and sig.start_ok:  # T3, guard holds
            origin = self.origins.get(TimerName.START_DEBOUNCE)
            self.cancel_timer(TimerName.START_DEBOUNCE)
            self._open_work(
                origin or due - self.cfg.start_debounce, SessionSource.DETECTED
            )
        elif not sig.start_ok:  # T2
            self.cancel_timer(TimerName.START_DEBOUNCE)
            if sig.start_known:  # only a known „no“ re-arms
                self.rearm = False
        elif (  # T1
            not self.rearm
            and self.einsatz.phase is EinsatzPhase.NONE
            and TimerName.START_DEBOUNCE not in self.timers
        ):
            self.set_timer(
                TimerName.START_DEBOUNCE, sig.at + self.cfg.start_debounce, sig.at
            )

    # -- user actions ---------------------------------------------------------

    def on_action(self, act: UserAction) -> None:
        kind = act.kind
        asking = self.state is TrackerState.ASKING
        if kind is ActionKind.STOP_LEFT and asking:  # T9
            assert self.away_since is not None
            self._close_work(self.away_since, CloseReason.LEFT, rearm=True)
        elif kind is ActionKind.STOP_NOW and asking:  # T10
            self._close_work(act.at, CloseReason.NOW, rearm=True)
        elif kind is ActionKind.CONTINUE and asking:  # T11
            self.cancel_timer(TimerName.AUTO_STOP)
            cause = self.away_cause
            self._back_to_work()
            self.hold_away = cause
            self.emit(EventName.RESUMED)
        elif kind is ActionKind.STOP and self.has_session:  # T15
            self._close_work(act.at, CloseReason.MANUAL, rearm=True)
        elif kind in (ActionKind.DISCARD, ActionKind.DELETE) and self.has_session:
            sid = self._end_work()  # T16
            self._drop_breaks(sid)
            if kind is ActionKind.DISCARD:
                self.effects.append(DiscardSession(sid, "false_positive"))
                self.log("false_positive", session_id=sid)
            else:  # says nothing about the detection
                self.effects.append(DiscardSession(sid, "deleted"))
            self.emit(EventName.DISCARDED, session_id=sid)
            self.rearm = True
        elif kind in (ActionKind.BREAK_DEDUCT, ActionKind.BREAK_KEEP):  # T18, T19
            self._answer_break(act)
        elif kind is ActionKind.EINSATZ_ENDED and self.einsatz.check_pending:
            self._end_call(act.at)
        elif kind is ActionKind.CONFIRM_EINSATZ:
            self._confirm_late(act)
        else:
            self.ignored(kind)

    def _drop_breaks(self, session_id: str) -> None:
        """A discarded session takes its pending breaks with it."""
        for break_id, owner in list(self.break_sessions.items()):
            if owner == session_id:
                del self.break_sessions[break_id]
                self.pending_breaks.remove(break_id)

    def _answer_break(self, act: UserAction) -> None:
        if act.break_id not in self.pending_breaks:
            self.ignored(act.kind)
            return
        assert act.break_id is not None
        self.pending_breaks.remove(act.break_id)
        self.break_sessions.pop(act.break_id, None)
        status = (
            BreakStatus.DEDUCTED
            if act.kind is ActionKind.BREAK_DEDUCT
            else BreakStatus.KEPT
        )
        self.effects.append(SetBreakStatus(act.break_id, status))
        self.emit(EventName.BREAK_ANSWERED, break_id=act.break_id, status=status.value)

    def on_manual_start(self, ev: ManualStart) -> None:  # T4
        if self.state is not TrackerState.IDLE:
            self.log("ignored_action", action="manual_start", state=self.state.value)
            return
        self._open_work(ev.start, SessionSource.MANUAL)

    def on_manual_stop(self, ev: ManualStop) -> None:  # T15
        if not self.has_session:
            self.log("ignored_action", action="manual_stop", state=self.state.value)
            return
        self._close_work(ev.end, CloseReason.MANUAL, rearm=True)

    # -- Einsatz (§5.4) -------------------------------------------------------

    def _open_call(self) -> EinsatzCall | None:
        return next((c for c in reversed(self.calls) if c.ended_at is None), None)

    def _set_call(self, old: EinsatzCall, **changes: object) -> None:
        self.calls[self.calls.index(old)] = replace(old, **changes)

    def _einsatz_signals(self, sig: Signals) -> None:
        prior_home = self.last_home
        if sig.person_home is not None:
            self.last_home = sig.person_home
        ein = self.einsatz
        if ein.phase is EinsatzPhase.NONE:
            if sig.einsatz_alarm is not True:
                return
            self._call_starts(sig, prior_home)
        elif sig.einsatz_alarm is True and ein.check_pending:
            # a new alarm after a restart: the old call ends, a new one starts
            self._end_call(sig.at)
            self._call_starts(sig, prior_home)
        elif sig.einsatz_alarm is False and not ein.check_pending:
            self._end_call(sig.at)
            return
        ein = self.einsatz
        if ein.was_home is None and sig.person_home is not None:
            # the first known reading after the alarm decides
            ein = self.einsatz = replace(ein, was_home=sig.person_home)
        if (
            ein.phase is EinsatzPhase.PENDING
            and ein.was_home
            and sig.person_home is False
        ):
            self._call_confirmed_by_leaving()
        elif ein.check_pending and sig.einsatz_end is True:
            self._end_call(sig.at)

    def _call_starts(self, sig: Signals, prior_home: bool | None) -> None:
        sid = self.new_id()
        self.effects.append(
            OpenSession(sid, SessionKind.EINSATZ, sig.at, SessionSource.DETECTED, False)
        )
        self.calls.append(EinsatzCall(sid, sig.at))
        if sig.person_home is None:
            was_home = None  # decided by the first known reading
        else:
            # leaving in the very tick of the alarm still means: was home
            was_home = sig.person_home or prior_home is True
        self.einsatz = EinsatzSnapshot(
            alarm_at=sig.at, phase=EinsatzPhase.PENDING, was_home=was_home
        )
        self.cancel_timer(TimerName.START_DEBOUNCE)
        self.set_timer(TimerName.EINSATZ_CONFIRM, sig.at + self.cfg.einsatz_confirm)

    def _call_confirmed_by_leaving(self) -> None:  # T17
        call = self._open_call()
        alarm_at = self.einsatz.alarm_at
        assert call is not None and alarm_at is not None
        self.cancel_timer(TimerName.EINSATZ_CONFIRM)
        self.einsatz = replace(self.einsatz, phase=EinsatzPhase.ACTIVE)
        self._set_call(call, confirmed=True)
        self.effects.append(ConfirmEinsatz(call.session_id))
        if self.has_session:
            # time already spent away does not count; never before the start
            end = min(alarm_at, self.away_since or alarm_at)
            start = self.session_start
            if start is not None and end <= start:
                # the call began before this session: nothing of it is left
                sid = self._end_work()
                self._drop_breaks(sid)
                self.effects.append(DiscardSession(sid, "zero_length"))
                self.emit(EventName.DISCARDED, session_id=sid)
            else:
                self._close_work(end, CloseReason.EINSATZ)
        self.emit(
            EventName.EINSATZ_STARTED, session_id=call.session_id, alarm_at=alarm_at
        )

    def _end_call(self, at: datetime) -> None:
        call = self._open_call()
        self.einsatz = EinsatzSnapshot()
        self.cancel_timer(TimerName.EINSATZ_CONFIRM)
        if call is None:  # a snapshot without its call: just clear the phase
            return
        self.effects.append(CloseSession(call.session_id, at, CloseReason.EINSATZ))
        self._set_call(call, ended_at=at)
        self.set_timer(
            EINSATZ_EXPIRE_PREFIX + call.session_id, at + self.cfg.einsatz_expire
        )
        self.emit(EventName.EINSATZ_ENDED, session_id=call.session_id, end=at)

    def _confirm_late(self, act: UserAction) -> None:
        wanted = act.alarm_at
        matches = [
            c
            for c in self.calls
            if wanted is not None and abs(c.alarm_at - wanted) <= self.cfg.einsatz_match
        ]
        if not matches:
            self.log("einsatz_no_match", alarm_at=wanted)
            return
        call = min(matches, key=lambda c: abs(c.alarm_at - wanted))  # type: ignore[operator]
        if call.confirmed:
            return  # already confirmed (by leaving home): nothing to do
        self._set_call(call, confirmed=True)
        self.effects.append(ConfirmEinsatz(call.session_id))

    def _call_expired(self, session_id: str) -> None:
        call = next((c for c in self.calls if c.session_id == session_id), None)
        if call is None:
            return
        self.calls.remove(call)
        if not call.confirmed:
            self.effects.append(DiscardSession(session_id, "einsatz_unconfirmed"))
            self.log("einsatz_unconfirmed", session_id=session_id)

    # -- Bürotag from the office zone (§5.6b) ---------------------------------

    def _local_day(self, moment: datetime) -> date:
        return moment.astimezone(self.cfg.tz).date()

    def _midnight(self, day: date) -> datetime:
        return datetime.combine(day, time(0), tzinfo=self.cfg.tz).astimezone(UTC)

    def _zone_normalise(self, today: date) -> None:
        if self.zone.day != today:
            self.zone = replace(self.zone, day=today, seconds=0)

    def _zone_time_today(self, now: datetime) -> timedelta:
        today = self._local_day(now)
        since = self.zone.since
        assert since is not None  # only asked while a stay is running
        total = timedelta(seconds=self.zone.seconds if self.zone.day == today else 0)
        return total + (now - max(since, self._midnight(today)))

    def _zone_signals(self, sig: Signals) -> None:
        if sig.in_office_zone is None:
            return
        today = self._local_day(sig.at)
        self._zone_normalise(today)
        if sig.in_office_zone and self.zone.since is None:
            self.zone = replace(self.zone, since=sig.at)
            self._zone_arm(sig.at)
        elif not sig.in_office_zone and self.zone.since is not None:
            seconds = int(self._zone_time_today(sig.at).total_seconds())
            self.zone = replace(self.zone, seconds=seconds, since=None)
            self.cancel_timer(TimerName.BUERO_ZONE)

    def _zone_arm(self, now: datetime) -> None:
        today = self._local_day(now)
        if self.zone.marked_day == today:
            return
        remaining = self.cfg.office_zone_min - self._zone_time_today(now)
        midnight = self._midnight(today + timedelta(days=1))
        self.set_timer(TimerName.BUERO_ZONE, min(now + remaining, midnight))

    def _zone_tick(self, now: datetime) -> None:
        if self.zone.since is None:
            return
        today = self._local_day(now)
        self._zone_normalise(today)
        if self.zone.marked_day == today:
            return
        if self._zone_time_today(now) >= self.cfg.office_zone_min:
            self.zone = replace(self.zone, marked_day=today)
            self.effects.append(MarkBuerotag(today))
            self.emit(EventName.BUEROTAG_DETECTED, day=today)
        else:  # midnight: the new day starts counting from zero
            self._zone_arm(now)
