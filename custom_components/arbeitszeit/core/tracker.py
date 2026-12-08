"""Session state machine (IMPLEMENTATION §5.3, §5.4, §5.6, §5.6b).

Pure: `step(snapshot, event, config, new_id)` returns the new snapshot and the
effects the runtime has to carry out. No clock, no Home Assistant, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from zoneinfo import ZoneInfo

    from .model import Break, BreakStatus, SessionKind, SessionSource, TrackerSnapshot


class TimerName(StrEnum):
    START_DEBOUNCE = "start_debounce"
    AWAY = "away"
    AUTO_STOP = "auto_stop"
    PC_DEBOUNCE = "pc_debounce"
    EINSATZ_CONFIRM = "einsatz_confirm"
    BUERO_ZONE = "buero_zone"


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
    DISCARD = "discard"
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
    return StepResult(snapshot, ())  # stub: the implementation follows


def restore(
    snapshot: TrackerSnapshot,
    at: datetime,
    config: TrackerConfig,
    new_id: Callable[[], str],
    *,
    einsatz_alarm: bool | None,
) -> StepResult:
    """Resume after an HA restart (§5.6): fire what fell due, re-arm the rest."""
    return StepResult(snapshot, ())  # stub: the implementation follows
