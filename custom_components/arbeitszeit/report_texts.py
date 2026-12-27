from datetime import date, datetime

from .core.entries import Entry
from .texts import ABSENCE_LABELS, WEEKDAYS

DOT = " \N{MIDDLE DOT} "
MONTHS = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)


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


def daily(data: dict, today: date) -> str:
    day = date.fromisoformat(data["date"])
    label = "Heute" if day == today else day_label(day)
    week = clock(data["week_h"])
    if data["week_target_h"]:
        week += f" von {clock(data['week_target_h'])}"
    return f"{label} {clock(data['tracked_h'])} h{DOT}Woche {week} h"


def _einsatz(data: dict) -> str:
    total, guessed = data["einsatz_h"], data["einsatz_estimated_h"]
    if not total:
        return ""
    if not guessed:
        mark = ""
    elif clock(guessed) == clock(total):
        mark = " (geschätzt)"
    else:
        mark = f" (davon {clock(guessed)} h geschätzt)"
    return f"\nEinsatz {clock(total)} h{mark}"


def _call(call: dict) -> str:
    start = datetime.fromisoformat(call["start"])
    end = datetime.fromisoformat(call["end"])
    return f"{day_label(start.date())} {start:%H:%M}\N{EN DASH}{end:%H:%M}"


def monthly(data: dict) -> str:
    year, month = data["month"].split("-")
    text = f"{MONTHS[int(month) - 1]} {year}: {clock(data['worked_h'])} h gearbeitet"
    text += _einsatz(data)
    absences = [
        f"{ABSENCE_LABELS.get(kind, kind)} {n} {'Tag' if n == 1 else 'Tage'}"
        for kind, n in data["absences"].items()
    ]
    text += f"\nAbwesenheiten: {', '.join(absences)}" if absences else ""
    if weeks := data["open_weeks"]:
        text += "\nNoch zu buchen: " + ", ".join(
            f"ab {date.fromisoformat(w['week_start']):%d.%m.} {clock(w['open_h'])} h"
            for w in weeks
        )
    for label, handed_in in (
        ("Formular noch abzugeben", False),
        ("Gutschrift offen", True),
    ):
        if calls := [
            c for c in data["open_calls"] if bool(c.get("form_handed_in")) is handed_in
        ]:
            text += f"\n{label}: " + ", ".join(map(_call, calls))
    return text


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
