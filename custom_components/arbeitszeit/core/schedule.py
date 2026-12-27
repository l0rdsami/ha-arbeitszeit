from calendar import monthrange
from datetime import date, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from .model import AbsenceKind, Schedule

_DEFAULT_OFF = frozenset({"Augsburger Friedensfest", "Buß- und Bettag"})


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def month_span(day: date) -> tuple[date, date]:
    last = monthrange(day.year, day.month)[1]
    return day.replace(day=1), day.replace(day=last)


def holiday_default(name: str) -> bool:
    return name not in _DEFAULT_OFF


def put_version(
    schedules: Iterable[Schedule], version: Schedule, replacing: date | None = None
) -> list[Schedule]:
    kept = [s for s in schedules if s.valid_from not in (version.valid_from, replacing)]
    return sorted([*kept, version], key=lambda s: s.valid_from)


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
    if day in holidays or absence is not None:
        return 0
    return scheduled_minutes(day, schedules)


def holiday_names(
    holidays: Mapping[int, Mapping[str, Mapping[str, str]]],
    overrides: Mapping[str, bool] | None = None,
) -> dict[date, str]:
    switches = overrides or {}
    return {
        date.fromisoformat(entry["datum"]): name
        for payload in holidays.values()
        for name, entry in payload.items()
        if switches.get(name, holiday_default(name))
    }


def resolve_holidays(
    holidays: Mapping[int, Mapping[str, Mapping[str, str]]],
    overrides: Mapping[str, bool] | None = None,
) -> frozenset[date]:
    return frozenset(holiday_names(holidays, overrides))
