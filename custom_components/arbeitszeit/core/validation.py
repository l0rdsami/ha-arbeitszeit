import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from .model import AbsenceKind, BreakStatus, SessionKind, SessionSource
from .schedule import scheduled_minutes

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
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
    if last < first:
        raise ValidationError("range_end_before_start")
    schedules = list(schedules)
    bookable: list[date] = []
    skipped: list[date] = []
    day = first
    while day <= last:
        free = skippable(day, schedules, holidays, kind)
        (skipped if free else bookable).append(day)
        day += timedelta(days=1)
    return bookable, skipped


def skippable(
    day: date,
    schedules: Iterable[Schedule],
    holidays: frozenset[date],
    kind: AbsenceKind | None,
) -> bool:
    return kind is not AbsenceKind.BUEROTAG and (
        day in holidays or scheduled_minutes(day, schedules) == 0
    )


def absence_run(
    absences: Iterable[Absence],
    day: date,
    schedules: Iterable[Schedule],
    holidays: frozenset[date],
) -> list[Absence]:
    found = {a.date: a for a in absences}
    start = found.get(day)
    if start is None:
        return []
    schedules = list(schedules)
    run = [start]
    for step in (1, -1):
        probe = day
        while min(found) <= probe + timedelta(days=step) <= max(found):
            probe += timedelta(days=step)
            other = found.get(probe)
            if other is None and skippable(probe, schedules, holidays, start.kind):
                continue
            if other is None or (other.kind, other.note) != (start.kind, start.note):
                break
            run.append(other)
    return sorted(run, key=lambda a: a.date)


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
    if force:
        return
    days = list(days)
    taken = sorted({a.date for a in absences} & set(days))
    if taken:
        raise ValidationError("absence_exists", days=_dates(taken))
    if kind is AbsenceKind.BUEROTAG:
        return
    busy = [d for d in days if _has_session(sessions, d, tz, now)]
    if busy:
        raise ValidationError("absence_session_conflict", days=_dates(busy))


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


def overlapping(
    sessions: Iterable[Session], entered: Session, ignore_id: str | None = None
) -> list[Session]:
    other = (
        SessionKind.EINSATZ if entered.kind is SessionKind.WORK else SessionKind.WORK
    )
    end = entered.end or _FOREVER
    return [
        s
        for s in sessions
        if s.kind is other
        and s.id != ignore_id
        and (s.kind is SessionKind.WORK or s.confirmed)
        and min(end, s.end or _FOREVER) - max(entered.start, s.start) >= _MINUTE
    ]


def carve(
    session: Session, holes: Iterable[Session], new_id: Callable[[], str]
) -> list[Session]:
    spans = [(session.start, session.end or _FOREVER)]
    for hole in holes:
        stop = hole.end or _FOREVER
        spans = [
            (a, b)
            for start, end in spans
            for a, b in ((start, min(end, hole.start)), (max(start, stop), end))
            if b - a >= _MINUTE
        ]
    keeps = len(spans) - 1 if session.end is None else 0
    seen: set[str] = set()
    pieces = []
    for i, (start, end) in enumerate(spans):
        breaks = []
        for b in session.breaks:
            if (z := min(b.end, end)) - (a := max(b.start, start)) >= _MINUTE:
                again = b.id in seen and b.status is not BreakStatus.PENDING
                bid = new_id() if again else b.id
                seen.add(b.id)
                breaks.append(replace(b, id=bid, start=a, end=z))
        pieces.append(
            replace(
                session,
                id=session.id if i == keeps else new_id(),
                start=start,
                end=None if end is _FOREVER else end,
                breaks=breaks,
                source=SessionSource.EDITED,
            )
        )
    return pieces


def cut_out(
    sessions: list[Session], session_id: str, new_id: Callable[[], str]
) -> dict[str, list[Session]]:
    entered = next((s for s in sessions if s.id == session_id), None)
    if entered is None or not (entered.kind is SessionKind.WORK or entered.confirmed):
        return {}
    others = overlapping(sessions, entered, session_id)
    if not others:
        return {}
    if entered.kind is SessionKind.EINSATZ:
        return {s.id: carve(s, [entered], new_id) for s in others}
    if not (pieces := carve(entered, others, new_id)):
        raise ValidationError("einsatz_covers_work")
    return {entered.id: pieces}
