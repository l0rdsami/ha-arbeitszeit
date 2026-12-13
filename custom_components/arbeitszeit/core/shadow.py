from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .model import (
    Break,
    BreakStatus,
    ReviewStatus,
    Session,
    SessionKind,
    SessionSource,
    ShadowSession,
)
from .validation import ValidationError, check_times

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import date, datetime
    from zoneinfo import ZoneInfo

WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
EN_DASH = "\N{EN DASH}"


@dataclass(frozen=True)
class ShadowReport:
    confirmed: int = 0
    corrected: int = 0
    rejected: int = 0
    pending: int = 0
    missed: int = 0
    average_start_deviation_min: float | None = None
    average_end_deviation_min: float | None = None
    false_positive_causes: dict[str, int] = field(default_factory=dict)


def _clock(moment: datetime, tz: ZoneInfo) -> str:
    return moment.astimezone(tz).strftime("%H:%M")


def review_text(shadow: ShadowSession, tz: ZoneInfo) -> str:
    session = shadow.session
    assert session.end is not None
    start = session.start.astimezone(tz)
    text = (
        f"Erkannt: {WEEKDAYS[start.weekday()]} "
        f"{_clock(session.start, tz)}{EN_DASH}{_clock(session.end, tz)}"
    )
    if session.breaks:
        away = ", ".join(
            f"{_clock(b.start, tz)}{EN_DASH}{_clock(b.end, tz)}" for b in session.breaks
        )
        text += f" (Weg {away})"
    return f"{text}. Stimmt das?"


def _guard(shadow: ShadowSession) -> None:
    if shadow.review is not ReviewStatus.PENDING:
        raise ValidationError("shadow_already_reviewed")
    if shadow.session.end is None:
        raise ValidationError("shadow_still_open")


def _clipped(breaks: list[Break], begin: datetime, finish: datetime) -> list[Break]:
    clipped = [
        replace(b, start=max(b.start, begin), end=min(b.end, finish)) for b in breaks
    ]
    return [b for b in clipped if b.start < b.end]


def _deducted(breaks: list[Break]) -> list[Break]:
    return [replace(b, status=BreakStatus.DEDUCTED) for b in breaks]


def confirm(
    shadow: ShadowSession, new_id: str, at: datetime
) -> tuple[ShadowSession, Session]:
    _guard(shadow)
    detected = shadow.session
    session = Session(
        id=new_id,
        kind=SessionKind.WORK,
        start=detected.start,
        end=detected.end,
        source=SessionSource.DETECTED,
        breaks=_deducted(detected.breaks),
    )
    reviewed = replace(
        shadow,
        review=ReviewStatus.CONFIRMED,
        reviewed_at=at,
        result_id=new_id,
        start_deviation_s=0,
        end_deviation_s=0,
    )
    return reviewed, session


def correct(
    shadow: ShadowSession,
    new_id: str,
    at: datetime,
    start: datetime | None,
    end: datetime | None,
) -> tuple[ShadowSession, Session]:
    _guard(shadow)
    if start is None and end is None:
        raise ValidationError("nothing_to_change")
    detected = shadow.session
    assert detected.end is not None
    begin = start or detected.start
    finish = end or detected.end
    check_times(begin, finish)
    session = Session(
        id=new_id,
        kind=SessionKind.WORK,
        start=begin,
        end=finish,
        source=SessionSource.EDITED,
        breaks=_deducted(_clipped(detected.breaks, begin, finish)),
    )
    reviewed = replace(
        shadow,
        review=ReviewStatus.CORRECTED,
        reviewed_at=at,
        result_id=new_id,
        start_deviation_s=round((begin - detected.start).total_seconds()),
        end_deviation_s=round((finish - detected.end).total_seconds()),
    )
    return reviewed, session


def reject(shadow: ShadowSession, at: datetime) -> ShadowSession:
    _guard(shadow)
    return replace(shadow, review=ReviewStatus.REJECTED, reviewed_at=at)


def report(
    shadows: Sequence[ShadowSession],
    missed: Sequence[datetime],
    first: date,
    last: date,
    tz: ZoneInfo,
) -> ShadowReport:

    def in_range(moment: datetime) -> bool:
        return first <= moment.astimezone(tz).date() <= last

    chosen = [s for s in shadows if in_range(s.session.start)]
    status = Counter(s.review for s in chosen)
    kept = [
        s
        for s in chosen
        if s.review in (ReviewStatus.CONFIRMED, ReviewStatus.CORRECTED)
        and s.start_deviation_s is not None
        and s.end_deviation_s is not None
    ]

    def average(values: list[int]) -> float | None:
        return sum(values) / len(values) / 60 if values else None

    causes = Counter(
        s.cause or "unknown" for s in chosen if s.review is ReviewStatus.REJECTED
    )
    return ShadowReport(
        confirmed=status[ReviewStatus.CONFIRMED],
        corrected=status[ReviewStatus.CORRECTED],
        rejected=status[ReviewStatus.REJECTED],
        pending=status[ReviewStatus.PENDING],
        missed=sum(1 for m in missed if in_range(m)),
        average_start_deviation_min=average([s.start_deviation_s for s in kept]),  # type: ignore[misc]
        average_end_deviation_min=average([s.end_deviation_s for s in kept]),  # type: ignore[misc]
        false_positive_causes=dict(causes),
    )
