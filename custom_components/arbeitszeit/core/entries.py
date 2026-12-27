from dataclasses import dataclass
from datetime import date, timedelta

TOLERANCE = 15
LONG_CALL = 5 * 60


@dataclass(frozen=True)
class Workday:
    day: date
    work: int
    target: int
    normal: int
    free: bool
    office: bool
    called: int
    before: int


@dataclass(frozen=True)
class Entry:
    first: date
    last: date
    kind: str
    minutes: int


def balance_day(days: list[Workday]) -> Workday:
    return next((d for d in reversed(days[:5]) if not d.free), days[4])


def day_entries(days: list[Workday], total: int) -> dict[date, tuple[str, int]]:
    balance = balance_day(days)
    found: dict[date, tuple[str, int]] = {}
    for d in days[:5]:
        if d is balance or d.free or d.office:
            continue
        if d.before:
            found[d.day] = "call", d.before
        elif d.called:
            after = min(d.target - d.called, d.work)
            if d.called <= LONG_CALL and after > 0:
                found[d.day] = "after", after
        elif d.work and d.target:
            found[d.day] = "full", d.normal
    full = sorted(
        (d for d in days if found.get(d.day, ("",))[0] == "full"),
        key=lambda d: (d.work, -d.day.toordinal()),
    )
    while full and sum(m for _, m in found.values()) > total + TOLERANCE:
        del found[full.pop(0).day]
    rest = total - sum(m for _, m in found.values())
    if balance.normal and abs(rest - balance.normal) <= TOLERANCE:
        found[balance.day] = "full", balance.normal
    elif rest > 0:
        found[balance.day] = "rest", rest
    return found


def joined(found: dict[date, tuple[str, int]]) -> list[Entry]:
    entries: list[Entry] = []
    for day, (kind, minutes) in sorted(found.items()):
        last = entries[-1] if entries else None
        if (
            last
            and kind == last.kind == "full"
            and day - last.last == timedelta(days=1)
        ):
            entries[-1] = Entry(last.first, day, kind, last.minutes + minutes)
        else:
            entries.append(Entry(day, day, kind, minutes))
    return entries
