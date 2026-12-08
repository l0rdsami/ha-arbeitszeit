"""Shadow-mode review rules and report (IMPLEMENTATION §5.5).

Pure: no clock, no Home Assistant. STUB: behaviour follows with the tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .model import Session, ShadowSession

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import date, datetime
    from zoneinfo import ZoneInfo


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


def review_text(shadow: ShadowSession, tz: ZoneInfo) -> str:
    return ""


def confirm(
    shadow: ShadowSession, new_id: str, at: datetime
) -> tuple[ShadowSession, Session]:
    return shadow, shadow.session


def correct(
    shadow: ShadowSession,
    new_id: str,
    at: datetime,
    start: datetime | None,
    end: datetime | None,
) -> tuple[ShadowSession, Session]:
    return shadow, shadow.session


def reject(shadow: ShadowSession, at: datetime) -> ShadowSession:
    return shadow


def report(
    shadows: Sequence[ShadowSession],
    missed: Sequence[datetime],
    first: date,
    last: date,
    tz: ZoneInfo,
) -> ShadowReport:
    return ShadowReport()
