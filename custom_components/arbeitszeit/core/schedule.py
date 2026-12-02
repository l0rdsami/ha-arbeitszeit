"""Target hours per date: schedules, holidays and absences."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .model import AbsenceKind

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import date

    from .model import Schedule

# Regional days that are off unless switched on (Bavaria defaults).
_DEFAULT_OFF = frozenset({"Augsburger Friedensfest", "Buß- und Bettag"})

_ZERO_TARGET = frozenset(
    {
        AbsenceKind.URLAUB,
        AbsenceKind.KRANK,
        AbsenceKind.SONSTIGES,
        AbsenceKind.BUEROTAG,
    }
)


def scheduled_minutes(day: date, schedules: Iterable[Schedule]) -> int:
    """Minutes the applicable schedule asks for on `day`'s weekday."""
    valid = [s for s in schedules if s.valid_from <= day]
    if not valid:
        return 0
    return max(valid, key=lambda s: s.valid_from).minutes[day.weekday()]


def target_minutes(
    day: date,
    schedules: Iterable[Schedule],
    holidays: frozenset[date] = frozenset(),
    absence: AbsenceKind | None = None,
) -> int:
    """Target minutes: 0 on holidays and full-day absences, Gleittag keeps it."""
    if day in holidays or absence in _ZERO_TARGET:
        return 0
    return scheduled_minutes(day, schedules)


def resolve_holidays(
    fetched: Mapping[str, Mapping[str, str]] | None,
    cached: Mapping[str, Mapping[str, str]] | None,
    overrides: Mapping[str, bool] | None = None,
) -> frozenset[date]:
    """Holiday dates from feiertage-api.de data; cache if the fetch failed."""
    from datetime import date as _date

    data = fetched if fetched is not None else cached
    if data is None:
        return frozenset()
    switches = overrides or {}
    return frozenset(
        _date.fromisoformat(entry["datum"])
        for name, entry in data.items()
        if switches.get(name, name not in _DEFAULT_OFF)
    )
