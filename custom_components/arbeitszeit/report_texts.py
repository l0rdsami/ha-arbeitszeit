from datetime import date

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


def daily(data: dict, today: date) -> str:
    day = date.fromisoformat(data["date"])
    label = "Heute" if day == today else day_label(day)
    return (
        f"{label} {clock(data['tracked_h'])} h \N{MIDDLE DOT} Woche"
        f" {clock(data['week_h'])} von {clock(data['week_target_h'])} h"
    )


def monthly(data: dict) -> str:
    year, month = data["month"].split("-")
    text = f"{MONTHS[int(month) - 1]} {year}: {clock(data['tracked_h'])} h erfasst"
    absences = [
        f"{ABSENCE_LABELS.get(kind, kind)} {n} {'Tag' if n == 1 else 'Tage'}"
        for kind, n in data["absences"].items()
    ]
    text += f"\nAbwesenheiten: {', '.join(absences)}" if absences else ""
    if weeks := data["open_weeks"]:
        text += "\nNoch einzutragen: " + ", ".join(
            f"ab {date.fromisoformat(w['week_start']):%d.%m.} {clock(w['open_h'])} h"
            for w in weeks
        )
    if n := data.get("calls_without_credit_day"):
        text += f"\n{n} {'Einsatz' if n == 1 else 'Einsätze'} ohne Anrechnungstag"
    return text


def _day(entry: dict) -> str:
    name = WEEKDAYS[date.fromisoformat(entry["datum"]).weekday()]
    home = " (Bürotag) HO" if entry["buerotag"] else ""
    running = " (läuft)" if entry["laeuft"] else ""
    return f"{name}{home} {clock(entry['erfasst_h'])}{running}"


def reminder(data: dict) -> str:
    lines = [f"Diese Woche zu buchen: {clock(data['recorded_h'])} h"]
    if data["days"]:
        lines.append(DOT.join(_day(d) for d in data["days"]))
    if last := data["before"]:
        open_h = last["recorded_h"] - (last["booked_h"] or 0)
        lines.append(f"Vorwoche: noch {clock(open_h)} h")
    return "\n".join(lines)


def clash(found: dict) -> str:
    week = f"{date.fromisoformat(found['date']):%d.%m.}"
    if found["stored"] is None:
        return f"Die Buchung der Woche ab {week} wurde inzwischen entfernt."
    stored = clock(found["stored"] / 60)
    return f"Für die Woche ab {week} sind inzwischen {stored} h gebucht."
