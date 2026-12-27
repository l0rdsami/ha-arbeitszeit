from datetime import date

from custom_components.arbeitszeit.core.entries import Entry
from custom_components.arbeitszeit.report_texts import entry_line, reminder


def data(**more):
    return {
        "week_start": "2026-12-07",
        "recorded_h": 28.25,
        "booked_h": None,
        "open_h": 28.25,
        "entries": [],
        "before": None,
        "forms": [],
        "credits": [],
        "stand": "10:00",
        **more,
    }


BEFORE = {"week_start": "2026-11-30", "recorded_h": 31.0, "open_h": 31.0}
FRIDAY = "Fr: Anteilige Mobilarbeit 8:35 h (Rest der Woche)"


def test_a_week_is_named_with_the_time_of_the_figure():
    assert reminder(data()) == "Diese Woche zu buchen: 28:15 h (Stand 10:00)"


def test_entries_open_calls_and_last_week_follow_in_that_order():
    text = reminder(
        data(
            entries=[FRIDAY],
            forms=["2026-12-09"],
            credits=["2026-12-04", "2026-12-08"],
            before=BEFORE,
        )
    )

    assert text.splitlines()[1:] == [
        FRIDAY,
        "1 Einsatz-Formular offen (Mi 09.12.)",
        "2 Gutschriften offen (Fr 04.12., Di 08.12.)",
        "Vorwoche: noch 31:00 h",
    ]


def test_a_booked_week_is_left_out():
    text = reminder(data(open_h=0.0, forms=["2026-12-08", "2026-12-09"]))

    assert text == "2 Einsatz-Formulare offen (Di 08.12., Mi 09.12.)"


def test_a_day_after_a_night_call_says_so():
    day = date(2026, 12, 9)

    assert entry_line(Entry(day, day, "after", 388)) == (
        "Mi: Anteilige Mobilarbeit 6:28 h (nach dem Einsatz)"
    )
