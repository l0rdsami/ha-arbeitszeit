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
