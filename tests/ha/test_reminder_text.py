from custom_components.arbeitszeit.report_texts import reminder

WEEK = {
    "week_h": 7.0,
    "week_target_h": 35.0,
    "balance_h": 1.5,
    "booked_diff_h": -0.25,
    "days_without_booking": 0,
}


def test_a_week_without_home_office_days_leaves_the_list_line_out():
    assert reminder({**WEEK, "days": []}) == (
        "Woche 7:00 von 35:00 h, Saldo +1:30 h\n"
        "Gebucht \u2212 erfasst: \u22120:15 h (0 Tage ohne Buchung)"
    )


def test_a_week_with_days_names_them_in_the_first_line():
    day = {
        "datum": "2026-12-08",
        "erfasst_h": 6.5,
        "buerotag": False,
        "laeuft": False,
        "gebucht_h": None,
    }

    first = reminder({**WEEK, "days": [day], "days_without_booking": 1}).splitlines()[0]

    assert first.startswith("Homeoffice-Stunden eintragen: Di")
