from datetime import date

from .texts import ABSENCE_LABELS, WEEKDAYS

MINUS = "\N{MINUS SIGN}"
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


def signed(value: float) -> str:
    sign = MINUS if round(value * 60) < 0 else "+"
    return f"{sign}{clock(value)}"


def day_label(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day:%d.%m.}"


def daily(data: dict, today: date) -> str:
    day = date.fromisoformat(data["date"])
    label = "Heute" if day == today else day_label(day)
    delta = "" if data["delta_h"] is None else f" ({signed(data['delta_h'])})"
    return (
        f"{label} {clock(data['tracked_h'])} h{delta},"
        f" Saldo {signed(data['balance_h'])} h"
    )


def monthly(data: dict) -> str:
    year, month = data["month"].split("-")
    text = (
        f"{MONTHS[int(month) - 1]} {year}: {clock(data['tracked_h'])} h erfasst,"
        f" Soll {clock(data['target_h'])} h ({signed(data['delta_h'])}),"
        f" Saldo {signed(data['balance_h'])} h"
    )
    absences = [
        f"{ABSENCE_LABELS.get(kind, kind)} {n} {'Tag' if n == 1 else 'Tage'}"
        for kind, n in data["absences"].items()
    ]
    text += f"\nAbwesenheiten: {', '.join(absences)}" if absences else ""
    if n := data.get("calls_without_credit_day"):
        text += f"\n{n} {'Einsatz' if n == 1 else 'Einsätze'} ohne Anrechnungstag"
    return text


def _day(entry: dict) -> str:
    day = date.fromisoformat(entry["datum"])
    name = WEEKDAYS[day.weekday()]
    ticked = " \N{CHECK MARK}" if entry["gebucht_h"] is not None else ""
    if entry["laeuft"]:
        return f"{name} läuft{ticked}"
    hours = clock(entry["erfasst_h"])
    if entry["buerotag"]:
        return f"{name} (Bürotag) HO {hours}{ticked}"
    return f"{name} {hours}{ticked}"


def reminder(data: dict) -> str:
    missing = data["days_without_booking"]
    words = "Tag" if missing == 1 else "Tage"
    days = DOT.join(_day(d) for d in data["days"])
    return (
        (f"Homeoffice-Stunden eintragen: {days}\n" if days else "")
        + f"Woche {clock(data['week_h'])} von {clock(data['week_target_h'])} h,"
        f" Saldo {signed(data['balance_h'])} h\n"
        f"Gebucht {MINUS} erfasst: {signed(data['booked_diff_h'])} h"
        f" ({missing} {words} ohne Buchung)"
    )
