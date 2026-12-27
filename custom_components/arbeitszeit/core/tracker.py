from dataclasses import dataclass, fields, replace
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
    Gap,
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
    EINSATZ_UNKNOWN = "einsatz_unknown"
    CHECK = "check"


READING_TIMERS = (TimerName.START_DEBOUNCE, TimerName.DESK_RETURN)
ZONE_SEEN_STEP = timedelta(minutes=5)
DECISION_GRACE = timedelta(seconds=1)
MIN_KEPT = timedelta(minutes=1)

EINSATZ_EXPIRE_PREFIX = "einsatz_expire:"


class CloseReason(StrEnum):
    LEFT = "left"
    NOW = "now"
    AUTO = "auto"
    PC = "pc"
    MANUAL = "manual"
    EINSATZ = "einsatz"


KEPT_SHORT = (CloseReason.AUTO, CloseReason.LEFT, CloseReason.PC)


def stamp(moment: datetime | None) -> int | None:
    return None if moment is None else int(moment.timestamp())


class EventName(StrEnum):
    STARTED = "started"
    LEFT_DESK = "left_desk"
    RESUMED = "resumed"
    BREAK_QUESTION = "break_question"
    CHECK_QUESTION = "check_question"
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
    DISCARD = "discard"
    DELETE = "delete"
    STOP = "stop"
    BREAK_DEDUCT = "break_deduct"
    BREAK_KEEP = "break_keep"
    EINSATZ_ENDED = "einsatz_ended"
    CONFIRM_EINSATZ = "confirm_einsatz"
    MANUAL_START = "manual_start"
    MANUAL_STOP = "manual_stop"


ANSWERS = (ActionKind.STOP_LEFT, ActionKind.STOP_NOW, ActionKind.CONTINUE)
BOUND = (*ANSWERS, ActionKind.STOP, ActionKind.DISCARD)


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
    einsatz_unknown: timedelta = timedelta(minutes=5)
    office_zone_min: timedelta = timedelta(hours=1)
    desk_return_debounce: timedelta = timedelta(minutes=2)
    check_every: timedelta = timedelta(hours=2)
    check_wait: timedelta = timedelta(hours=1)
    laptop_after_desk: timedelta = timedelta(minutes=2)


@dataclass(frozen=True)
class Signals:
    at: datetime
    at_desk: bool | None = None
    desk_free_since: datetime | None = None
    desk_due: datetime | None = None
    laptop_online: bool | None = None
    laptop_in_use: bool | None = None
    pc_active: bool | None = None
    start_ok: bool = False
    start_known: bool = True
    person_home: bool | None = None
    einsatz_alarm: bool | None = None
    einsatz_end: bool | None = None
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
    moment: datetime | None = None
    session_id: str | None = None
    asked: int | None = None


Event = Signals | TimerFired | UserAction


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
class ClipWork:
    limit: datetime
    alarm: datetime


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
    | ClipWork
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
    covered: Callable[[datetime], datetime] | None = None,
) -> StepResult:
    event = _utc_event(event)
    run = _Run(snapshot, config, new_id, covered)
    if isinstance(event, TimerFired):
        run.on_timer_fired(event.name, event.at)
    else:
        run.fire_due(event.at, skip=READING_TIMERS)
        if isinstance(event, Signals):
            run.on_signals(event)
        else:
            run.on_action(event)
    return run.result()


def restore(
    snapshot: TrackerSnapshot,
    at: datetime,
    config: TrackerConfig,
    new_id: Callable[[], str],
    *,
    einsatz_alarm: bool | None,
) -> StepResult:
    at = at.astimezone(UTC)
    run = _Run(snapshot, config, new_id)
    run.pause_zone()
    run.timers.pop(TimerName.EINSATZ_UNKNOWN, None)
    run.fire_due(at, skip=READING_TIMERS)
    if run.einsatz.phase is not EinsatzPhase.NONE:
        run.restart_alarm(einsatz_alarm, at)
    for name, deadline in sorted(run.timers.items(), key=lambda i: (i[1], i[0])):
        if name in READING_TIMERS and deadline <= at:
            continue
        run.effects.append(SetTimer(name, deadline))
    return run.result()


def _utc(moment: datetime | None) -> datetime | None:
    return None if moment is None else moment.astimezone(UTC)


def _utc_event(event: Event) -> Event:
    return replace(
        event,
        **{
            f.name: _utc(value)
            for f in fields(event)
            if isinstance(value := getattr(event, f.name), datetime)
        },
    )


class _Run:
    def __init__(
        self,
        snap: TrackerSnapshot,
        cfg: TrackerConfig,
        new_id: Callable[[], str],
        covered: Callable[[datetime], datetime] | None = None,
    ) -> None:
        self.cfg, self.new_id, self.covered = cfg, new_id, covered
        self.state = snap.state
        self.open_session_id = snap.open_session_id
        self.away_since = _utc(snap.away_since)
        self.away_cause = snap.away_cause
        self.asked_at = _utc(snap.asked_at)
        self.rearm_required = snap.rearm_required
        self.hold_away = snap.hold_away
        self.open_session_start = _utc(snap.open_session_start)
        self.last_person_home = snap.last_person_home
        self.last_laptop_in_use = snap.last_laptop_in_use
        self.desk_floor = _utc(snap.desk_floor)
        self.desk_due = _utc(snap.desk_due)
        self.open_session_source = snap.open_session_source
        self.last_at_desk = snap.last_at_desk
        self.gaps = snap.gaps
        self.desk_seen = snap.desk_seen
        self.desk_left = _utc(snap.desk_left)
        self.laptop_off = snap.laptop_off
        self.laptop_on = _utc(snap.laptop_on)
        self.einsatz = replace(
            snap.einsatz,
            alarm_at=_utc(snap.einsatz.alarm_at),
            cut_at=_utc(snap.einsatz.cut_at),
            left_at=_utc(snap.einsatz.left_at),
        )
        self.timers = {n: d.astimezone(UTC) for n, d in snap.timers.items()}
        self.timer_origins = {
            n: d.astimezone(UTC) for n, d in snap.timer_origins.items()
        }
        self.pending_breaks = list(snap.pending_breaks)
        self.calls = [
            replace(c, alarm_at=c.alarm_at.astimezone(UTC), ended_at=_utc(c.ended_at))
            for c in snap.calls
        ]
        self.zone = replace(snap.zone, since=_utc(snap.zone.since))
        self.break_sessions = dict(snap.break_sessions)
        self.effects: list[Effect] = []

    def result(self) -> StepResult:
        state = {f.name: getattr(self, f.name) for f in fields(TrackerSnapshot)}
        state["pending_breaks"] = tuple(self.pending_breaks)
        state["calls"] = tuple(self.calls)
        return StepResult(TrackerSnapshot(**state), tuple(self.effects))

    def emit(self, event: EventName, **payload: object) -> None:
        self.effects.append(Emit(event, payload))

    def log(self, kind: str, **data: object) -> None:
        self.effects.append(Log(kind, data))

    def ignored(self, kind: StrEnum) -> None:
        self.log("ignored_action", action=kind.value, state=self.state.value)

    def set_timer(
        self, name: str, deadline: datetime, origin: datetime | None = None
    ) -> None:
        self.timers[name] = deadline
        if origin is not None:
            self.timer_origins[name] = origin
        self.effects.append(SetTimer(name, deadline))

    def cancel_timer(self, name: str) -> None:
        self.timer_origins.pop(name, None)
        if self.timers.pop(name, None) is not None:
            self.effects.append(CancelTimer(name))

    @property
    def has_session(self) -> bool:
        return self.open_session_id is not None

    def fire_due(self, at: datetime, skip: tuple[str, ...] = ()) -> None:
        while True:
            due = [(d, n) for n, d in self.timers.items() if d <= at and n not in skip]
            if not due:
                return
            deadline, name = min(due)
            del self.timers[name]
            self._timer(name, deadline, at)

    def on_timer_fired(self, name: str, at: datetime) -> None:
        deadline = self.timers.get(name)
        if deadline is None or deadline > at:
            return
        skip = tuple(n for n in READING_TIMERS if n != name)
        self.fire_due(at, skip=skip)

    def _timer(self, name: str, deadline: datetime, now: datetime) -> None:
        cfg = self.cfg
        if name in READING_TIMERS and self.desk_due is not None:
            self.set_timer(name, max(self.desk_due, now) + DECISION_GRACE)
            return
        origin = self.timer_origins.pop(name, None)
        if name == TimerName.START_DEBOUNCE:
            if self.state is TrackerState.IDLE:
                self._open_work(
                    origin or deadline - cfg.start_debounce, SessionSource.DETECTED
                )
        elif name == TimerName.DESK_RETURN:
            if self.hold_away is AwayCause.DESK:
                self._end_desk_hold(deadline, now)
            else:
                self._confirm_return(origin or deadline - cfg.desk_return_debounce)
        elif name == TimerName.AWAY:
            if (
                self.state is TrackerState.AWAY
                and TimerName.DESK_RETURN not in self.timers
            ):
                self.state = TrackerState.ASKING
                self.asked_at = deadline
                self.emit(
                    EventName.LEFT_DESK,
                    since=self.away_since,
                    cause=self.away_cause.value if self.away_cause else None,
                    session_id=self.open_session_id,
                    asked_at=deadline,
                )
                self.set_timer(TimerName.AUTO_STOP, deadline + cfg.auto_stop)
        elif name == TimerName.CHECK:
            if self.state is TrackerState.WORKING and self.hold_away is AwayCause.DESK:
                self.asked_at = deadline
                self.emit(
                    EventName.CHECK_QUESTION,
                    session_id=self.open_session_id,
                    start=self.open_session_start,
                    asked_at=deadline,
                )
                self.set_timer(TimerName.AUTO_STOP, deadline + cfg.check_wait)
        elif name == TimerName.AUTO_STOP:
            if TimerName.DESK_RETURN in self.timers:
                return
            if self.state is TrackerState.ASKING:
                if TimerName.PC_DEBOUNCE in self.timers:
                    return
                self._close_work(self.away_since or deadline, CloseReason.AUTO)
            elif self._check_open():
                self._close_work(self.asked_at, CloseReason.AUTO)
        elif name == TimerName.PC_DEBOUNCE:
            if self.has_session:
                self._pc_took_over(origin or deadline - cfg.pc_debounce)
        elif name == TimerName.EINSATZ_CONFIRM:
            if self.einsatz.phase is EinsatzPhase.PENDING and not self.einsatz.unseen:
                self.einsatz = replace(self.einsatz, phase=EinsatzPhase.ACTIVE)
        elif name == TimerName.EINSATZ_UNKNOWN:
            if self.einsatz.phase is not EinsatzPhase.NONE and self.einsatz.unseen:
                self._ask_call()
        elif name == TimerName.BUERO_ZONE:
            self._zone_tick(deadline)
        elif name.startswith(EINSATZ_EXPIRE_PREFIX):
            self._call_expired(name.removeprefix(EINSATZ_EXPIRE_PREFIX))

    def _open_work(self, start: datetime, source: SessionSource) -> None:
        if source is SessionSource.DETECTED and self.covered:
            start = self.covered(start)
        sid = self.new_id()
        self.effects.append(OpenSession(sid, SessionKind.WORK, start, source))
        self.open_session_id = sid
        self.open_session_start = start
        self.open_session_source = source
        self.desk_floor = start
        self.state = TrackerState.WORKING
        self.laptop_on = None
        self._back_at(start, sid)
        self.cancel_timer(TimerName.START_DEBOUNCE)
        self.emit(EventName.STARTED, session_id=sid, start=start)

    def _end_work(self) -> str:
        sid = self.open_session_id
        self.open_session_id = self.open_session_start = self.hold_away = None
        self.desk_floor = self.open_session_source = None
        self.state = TrackerState.IDLE
        self.away_since = self.away_cause = self.asked_at = None
        for name in (
            TimerName.AWAY,
            TimerName.AUTO_STOP,
            TimerName.PC_DEBOUNCE,
            TimerName.DESK_RETURN,
            TimerName.CHECK,
        ):
            self.cancel_timer(name)
        return sid

    def _kept_short(self) -> bool:
        return self.open_session_source not in (None, SessionSource.DETECTED)

    def _close_work(
        self, end: datetime, reason: CloseReason, *, rearm: bool = False
    ) -> None:
        start = self.open_session_start
        unanswered = reason is CloseReason.AUTO and self.state is TrackerState.ASKING
        if (
            reason in KEPT_SHORT
            and self._kept_short()
            and start is not None
            and end <= start
        ):
            shortest = self.cfg.pc_debounce if reason is CloseReason.PC else MIN_KEPT
            end = start + shortest
        sid = self._end_work()
        self.effects.append(CloseSession(sid, end, reason))
        self.emit(EventName.STOPPED, session_id=sid, end=end, reason=reason.value)
        if rearm:
            self.rearm_required = True
        if unanswered:
            self._note_gap(sid, start, end)

    def _note_gap(self, sid: str, start: datetime | None, end: datetime) -> None:
        if start is None or end > start:
            self.gaps = (*self.gaps, Gap(end, sid))
        elif not self._reopen_gap(sid):
            self.gaps = (*self.gaps, Gap(start))

    def _reopen_gap(self, sid: str) -> bool:
        if not any(g.new_id == sid for g in self.gaps):
            return False
        self.gaps = tuple(
            Gap(g.left, g.old_id) if g.new_id == sid else g for g in self.gaps
        )
        return True

    def _back_at(self, start: datetime, sid: str) -> None:
        today = self._local_day(start)
        kept = []
        for gap in self.gaps:
            if self._local_day(gap.left) < today:
                continue
            if gap.back is not None:
                kept.append(gap)
            elif start - gap.left >= MIN_KEPT:
                kept.append(replace(gap, back=start, new_id=sid))
        self.gaps = tuple(kept)

    def _pc_took_over(self, since: datetime) -> None:
        if self.state is TrackerState.ASKING and since >= self.asked_at:
            self._ask_about(self.away_since, since)
        self._close_work(since, CloseReason.PC)

    def _go_away(
        self, cause: AwayCause, since: datetime, earliest: datetime | None = None
    ) -> None:
        self.state = TrackerState.AWAY
        self.away_cause = cause
        self.away_since = since
        deadline = since + self.cfg.away_delay
        self.set_timer(TimerName.AWAY, max(deadline, earliest or deadline))

    @staticmethod
    def _cleared(sig: Signals) -> bool:
        return sig.laptop_in_use is True and sig.at_desk is True

    def on_signals(self, sig: Signals) -> None:
        self.desk_due = sig.desk_due
        self.last_at_desk = sig.at_desk
        self._end_due_hold(sig.at, absent_since=sig.desk_free_since)
        self.last_laptop_in_use = sig.laptop_in_use
        self._watch_arrivals(sig)
        self._einsatz_signals(sig)
        self._zone_signals(sig)
        self._pc_signals(sig)
        self._session_signals(sig)

    def _watch_arrivals(self, sig: Signals) -> None:
        if sig.at_desk is not False:
            self.desk_left = None
        elif self.desk_seen:
            self.desk_left = sig.desk_free_since or sig.at
        if sig.desk_due is None:
            self.desk_seen = sig.at_desk is True
        if sig.laptop_in_use is not True or sig.pc_active is not False:
            self.laptop_on = None
        elif self.laptop_off and self.state is TrackerState.IDLE:
            self.laptop_on = sig.at
        self.laptop_off = sig.laptop_in_use is False

    def _walked_off(self, sig: Signals) -> datetime | None:
        left, on = self.desk_left, self.laptop_on
        if (
            left is None
            or on is None
            or not left <= on <= sig.at <= left + self.cfg.laptop_after_desk
            or self.einsatz.phase is not EinsatzPhase.NONE
        ):
            return None
        return on

    def _ripe(
        self,
        name: str,
        wait: timedelta,
        at: datetime,
        absent_since: datetime | None = None,
    ) -> datetime | None:
        due = self.timers.get(name)
        if due is None or self.desk_due is not None:
            return None
        began = self.timer_origins.get(name) or due - wait
        if began + wait > at or (absent_since and absent_since <= began + wait):
            return None
        return began

    def _end_due_hold(
        self,
        now: datetime,
        since: datetime | None = None,
        absent_since: datetime | None = None,
    ) -> None:
        began = self._ripe(
            TimerName.DESK_RETURN, self.cfg.desk_return_debounce, now, absent_since
        )
        if self.hold_away is AwayCause.DESK and began is not None:
            self.cancel_timer(TimerName.DESK_RETURN)
            self._end_desk_hold(since or began + self.cfg.desk_return_debounce, now)
            self.fire_due(now, skip=READING_TIMERS)

    def _check_open(self) -> bool:
        return self.state is TrackerState.WORKING and self.asked_at is not None

    def _end_desk_hold(self, since: datetime, now: datetime) -> None:
        self.hold_away = None
        self.desk_floor = since
        self.cancel_timer(TimerName.CHECK)
        if self._check_open():
            self.cancel_timer(TimerName.AUTO_STOP)
            self.asked_at = None
        if self.last_laptop_in_use is False:
            self._go_away(AwayCause.IDLE, since, now)

    def _pc_signals(self, sig: Signals) -> None:
        if not self.has_session or sig.pc_active is None:
            return
        if sig.pc_active:
            if TimerName.PC_DEBOUNCE not in self.timers:
                self.set_timer(
                    TimerName.PC_DEBOUNCE, sig.at + self.cfg.pc_debounce, sig.at
                )
        elif TimerName.PC_DEBOUNCE in self.timers:
            self.cancel_timer(TimerName.PC_DEBOUNCE)
            if TimerName.DESK_RETURN not in self.timers:
                self._rearm_deferred(sig.at)

    def _session_signals(self, sig: Signals) -> None:
        if self.state is TrackerState.IDLE:
            self._start_signals(sig)
            return
        self.cancel_timer(TimerName.START_DEBOUNCE)
        if self.state is TrackerState.WORKING:
            if self.hold_away is AwayCause.DESK:
                self._desk_return_signals(sig)
                return
            if self.hold_away is not None:
                if not self._cleared(sig):
                    return
                self.hold_away = None
                self.desk_floor = sig.at
            self._check_away(sig)
        elif self.state in (TrackerState.AWAY, TrackerState.ASKING):
            self._desk_took_over(sig)
            if self.away_cause is AwayCause.DESK:
                self._desk_return_signals(sig)
            elif self._cleared(sig):
                self._confirm_return(sig.at)
                self._check_away(sig)

    def _desk_since(self, sig: Signals) -> datetime:
        floors = (self.desk_floor, self.open_session_start)
        return max(sig.desk_free_since or sig.at, *(f for f in floors if f))

    def _desk_took_over(self, sig: Signals) -> None:
        if (
            self.state is TrackerState.AWAY
            and self.away_cause is AwayCause.IDLE
            and sig.desk_free_since is not None
            and self.away_since is not None
            and (begun := self._desk_since(sig)) < self.away_since
        ):
            self._go_away(AwayCause.DESK, begun)

    def _desk_return_signals(self, sig: Signals) -> None:
        due = self.timers.get(TimerName.DESK_RETURN)
        if sig.at_desk is True:
            if due is None:
                self.set_timer(
                    TimerName.DESK_RETURN,
                    sig.at + self.cfg.desk_return_debounce,
                    sig.at,
                )
            elif began := self._ripe(
                TimerName.DESK_RETURN, self.cfg.desk_return_debounce, sig.at
            ):
                self.cancel_timer(TimerName.DESK_RETURN)
                self._confirm_return(began)
                self._check_away(sig)
                self.fire_due(sig.at, skip=READING_TIMERS)
        elif sig.at_desk is False:
            self.cancel_timer(TimerName.DESK_RETURN)
            self._rearm_deferred(sig.at)
        else:
            self.cancel_timer(TimerName.DESK_RETURN)

    def _rearm_deferred(self, now: datetime) -> None:
        cfg = self.cfg
        if self.state is TrackerState.AWAY and TimerName.AWAY not in self.timers:
            assert self.away_since is not None
            self.set_timer(TimerName.AWAY, self.away_since + cfg.away_delay)
        elif self.state is TrackerState.ASKING and (
            TimerName.AUTO_STOP not in self.timers
        ):
            assert self.asked_at is not None
            self.set_timer(TimerName.AUTO_STOP, self.asked_at + cfg.auto_stop)
        elif self._check_open() and TimerName.AUTO_STOP not in self.timers:
            self.set_timer(TimerName.AUTO_STOP, self.asked_at + cfg.check_wait)
        self.fire_due(now, skip=READING_TIMERS)

    def _confirm_return(self, at: datetime) -> None:
        self.desk_floor = at
        if self.state is TrackerState.AWAY:
            self.cancel_timer(TimerName.AWAY)
            self._back_to_work()
        elif self.state is TrackerState.ASKING:
            self._return_during_question(at)
        else:
            return
        if self.last_laptop_in_use is False:
            self._go_away(AwayCause.IDLE, at)

    def _check_away(self, sig: Signals) -> None:
        if self.state is not TrackerState.WORKING:
            return
        if sig.at_desk is False:
            self._go_away(AwayCause.DESK, self._desk_since(sig))
            self.fire_due(sig.at, skip=READING_TIMERS)
        elif sig.laptop_in_use is False:
            self._go_away(AwayCause.IDLE, sig.at)

    def _back_to_work(self) -> None:
        self.state = TrackerState.WORKING
        self.away_since = self.away_cause = self.asked_at = None

    def _return_during_question(self, at: datetime) -> None:
        assert self.away_since is not None
        self.cancel_timer(TimerName.AUTO_STOP)
        since = self.away_since
        self._back_to_work()
        self.emit(EventName.RESUMED)
        self._ask_about(since, at)

    def _ask_about(self, since: datetime, until: datetime) -> None:
        assert self.open_session_id is not None
        brk = Break(self.new_id(), since, until, BreakStatus.PENDING)
        for older in self.pending_breaks:
            self.effects.append(SetBreakStatus(older, BreakStatus.KEPT))
            self.emit(
                EventName.BREAK_ANSWERED, break_id=older, status=BreakStatus.KEPT.value
            )
        self.pending_breaks.clear()
        self.break_sessions.clear()
        self.effects.append(AddBreak(self.open_session_id, brk))
        self.pending_breaks.append(brk.id)
        self.break_sessions[brk.id] = self.open_session_id
        self.emit(
            EventName.BREAK_QUESTION, break_id=brk.id, start=brk.start, end=brk.end
        )

    def _start_signals(self, sig: Signals) -> None:
        began = self._ripe(TimerName.START_DEBOUNCE, self.cfg.start_debounce, sig.at)
        if began is not None and sig.start_ok:
            self.cancel_timer(TimerName.START_DEBOUNCE)
            self._open_work(began, SessionSource.DETECTED)
        elif not sig.start_ok:
            self.cancel_timer(TimerName.START_DEBOUNCE)
            if sig.start_known:
                self.rearm_required = False
        elif (
            not self.rearm_required
            and self.einsatz.phase is EinsatzPhase.NONE
            and TimerName.START_DEBOUNCE not in self.timers
        ):
            self.set_timer(
                TimerName.START_DEBOUNCE, sig.at + self.cfg.start_debounce, sig.at
            )
        if on := self._walked_off(sig):
            self._open_work(on, SessionSource.DETECTED)
            self._go_away(AwayCause.DESK, self.open_session_start)
            self.fire_due(sig.at, skip=READING_TIMERS)

    def _stale(self, act: UserAction) -> bool:
        kind, sid = act.kind, act.session_id
        if kind is ActionKind.EINSATZ_ENDED:
            return sid is not None and not self._is_open_call(sid)
        if kind not in BOUND:
            return False
        if sid is not None and sid != self.open_session_id:
            return True
        return kind in ANSWERS and act.asked not in (None, stamp(self.asked_at))

    def on_action(self, act: UserAction) -> None:
        kind = act.kind
        asking = self.state is TrackerState.ASKING
        if self._stale(act):
            self.ignored(kind)
            return
        if kind is ActionKind.STOP_LEFT and asking:
            assert self.away_since is not None
            self._close_work(self.away_since, CloseReason.LEFT, rearm=True)
        elif kind is ActionKind.STOP_NOW and (asking or self._check_open()):
            self._close_work(act.at, CloseReason.NOW, rearm=True)
        elif kind is ActionKind.CONTINUE and self._check_open():
            self.asked_at = None
            self.cancel_timer(TimerName.AUTO_STOP)
            self.set_timer(TimerName.CHECK, act.at + self.cfg.check_every)
        elif kind is ActionKind.CONTINUE and asking:
            self.cancel_timer(TimerName.AUTO_STOP)
            cause = self.away_cause
            self._back_to_work()
            self.hold_away = cause
            self.emit(EventName.RESUMED)
            self._end_due_hold(act.at, since=act.at)
        elif kind is ActionKind.MANUAL_START and self.state is TrackerState.IDLE:
            assert act.moment is not None
            self._open_work(act.moment, SessionSource.MANUAL)
            self.desk_floor = max(act.moment, act.at)
            if self.last_at_desk is False:
                self.hold_away = AwayCause.DESK
                self.set_timer(TimerName.CHECK, act.at + self.cfg.check_every)
        elif kind in (ActionKind.STOP, ActionKind.MANUAL_STOP) and self.has_session:
            self._close_work(act.moment or act.at, CloseReason.MANUAL, rearm=True)
        elif kind is ActionKind.DISCARD and self.has_session:
            sid = self._discard_work("false_positive")
            self._reopen_gap(sid)
            self.log("false_positive", session_id=sid)
            self.rearm_required = True
        elif kind is ActionKind.DELETE and self._is_open_call(act.session_id):
            self._delete_call()
        elif kind is ActionKind.DELETE and self.has_session:
            self._reopen_gap(self._discard_work("deleted"))
            self.rearm_required = True
        elif kind in (ActionKind.BREAK_DEDUCT, ActionKind.BREAK_KEEP):
            self._answer_break(act)
        elif kind is ActionKind.EINSATZ_ENDED and self.einsatz.check_pending:
            self._end_call(act.moment or act.at, act.at)
        elif kind is ActionKind.CONFIRM_EINSATZ:
            self._confirm_late(act)
        else:
            self.ignored(kind)

    def _discard_work(self, reason: str) -> str:
        sid = self._end_work()
        for break_id, owner in list(self.break_sessions.items()):
            if owner == sid:
                del self.break_sessions[break_id]
                self.pending_breaks.remove(break_id)
        self.effects.append(DiscardSession(sid, reason))
        self.emit(EventName.DISCARDED, session_id=sid)
        return sid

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

    def restart_alarm(self, alarm: bool | None, at: datetime) -> None:
        ein = self.einsatz
        if alarm is None:
            if not ein.check_pending:
                self.einsatz = replace(ein, unseen=True)
                self.set_timer(TimerName.EINSATZ_UNKNOWN, at + self.cfg.einsatz_unknown)
        else:
            self._alarm_seen(alarm=alarm)

    def _alarm_seen(self, *, alarm: bool) -> None:
        ein = self.einsatz
        self.cancel_timer(TimerName.EINSATZ_UNKNOWN)
        if alarm:
            pending = ein.check_pending and not ein.unseen
            self.einsatz = replace(ein, unseen=False, check_pending=pending)
        else:
            left = ein.unseen and ein.left_at is not None
            phase = EinsatzPhase.ACTIVE if left else ein.phase
            self.einsatz = replace(ein, unseen=False, phase=phase)
            self._ask_call()

    def _ask_call(self) -> None:
        ein, call = self.einsatz, self._open_call()
        if ein.check_pending or call is None:
            return
        self.einsatz = replace(ein, check_pending=True)
        self.emit(
            EventName.EINSATZ_CHECK, alarm_at=ein.alarm_at, session_id=call.session_id
        )

    def _open_call(self) -> EinsatzCall | None:
        return next((c for c in reversed(self.calls) if c.ended_at is None), None)

    def _is_open_call(self, session_id: str | None) -> bool:
        call = self._open_call()
        return call is not None and call.session_id == session_id

    def _delete_call(self) -> None:
        call = self._open_call()
        assert call is not None
        self.calls.remove(call)
        ein = self.einsatz
        self.einsatz = EinsatzSnapshot(deleted=not ein.check_pending or ein.unseen)
        self.cancel_timer(TimerName.EINSATZ_CONFIRM)
        self.cancel_timer(TimerName.EINSATZ_UNKNOWN)
        self.effects.append(DiscardSession(call.session_id, "deleted"))

    def _set_call(self, old: EinsatzCall, **changes: object) -> None:
        self.calls[self.calls.index(old)] = replace(old, **changes)

    def _einsatz_signals(self, sig: Signals) -> None:
        prior_home = self.last_person_home
        if sig.person_home is not None:
            self.last_person_home = sig.person_home
        ein = self.einsatz
        if ein.unseen and ein.left_at is None and sig.person_home is False:
            ein = self.einsatz = replace(ein, left_at=sig.at)
        if ein.phase is EinsatzPhase.NONE:
            if ein.deleted:
                if sig.einsatz_alarm is False:
                    self.einsatz = EinsatzSnapshot()
                return
            if sig.einsatz_alarm is not True:
                return
            self._call_starts(sig, prior_home)
        elif ein.unseen and sig.einsatz_alarm is not None:
            self._alarm_seen(alarm=sig.einsatz_alarm)
        elif sig.einsatz_alarm is True and ein.check_pending:
            self._end_call(sig.at)
            self._call_starts(sig, prior_home)
        elif sig.einsatz_alarm is False and not ein.check_pending:
            self._end_call(sig.at)
            return
        ein = self.einsatz
        if ein.was_home is None and sig.person_home is not None:
            ein = self.einsatz = replace(ein, was_home=sig.person_home)
        pending = ein.phase is EinsatzPhase.PENDING and ein.alarm_at is not None
        window = (
            None if ein.alarm_at is None else ein.alarm_at + self.cfg.einsatz_confirm
        )
        if (
            pending
            and not ein.unseen
            and ein.was_home
            and sig.person_home is False
            and (ein.left_at or sig.at) <= window
        ):
            self._call_confirmed_by_leaving()
        elif (ein.check_pending or ein.unseen) and sig.einsatz_end is True:
            self._end_call(sig.at)
        elif pending and sig.at >= window and not ein.unseen:
            self.einsatz = replace(ein, phase=EinsatzPhase.ACTIVE)

    def _call_starts(self, sig: Signals, prior_home: bool | None) -> None:
        sid = self.new_id()
        self.effects.append(
            OpenSession(sid, SessionKind.EINSATZ, sig.at, SessionSource.DETECTED, False)
        )
        self.calls.append(EinsatzCall(sid, sig.at))
        was_home = (
            None if sig.person_home is None else sig.person_home or prior_home is True
        )
        self.einsatz = EinsatzSnapshot(
            alarm_at=sig.at, phase=EinsatzPhase.PENDING, was_home=was_home
        )
        self.cancel_timer(TimerName.START_DEBOUNCE)
        self.set_timer(TimerName.EINSATZ_CONFIRM, sig.at + self.cfg.einsatz_confirm)

    def _call_confirmed_by_leaving(self) -> None:
        call = self._open_call()
        alarm_at = self.einsatz.alarm_at
        assert call is not None and alarm_at is not None
        self.cancel_timer(TimerName.EINSATZ_CONFIRM)
        self.einsatz = replace(self.einsatz, phase=EinsatzPhase.ACTIVE)
        self._set_call(call, confirmed=True)
        self.effects.append(ConfirmEinsatz(call.session_id))
        cut = limit = self.einsatz.cut_at or alarm_at
        if self.has_session:
            end = min(cut, self.away_since or cut)
            start = self.open_session_start
            if start is not None and cut <= start < alarm_at:
                end = min(alarm_at, self.away_since or alarm_at)
            if start is not None and end <= start:
                if self._kept_short() and cut > start:
                    limit = min(start + MIN_KEPT, cut)
                    self._close_work(limit, CloseReason.EINSATZ)
                else:
                    self._discard_work("zero_length")
            else:
                limit = end
                self._close_work(end, CloseReason.EINSATZ)
        self.effects.append(ClipWork(limit, alarm_at))
        self.emit(
            EventName.EINSATZ_STARTED, session_id=call.session_id, alarm_at=alarm_at
        )

    def _end_call(self, at: datetime, now: datetime | None = None) -> None:
        call = self._open_call()
        self.einsatz = EinsatzSnapshot(deleted=self.einsatz.unseen)
        self.cancel_timer(TimerName.EINSATZ_CONFIRM)
        self.cancel_timer(TimerName.EINSATZ_UNKNOWN)
        if call is None:
            return
        self.effects.append(CloseSession(call.session_id, at, CloseReason.EINSATZ))
        self._set_call(call, ended_at=at)
        self.set_timer(
            EINSATZ_EXPIRE_PREFIX + call.session_id,
            max(at, now or at) + self.cfg.einsatz_expire,
        )
        self.emit(EventName.EINSATZ_ENDED, session_id=call.session_id, end=at)

    def _confirm_late(self, act: UserAction) -> None:
        wanted = act.moment
        matches = [
            c
            for c in self.calls
            if wanted is not None and abs(c.alarm_at - wanted) <= self.cfg.einsatz_match
        ]
        if not matches:
            self.log("einsatz_no_match", alarm_at=wanted)
            return
        call = min(matches, key=lambda c: abs(c.alarm_at - wanted))
        if call.confirmed:
            return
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
        assert since is not None
        total = timedelta(seconds=self.zone.seconds if self.zone.day == today else 0)
        return total + (now - max(since, self._midnight(today)))

    def pause_zone(self) -> None:
        zone = self.zone
        if zone.since is None:
            return
        seen = zone.seen_at or zone.since
        day = self._local_day(seen)
        counted = max(zone.since, self._midnight(day))
        seconds = int((seen - counted).total_seconds()) if seen > counted else 0
        if zone.day == day:
            seconds += zone.seconds
        self.zone = replace(zone, day=day, seconds=seconds, since=None, seen_at=None)
        self.cancel_timer(TimerName.BUERO_ZONE)

    def _zone_signals(self, sig: Signals) -> None:
        if sig.in_office_zone is None:
            return
        today = self._local_day(sig.at)
        self._zone_normalise(today)
        zone = self.zone
        if sig.in_office_zone and zone.since is None:
            self.zone = replace(zone, since=sig.at, seen_at=sig.at)
            self._zone_arm(sig.at)
        elif sig.in_office_zone:
            if sig.at - (zone.seen_at or sig.at) >= ZONE_SEEN_STEP:
                self.zone = replace(zone, seen_at=sig.at)
        elif zone.since is not None:
            self._leave_zone(sig.at)

    def _leave_zone(self, at: datetime) -> None:
        self.zone = replace(
            self.zone,
            seconds=int(self._zone_time_today(at).total_seconds()),
            since=None,
            seen_at=None,
        )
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
        else:
            self._zone_arm(now)
