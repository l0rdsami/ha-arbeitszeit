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
    confirmed: bool = True
    no_credit: bool = False
    employer_credit_minutes: int | None = None
    credit_next_day: bool | None = None


@dataclass(frozen=True)
class Absence:
    id: str
    date: date
    kind: AbsenceKind
    source: AbsenceSource = AbsenceSource.MANUAL
    note: str = ""
    office_minutes: int | None = None


@dataclass(frozen=True)
class MailImport:
    uid: str
    sequence: int
    absence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Schedule:
    valid_from: date
    minutes: tuple[int, ...]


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


@dataclass(frozen=True)
class EinsatzSnapshot:
    alarm_at: datetime | None = None
    phase: EinsatzPhase = EinsatzPhase.NONE
    was_home: bool | None = False
    check_pending: bool = False
    deleted: bool = False
    unseen: bool = False
    cut_at: datetime | None = None
    left_at: datetime | None = None


@dataclass(frozen=True)
class EinsatzCall:
    session_id: str
    alarm_at: datetime
    confirmed: bool = False
    ended_at: datetime | None = None


@dataclass(frozen=True)
class OfficeZoneSnapshot:
    day: date | None = None
    seconds: int = 0
    since: datetime | None = None
    marked_day: date | None = None
    seen_at: datetime | None = None
    ask_day: date | None = None
    left_on: date | None = None
    unseen: bool = False


@dataclass(frozen=True)
class TrackerSnapshot:
    state: TrackerState = TrackerState.IDLE
    open_session_id: str | None = None
    away_since: datetime | None = None
    away_cause: AwayCause | None = None
    asked_at: datetime | None = None
    rearm_required: bool = False
    einsatz: EinsatzSnapshot = field(default_factory=EinsatzSnapshot)
    timers: dict[str, datetime] = field(default_factory=dict)
    reminder_sent_week: str | None = None
    pending_breaks: tuple[str, ...] = ()
    calls: tuple[EinsatzCall, ...] = ()
    zone: OfficeZoneSnapshot = field(default_factory=OfficeZoneSnapshot)
    hold_away: AwayCause | None = None
    open_session_start: datetime | None = None
    break_sessions: dict[str, str] = field(default_factory=dict)
    timer_origins: dict[str, datetime] = field(default_factory=dict)
    last_person_home: bool | None = None
    last_laptop_in_use: bool | None = None
    desk_floor: datetime | None = None
    desk_due: datetime | None = None
    open_session_source: SessionSource | None = None
    last_at_desk: bool | None = None


@dataclass(frozen=True)
class DetectionLogEntry:
    at: datetime
    verdict: str
    signals: dict[str, bool | int | float | str | None] = field(default_factory=dict)


@dataclass(frozen=True)
class ReportsSent:
    daily: date | None = None
    monthly: str | None = None
    reminder: str | None = None


@dataclass(frozen=True)
class Discarded:
    session: Session
    at: datetime
    snapshot: TrackerSnapshot | None = None


@dataclass
class StoreData:
    sessions: list[Session] = field(default_factory=list)
    absences: list[Absence] = field(default_factory=list)
    schedules: list[Schedule] = field(default_factory=list)
    adjustments: list[Adjustment] = field(default_factory=list)
    bookings: list[Booking] = field(default_factory=list)
    balance_base: BalanceBase | None = None
    snapshot: TrackerSnapshot | None = None
    detection_log: list[DetectionLogEntry] = field(default_factory=list)
    holidays: dict[int, dict[str, dict[str, str]]] = field(default_factory=dict)
    holidays_fetched_at: datetime | None = None
    mail_imports: list[MailImport] = field(default_factory=list)
    reports: ReportsSent | None = None
    last_discard: Discarded | None = None
