from custom_components.arbeitszeit.report_texts import reminder


def data(**more):
    return {
        "week_start": "2026-12-07",
        "recorded_h": 28.25,
        "booked_h": None,
        "before": None,
        "balance_h": -1.5,
        "days": [],
        **more,
    }


def day(datum, hours, **more):
    return {
        "datum": datum,
        "erfasst_h": hours,
        "buerotag": False,
        "laeuft": False,
        **more,
    }


def test_a_week_without_days_is_the_total_and_the_balance():
    assert reminder(data()) == ("Diese Woche zu buchen: 28:15 h\nSaldo \u22121:30 h")


def test_the_days_are_a_guide_below_the_total():
    text = reminder(
        data(
            days=[
                day("2026-12-07", 7.0),
                day("2026-12-08", 2.0, buerotag=True),
                day("2026-12-09", 0.5, laeuft=True),
            ]
        )
    )

    assert text.splitlines()[1] == (
        "Mo 7:00 \u00b7 Di (Bürotag) HO 2:00 \u00b7 Mi 0:30 (läuft)"
    )


def test_last_week_is_named_with_the_hours_still_open():
    before = {"week_start": "2026-11-30", "recorded_h": 31.0, "booked_h": None}

    assert "Vorwoche: noch 31:00 h" in reminder(data(before=before))
