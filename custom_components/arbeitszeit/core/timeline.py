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


def day_blocks(
    sessions: Iterable[Session], day: date, tz: ZoneInfo, now: datetime
) -> list[Block]:
    lo = datetime.combine(day, time(0), tzinfo=tz).astimezone(UTC)
    hi = datetime.combine(day + timedelta(days=1), time(0), tzinfo=tz).astimezone(UTC)

    def minute(moment: datetime) -> int:
        if moment == hi:
            return DAY_MINUTES
        local = moment.astimezone(tz)
        return local.hour * 60 + local.minute

    def clip(first: datetime, last: datetime, low: datetime, high: datetime):
        start = max(first.astimezone(UTC), low)
        end = min(last.astimezone(UTC), high)
        return (start, end) if start < end else None

    found = []
    for s in sessions:
        span = clip(s.start, s.end or now, lo, hi)
        if span is None:
            continue
        gaps = [
            Gap(b.id, minute(cut[0]), minute(cut[1]))
            for b in s.breaks
            if b.status is BreakStatus.DEDUCTED and (cut := clip(b.start, b.end, *span))
        ]
        start = minute(span[0])
        found.append(Block(s, start, max(start, minute(span[1])), gaps))
    return found
