"""Rules for manual edits: overlap, end before start, hours text, absence ranges.

STUB (tests-first commit): signatures only; behaviour follows in the next commit.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date, datetime

    from .model import Schedule, Session, SessionKind


class ValidationError(Exception):
    """A manual edit breaks a rule; `key` names the German message."""

    def __init__(self, key: str, **placeholders: str) -> None:
        super().__init__(key)
        self.key = key
        self.placeholders = placeholders


def parse_hours(text: str, *, allow_negative: bool = False) -> int:
    """'7:15', '7,25' or '7.25' -> minutes."""
    return 0


def check_times(start: datetime, end: datetime | None) -> None:
    """The end of a closed session must lie after its start."""


def check_no_overlap(
    sessions: Iterable[Session],
    kind: SessionKind,
    start: datetime,
    end: datetime | None,
    ignore_id: str | None = None,
) -> None:
    """No two sessions of one kind may overlap; an open one reaches to infinity."""


def split_absence_days(
    first: date,
    last: date,
    schedules: Iterable[Schedule],
    holidays: frozenset[date],
) -> tuple[list[date], list[date]]:
    """(days to book, days skipped as free days or holidays)."""
    return [], []
