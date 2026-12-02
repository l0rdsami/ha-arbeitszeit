"""Rules for manual edits: overlap, end before start, hours text, absence ranges.

Pure Python, no Home Assistant imports. Every rule that is broken raises a
`ValidationError` whose `key` names the (German) message in the translations.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from .model import AbsenceKind, SessionKind
from .schedule import scheduled_minutes

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date
    from zoneinfo import ZoneInfo

    from .model import Absence, Schedule, Session

_CLOCK = re.compile(r"([+-])?(\d+):(\d{2})")
_DECIMAL = re.compile(r"([+-])?(?:(\d+)(?:[.,](\d+))?|[.,](\d+))")
_FOREVER = datetime.max.replace(tzinfo=UTC)


class ValidationError(Exception):
    """A manual edit breaks a rule; `key` names the German message."""

    def __init__(self, key: str, **placeholders: str) -> None:
        super().__init__(key)
        self.key = key
        self.placeholders = placeholders


def parse_hours(text: str, *, allow_negative: bool = False) -> int:
    """'7:15', '7,25' or '7.25' -> minutes (rounded to the nearest minute)."""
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
        if not allow_negative:
            raise ValidationError("negative_hours", value=text)
        return -minutes
    return minutes


def check_times(start: datetime, end: datetime | None) -> None:
    """The end of a closed session must lie after its start."""
    if end is not None and end <= start:
        raise ValidationError("end_before_start")


def check_not_future(moment: datetime, now: datetime) -> None:
    """A start or end time may not lie after now."""
    if moment > now:
        raise ValidationError("in_future")


def check_no_overlap(
    sessions: Iterable[Session],
    kind: SessionKind,
    start: datetime,
    end: datetime | None,
    ignore_id: str | None = None,
) -> None:
    """No two sessions of one kind may overlap; an open one reaches to infinity."""
    new_end = end if end is not None else _FOREVER
    for other in sessions:
        if other.kind is not kind or other.id == ignore_id:
            continue
        other_end = other.end if other.end is not None else _FOREVER
        if start < other_end and other.start < new_end:
            raise ValidationError("session_overlap")


def split_absence_days(
    first: date,
    last: date,
    schedules: Iterable[Schedule],
    holidays: frozenset[date],
    kind: AbsenceKind | None = None,
) -> tuple[list[date], list[date]]:
    """(days to book, days skipped as free days or holidays).

    A Bürotag is a day worked from the office: weekends and holidays count too.
    """
    if last < first:
        raise ValidationError("range_end_before_start")
    schedules = list(schedules)
    bookable: list[date] = []
    skipped: list[date] = []
    day = first
    while day <= last:
        free = kind is not AbsenceKind.BUEROTAG and (
            day in holidays or scheduled_minutes(day, schedules) == 0
        )
        (skipped if free else bookable).append(day)
        day += timedelta(days=1)
    return bookable, skipped


def check_absence(
    days: Iterable[date],
    kind: AbsenceKind,
    sessions: Iterable[Session],
    absences: Iterable[Absence],
    tz: ZoneInfo,
    now: datetime,
    *,
    force: bool,
) -> None:
    """One absence per date; a day with a session needs `force`, except a Bürotag."""
    if force:
        return
    days = list(days)
    taken = sorted({a.date for a in absences} & set(days))
    if taken:
        raise ValidationError("absence_exists", days=_dates(taken))
    if kind is AbsenceKind.BUEROTAG:
        return  # a Bürotag is exactly a day with (home-office) sessions
    busy = [d for d in days if _has_session(sessions, d, tz, now)]
    if busy:
        raise ValidationError("absence_session_conflict", days=_dates(busy))


def check_credit_day(crosses_cutoff: bool, *, too_long: bool = False) -> None:
    """`credit_next_day` needs a call over the 22:00 mark that one flag can place."""
    if too_long:
        raise ValidationError("credit_day_too_long")
    if not crosses_cutoff:
        raise ValidationError("credit_day_not_applicable")


def _has_session(
    sessions: Iterable[Session], day: date, tz: ZoneInfo, now: datetime
) -> bool:
    lo = datetime.combine(day, datetime.min.time(), tzinfo=tz)
    hi = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=tz)
    return any(
        s.start < hi and (s.end if s.end is not None else now) > lo for s in sessions
    )


def _dates(days: Iterable[date]) -> str:
    return ", ".join(d.strftime("%d.%m.%Y") for d in days)
