from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

from .model import AbsenceKind

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import date

    from .model import Schedule

_DEFAULT_OFF = frozenset({"Augsburger Friedensfest", "Buß- und Bettag"})

_ZERO_TARGET = frozenset(
    {
        AbsenceKind.URLAUB,
        AbsenceKind.KRANK,
        AbsenceKind.SONSTIGES,
        AbsenceKind.BUEROTAG,
    }
)


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def holiday_default(name: str) -> bool:
    return name not in _DEFAULT_OFF


def put_version(
    schedules: Iterable[Schedule], version: Schedule, replacing: date | None = None
) -> list[Schedule]:
    kept = [s for s in schedules if s.valid_from not in (version.valid_from, replacing)]
    return sorted([*kept, replace(version)], key=lambda s: s.valid_from)


def drop_version(schedules: Iterable[Schedule], valid_from: date) -> list[Schedule]:
    return [s for s in schedules if s.valid_from != valid_from]


def scheduled_minutes(day: date, schedules: Iterable[Schedule]) -> int:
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
    if day in holidays or absence in _ZERO_TARGET:
        return 0
    return scheduled_minutes(day, schedules)


def resolve_holidays(
    fetched: Mapping[int, Mapping[str, Mapping[str, str]]] | None,
    cached: Mapping[int, Mapping[str, Mapping[str, str]]] | None,
    overrides: Mapping[str, bool] | None = None,
) -> frozenset[date]:
    from datetime import date as _date

    switches = overrides or {}
    fresh, old = fetched or {}, cached or {}
    result: set[date] = set()
    for year in {*fresh, *old}:
        payload = fresh.get(year) or old.get(year) or {}
        result.update(
            _date.fromisoformat(entry["datum"])
            for name, entry in payload.items()
            if switches.get(name, name not in _DEFAULT_OFF)
        )
    return frozenset(result)
