from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING

from .model import BreakStatus

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date
    from zoneinfo import ZoneInfo

    from .model import Session

DAY_MINUTES = 24 * 60

type Span = tuple[datetime, datetime]


@dataclass(frozen=True)
class Gap:
    break_id: str
    start: int
    end: int


@dataclass(frozen=True)
class Block:
    session: Session
    start: int
    end: int
    gaps: list[Gap]


def utc(start: datetime, end: datetime) -> Span:
    return start.astimezone(UTC), end.astimezone(UTC)


def cut(a: Span, b: Span) -> Span:
    return max(a[0], b[0]), min(a[1], b[1])


def length(span: Span) -> timedelta:
    return max(span[1] - span[0], timedelta(0))


def day_span(day: date, tz: ZoneInfo) -> Span:
    following = day + timedelta(days=1)
    return utc(
        datetime.combine(day, time(0), tzinfo=tz),
        datetime.combine(following, time(0), tzinfo=tz),
    )


def day_blocks(
    sessions: Iterable[Session], day: date, tz: ZoneInfo, now: datetime
) -> list[Block]:
    window = day_span(day, tz)

    def minute(moment: datetime) -> int:
        local = moment.astimezone(tz)
        return DAY_MINUTES if moment == window[1] else local.hour * 60 + local.minute

    found = []
    for s in sessions:
        span = cut(utc(s.start, s.end or now), window)
        if not length(span):
            continue
        gaps = [
            Gap(b.id, *map(minute, gap))
            for b in s.breaks
            if b.status is BreakStatus.DEDUCTED
            and length(gap := cut(utc(b.start, b.end), span))
        ]
        start, end = map(minute, span)
        found.append(Block(s, start, max(start, end), gaps))
    return found
