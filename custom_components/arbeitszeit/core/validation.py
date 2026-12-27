import re
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from .model import AbsenceKind, SessionKind
from .schedule import scheduled_minutes
from .timeline import cut, day_span, length, utc

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from datetime import date
    from zoneinfo import ZoneInfo

    from .model import Absence, Schedule, Session

_CLOCK = re.compile(r"([+-])?(\d+):(\d{2})")
_DECIMAL = re.compile(r"([+-])?(?:(\d+)(?:[.,](\d+))?|[.,](\d+))")
_FOREVER = datetime.max.replace(tzinfo=UTC)
_MINUTE = timedelta(minutes=1)


class ValidationError(Exception):
    def __init__(self, key: str, **placeholders: str) -> None:
        super().__init__(key)
        self.key = key
        self.placeholders = placeholders


MAX_BOOKING_MINUTES = 168 * 60
MAX_CREDIT_MINUTES = 24 * 60


def parse_hours(text: str) -> int:
    value = text.strip()
    if clock := _CLOCK.fullmatch(value):
        sign, hh, mm = clock.groups()
        if int(mm) > 59:
            raise ValidationError("invalid_hours", value=text)
        minutes = int(hh) * 60 + int(mm)
    elif decimal := _DECIMAL.fullmatch(value):
        sign, whole, fraction, bare = decimal.groups()
        hours = Decimal(f"{whole or '0'}.{fraction or bare or '0'}")
        minutes = int((hours * 60).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    else:
        raise ValidationError("invalid_hours", value=text)
    if sign == "-" and minutes:
        raise ValidationError("negative_hours", value=text)
    return minutes


def check_booking_minutes(minutes: int, text: str) -> None:
    if minutes > MAX_BOOKING_MINUTES:
        raise ValidationError("booking_too_long", value=text)


def check_credit_minutes(minutes: int, text: str) -> None:
    if minutes > MAX_CREDIT_MINUTES:
        raise ValidationError("credit_too_long", value=text)


def check_times(start: datetime, end: datetime | None) -> None:
    if end is not None and end.astimezone(UTC) <= start.astimezone(UTC):
        raise ValidationError("end_before_start")


def check_not_future(moment: datetime | None, now: datetime) -> None:
    if moment is not None and moment > now:
        raise ValidationError("in_future")


def check_no_overlap(
    sessions: Iterable[Session],
    kind: SessionKind,
    start: datetime,
    end: datetime | None,
    ignore_id: str | None = None,
) -> None:
    if any(
        s.kind is kind
        and s.id != ignore_id
        and start < (s.end or _FOREVER)
        and s.start < (end or _FOREVER)
        for s in sessions
    ):
        raise ValidationError("session_overlap")


def split_absence_days(
    first: date,
    last: date,
    schedules: Sequence[Schedule],
    holidays: frozenset[date],
    kind: AbsenceKind | None = None,
) -> tuple[list[date], list[date]]:
    if last < first:
        raise ValidationError("range_end_before_start")
    bookable: list[date] = []
    skipped: list[date] = []
    for i in range((last - first).days + 1):
        day = first + timedelta(days=i)
        free = skippable(day, schedules, holidays, kind)
        (skipped if free else bookable).append(day)
    return bookable, skipped


def skippable(
    day: date,
    schedules: Sequence[Schedule],
    holidays: frozenset[date],
    kind: AbsenceKind | None,
) -> bool:
    return kind is not AbsenceKind.BUEROTAG and (
        day in holidays or scheduled_minutes(day, schedules) == 0
    )


def absence_run(
    absences: Iterable[Absence],
    day: date,
    schedules: Sequence[Schedule],
    holidays: frozenset[date],
) -> list[Absence]:
    found = {a.date: a for a in absences}
    start = found.get(day)
    if start is None:
        return []
    run = [start]
    first, last = min(found), max(found)
    for step in (timedelta(days=1), timedelta(days=-1)):
        probe = day + step
        while first <= probe <= last:
            other = found.get(probe)
            if other and (other.kind, other.note) == (start.kind, start.note):
                run.append(other)
            elif other or not skippable(probe, schedules, holidays, start.kind):
                break
            probe += step
    return sorted(run, key=lambda a: a.date)


def check_absence(
    days: Iterable[date],
    kind: AbsenceKind,
    sessions: Sequence[Session],
    absences: Iterable[Absence],
    tz: ZoneInfo,
    now: datetime,
    *,
    force: bool,
) -> None:
    if force:
        return
    days = list(days)
    taken = sorted({a.date for a in absences} & set(days))
    if taken:
        raise ValidationError("absence_exists", days=_dates(taken))

    def busy(day: date) -> bool:
        first, last = day_span(day, tz)
        return any(s.start < last and (s.end or now) > first for s in sessions)

    if kind is not AbsenceKind.BUEROTAG and (clash := list(filter(busy, days))):
        raise ValidationError("absence_session_conflict", days=_dates(clash))


def _dates(days: Iterable[date]) -> str:
    return ", ".join(d.strftime("%d.%m.%Y") for d in days)


def overlapping(
    sessions: Iterable[Session],
    entered: Session,
    ignore_id: str | None,
    now: datetime,
) -> list[Session]:
    span = utc(entered.start, entered.end or now)
    return [
        s
        for s in sessions
        if s.kind is not entered.kind
        and s.id != ignore_id
        and (s.kind is SessionKind.WORK or s.confirmed)
        and length(cut(span, utc(s.start, s.end or now))) >= _MINUTE
    ]
