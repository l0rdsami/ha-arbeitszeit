"""Plain data types of the time-accounting core (no Home Assistant imports)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum


class SessionKind(StrEnum):
    WORK = "work"
    EINSATZ = "einsatz"


class SessionSource(StrEnum):
    DETECTED = "detected"
    MANUAL = "manual"
    IMPORTED = "imported"
    EDITED = "edited"


class BreakStatus(StrEnum):
    PENDING = "pending"
    DEDUCTED = "deducted"
    KEPT = "kept"


class AbsenceKind(StrEnum):
    URLAUB = "urlaub"
    KRANK = "krank"
    GLEITTAG = "gleittag"
    SONSTIGES = "sonstiges"
    BUEROTAG = "buerotag"


class AbsenceSource(StrEnum):
    MANUAL = "manual"
    ZONE = "zone"


@dataclass(frozen=True)
class Break:
    id: str
    start: datetime
    end: datetime
    status: BreakStatus = BreakStatus.PENDING


@dataclass(frozen=True)
class Session:
    id: str
    kind: SessionKind
    start: datetime
    end: datetime | None = None
    source: SessionSource = SessionSource.MANUAL
    note: str = ""
    breaks: list[Break] = field(default_factory=list)
    # EINSATZ only
    confirmed: bool = True
    no_credit: bool = False
    employer_credit_minutes: int | None = None
    # Call over the 22:00 mark: credit it on the next day (True) or the day it
    # started (False); None = not chosen yet, nothing credited.
    credit_next_day: bool | None = None


@dataclass(frozen=True)
class Absence:
    id: str
    date: date
    kind: AbsenceKind
    source: AbsenceSource = AbsenceSource.MANUAL
    note: str = ""


@dataclass(frozen=True)
class Schedule:
    """Target minutes per weekday (Mon..Sun), valid from a date on."""

    valid_from: date
    minutes: tuple[int, int, int, int, int, int, int]


@dataclass(frozen=True)
class Adjustment:
    id: str
    date: date
    minutes: int
    reason: str = ""


@dataclass(frozen=True)
class Booking:
    date: date
    minutes: int
    note: str = ""


@dataclass(frozen=True)
class BalanceBase:
    start_date: date
    start_minutes: int = 0


class TrackerState(StrEnum):
    IDLE = "idle"
    WORKING = "working"
    AWAY = "away"
    ASKING = "asking"


class AwayCause(StrEnum):
    DESK = "desk"
    IDLE = "idle"


class EinsatzPhase(StrEnum):
    NONE = "none"
    PENDING = "pending"
    ACTIVE = "active"


class DetectionMode(StrEnum):
    SHADOW = "shadow"
    LIVE = "live"


@dataclass(frozen=True)
class EinsatzSnapshot:
    alarm_at: datetime | None = None
    phase: EinsatzPhase = EinsatzPhase.NONE


@dataclass(frozen=True)
class TrackerSnapshot:
    """What the state machine needs to resume exactly after a restart."""

    state: TrackerState = TrackerState.IDLE
    open_session_id: str | None = None
    away_since: datetime | None = None
    away_cause: AwayCause | None = None
    asked_at: datetime | None = None
    rearm_required: bool = False
    einsatz: EinsatzSnapshot = field(default_factory=EinsatzSnapshot)
    timers: dict[str, datetime] = field(default_factory=dict)
    reminder_sent_week: str | None = None  # ISO week, e.g. "2026-W49"


@dataclass(frozen=True)
class DetectionLogEntry:
    at: datetime
    verdict: str
    signals: dict[str, bool | int | float | str | None] = field(default_factory=dict)
    mode: DetectionMode = DetectionMode.SHADOW


@dataclass
class StoreData:
    """Everything the integration persists; all totals are recomputed from it."""

    sessions: list[Session] = field(default_factory=list)
    absences: list[Absence] = field(default_factory=list)
    schedules: list[Schedule] = field(default_factory=list)
    adjustments: list[Adjustment] = field(default_factory=list)
    bookings: list[Booking] = field(default_factory=list)
    balance_base: BalanceBase | None = None
    snapshot: TrackerSnapshot | None = None
    detection_log: list[DetectionLogEntry] = field(default_factory=list)
    shadow_sessions: list[Session] = field(default_factory=list)
    # Holiday payloads of feiertage-api.de per year, cached against outages.
    holidays: dict[int, dict[str, dict[str, str]]] = field(default_factory=dict)
    holidays_fetched_at: datetime | None = None
