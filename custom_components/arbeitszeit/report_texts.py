from datetime import date

from .core.entries import Entry
from .texts import WEEKDAYS


def clock(value: float) -> str:
    minutes = round(abs(value) * 60)
    return f"{minutes // 60}:{minutes % 60:02d}"


def day_label(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day:%d.%m.}"


def entry_line(entry: Entry) -> str:
    days = WEEKDAYS[entry.first.weekday()]
    if entry.last != entry.first:
        days += f"\N{EN DASH}{WEEKDAYS[entry.last.weekday()]}"
    hours = f"{clock(entry.minutes / 60)} h"
    if entry.kind == "full":
        return f"{days}: Ganztägige Mobilarbeit ({hours})"
    why = {"call": "bis zum Einsatz", "after": "nach dem Einsatz"}.get(
        entry.kind, "Rest der Woche"
    )
    return f"{days}: Anteilige Mobilarbeit {hours} ({why})"


def _calls(days: list[str], one: str, many: str) -> list[str]:
    if not days:
        return []
    named = ", ".join(day_label(date.fromisoformat(d)) for d in days)
    return [f"{len(days)} {one if len(days) == 1 else many} ({named})"]


def reminder(data: dict) -> str:
    lines = []
    if data["open_h"] > 0:
        total = clock(data["recorded_h"])
        lines.append(f"Diese Woche zu buchen: {total} h (Stand {data['stand']})")
        lines += data["entries"]
    lines += _calls(data["forms"], "Einsatz-Formular offen", "Einsatz-Formulare offen")
    lines += _calls(data["credits"], "Gutschrift offen", "Gutschriften offen")
    if last := data["before"]:
        lines.append(f"Vorwoche: noch {clock(last['open_h'])} h")
    return "\n".join(lines)


def clash(found: dict) -> str:
    week = f"{date.fromisoformat(found['date']):%d.%m.}"
    if found["stored"] is None:
        return f"Die Buchung der Woche ab {week} wurde inzwischen entfernt."
    stored = clock(found["stored"] / 60)
    return f"Für die Woche ab {week} sind inzwischen {stored} h gebucht."
