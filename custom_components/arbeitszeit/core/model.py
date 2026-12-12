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
class MailImport:
    """What an imported vacation invite (its UID) booked, to update or cancel it."""

    uid: str
    sequence: int
    absence_ids: tuple[str, ...] = ()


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
    # Was the person at home when the alarm came (only then can leaving confirm)?
    # None = unknown at alarm time; decided by the first known reading after it.
    was_home: bool | None = False
    # After an HA restart the alarm automation's run is lost: the helper reading
    # "off" is then not an end (IMPLEMENTATION 5.4), the user is asked instead.
    check_pending: bool = False


@dataclass(frozen=True)
class EinsatzCall:
    """A call the tracker still has to settle: confirm late, or expire."""

    session_id: str
    alarm_at: datetime
    confirmed: bool = False
    ended_at: datetime | None = None  # None while the call is running


@dataclass(frozen=True)
class OfficeZoneSnapshot:
    """Time spent in the office zone on one local day (Bürotag, 5.6b)."""

    day: date | None = None
    seconds: int = 0  # of finished stays on `day`
    since: datetime | None = None  # start of the current stay, None = outside
    marked_day: date | None = None  # Bürotag already created for this day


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
    # Break ids still waiting for „abziehen?“ (answers may arrive after the stop).
    pending_breaks: tuple[str, ...] = ()
    calls: tuple[EinsatzCall, ...] = ()
    zone: OfficeZoneSnapshot = field(default_factory=OfficeZoneSnapshot)
    # After „Weiterarbeiten“: T5/T6 stay off until this cause has cleared once.
    hold_away: AwayCause | None = None
    # Start of the open work session (T17 never closes before it).
    open_session_start: datetime | None = None
    # break id -> session id, so discarding a session drops its pending breaks
    break_sessions: dict[str, str] = field(default_factory=dict)
    # when a debounced timer's condition first held (start / PC takeover)
    timer_origins: dict[str, datetime] = field(default_factory=dict)
    # last known person_home reading (a same-tick alarm + leaving needs it)
    last_person_home: bool | None = None


class ReviewStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    REJECTED = "rejected"


@dataclass(frozen=True)
class ShadowSession:
    """A detected session in shadow mode: nothing is booked until it is reviewed."""

    session: Session  # as detected; `end=None` while it runs
    review: ReviewStatus = ReviewStatus.PENDING
    cause: str = ""  # how it ended (the tracker's close reason)
    reviewed_at: datetime | None = None
    result_id: str | None = None  # the real session a review created
    # reviewed time minus detected time, in seconds (0 when confirmed as is)
    start_deviation_s: int | None = None
    end_deviation_s: int | None = None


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
    # Holiday payloads of feiertage-api.de per year, cached against outages.
    holidays: dict[int, dict[str, dict[str, str]]] = field(default_factory=dict)
    holidays_fetched_at: datetime | None = None
    # shadow mode (IMPLEMENTATION 5.5): detected sessions awaiting / after review
    shadow_sessions: list[ShadowSession] = field(default_factory=list)
    # sessions added by hand while detection ran in shadow mode and no detected
    # session covered them: start times of the missed detections
    missed_detections: list[datetime] = field(default_factory=list)
    # vacation mails already imported (IMPLEMENTATION 5.8)
    mail_imports: list[MailImport] = field(default_factory=list)
