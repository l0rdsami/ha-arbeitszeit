"""PR 4: sensors after a scripted week, hand-calculated (IMPL §4, §7.1).

Week Mo 30 Nov - So 6 Dec 2026, "now" = Fr 4 Dec 12:00; the integration is set up on
Mo 30 Nov, which is the balance start. Standard schedule Mo-Fr 7 h, no holidays.

| Day      | Entries                                    | credited | delta |
| Mo 30.11 | work 8-15 (7:00); booked 7:15              | 7:00     |  0:00 |
| Di  1.12 | work 8-14:30 (6:30) + Einsatz 19-21 (2:00) | 7:00     |  0:00 |
|          | credit = min(2:00, 7:00 - 6:30) = 0:30; booked 7:00           |
| Mi  2.12 | work 8-16 (8:00) + Einsatz 18-19 (1:00)    | 8:00     | +1:00 |
| Do  3.12 | vacation, target 0                         | 0:00     |  0:00 |
| Fr  4.12 | session open since 10:00, now 12:00        | 2:00     | -5:00 |
"""

from __future__ import annotations

import pytest

from ._helpers import call, hours, move_to, setup, state


async def _scripted_week(hass, freezer):
    entry = await setup(hass, freezer, "2026-11-30 08:00")
    for day, kind, start, end in (
        ("2026-11-30", "work", "08:00:00", "15:00:00"),
        ("2026-12-01", "work", "08:00:00", "14:30:00"),
        ("2026-12-01", "einsatz", "19:00:00", "21:00:00"),
        ("2026-12-02", "work", "08:00:00", "16:00:00"),
        ("2026-12-02", "einsatz", "18:00:00", "19:00:00"),
    ):
        # entries can only end in the past: the clock follows the script
        await move_to(hass, freezer, f"{day} {end[:5]}")
        await call(hass, "add_session", date=day, start=start, end=end, kind=kind)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-03",
        end_date="2026-12-03",
        kind="urlaub",
    )
    await call(hass, "set_booking", date="2026-11-30", hours="7:15")
    await call(hass, "set_booking", date="2026-12-01", hours="7,0")
    await move_to(hass, freezer, "2026-12-04 10:00")
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": state(hass, entry, "tracking", "switch").entity_id},
        blocking=True,
    )
    await move_to(hass, freezer, "2026-12-04 12:00")
    return entry


async def test_sensor_values_after_a_scripted_week(hass, hass_storage, freezer):
    entry = await _scripted_week(hass, freezer)

    assert hours(hass, entry, "today") == pytest.approx(2.0)
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)
    assert hours(hass, entry, "einsatz_today") == pytest.approx(0.0)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    assert hours(hass, entry, "week") == pytest.approx(24.0)
    assert hours(hass, entry, "month") == pytest.approx(17.0)
    assert hours(hass, entry, "balance") == pytest.approx(1.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(-4.0)
    assert hours(hass, entry, "booked_diff_week") == pytest.approx(0.25)
    assert hours(hass, entry, "booked_diff_total") == pytest.approx(0.25)


async def test_period_sensors_expose_their_parts(hass, hass_storage, freezer):
    entry = await _scripted_week(hass, freezer)

    week = state(hass, entry, "week").attributes
    assert week["worked"] == pytest.approx(23.5)
    assert week["credit"] == pytest.approx(0.5)
    assert week["target"] == pytest.approx(28.0)
    assert week["delta"] == pytest.approx(-4.0)

    month = state(hass, entry, "month").attributes
    assert month["worked"] == pytest.approx(16.5)
    assert month["credit"] == pytest.approx(0.5)
    assert month["target"] == pytest.approx(154.0)  # 23 weekdays - 1 vacation day
    assert month["delta"] == pytest.approx(-137.0)

    today = state(hass, entry, "today").attributes
    assert today["worked"] == pytest.approx(2.0)
    assert today["credit"] == pytest.approx(0.0)
    assert today["target"] == pytest.approx(7.0)
    assert today["delta"] == pytest.approx(-5.0)


async def test_week_overview_lists_the_seven_days(hass, hass_storage, freezer):
    entry = await _scripted_week(hass, freezer)

    overview = state(hass, entry, "week_overview")
    assert float(overview.state) == pytest.approx(24.0)
    days = overview.attributes["tage"]
    assert [d["datum"] for d in days] == [
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
        "2026-12-05",
        "2026-12-06",
    ]
    assert days[0] == {
        "datum": "2026-11-30",
        "gearbeitet_h": 7.0,
        "einsatz_angerechnet_h": 0.0,
        "soll_h": 7.0,
        "gebucht_h": 7.25,
        "abweichung_h": 0.25,
    }
    assert days[1] == {
        "datum": "2026-12-01",
        "gearbeitet_h": 6.5,
        "einsatz_angerechnet_h": 0.5,
        "soll_h": 7.0,
        "gebucht_h": 7.0,
        "abweichung_h": 0.0,
    }
    assert days[2] == {
        "datum": "2026-12-02",
        "gearbeitet_h": 8.0,
        "einsatz_angerechnet_h": 0.0,
        "soll_h": 7.0,
        "gebucht_h": None,
        "abweichung_h": None,
    }
    assert days[3]["soll_h"] == 0.0
    assert days[4]["gearbeitet_h"] == pytest.approx(2.0)
    assert days[5]["soll_h"] == 0.0


async def test_days_without_a_booking_are_counted(hass, hass_storage, freezer):
    entry = await _scripted_week(hass, freezer)

    # Wed (worked, not booked) and Fri (today); the vacation day does not count
    assert state(hass, entry, "booked_diff_week").attributes["tage_ohne_buchung"] == 2


async def test_status_and_its_attributes(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:12")
    status = state(hass, entry, "status")
    assert status.state == "inaktiv"
    assert status.attributes["options"] == [
        "inaktiv",
        "arbeitet",
        "weg",
        "nachfrage",
        "einsatz",
    ]

    await call(hass, "start")

    status = state(hass, entry, "status")
    assert status.state == "arbeitet"
    assert status.attributes["sitzung_beginn"] == "2026-12-07T07:12:00+00:00"


async def test_target_today_is_zero_on_a_weekend(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-12 10:00")  # Saturday

    assert hours(hass, entry, "target_today") == pytest.approx(0.0)


async def test_today_rolls_over_at_midnight_without_any_service_call(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 12:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )
    assert hours(hass, entry, "today") == pytest.approx(4.0)

    await move_to(hass, freezer, "2026-12-08 00:01")

    assert hours(hass, entry, "today") == pytest.approx(0.0)
    assert hours(hass, entry, "week") == pytest.approx(4.0)


async def test_entity_names_are_german(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, language="de")

    expected = {
        ("sensor", "today"): "Arbeitszeit Heute",
        ("sensor", "target_today"): "Arbeitszeit Soll heute",
        ("sensor", "einsatz_credited_today"): "Arbeitszeit Einsatz angerechnet heute",
        ("sensor", "balance_incl_today"): "Arbeitszeit Saldo inkl. heute",
        ("sensor", "week_overview"): "Arbeitszeit Wochenübersicht",
        ("sensor", "booked_diff_week"): "Arbeitszeit Abweichung Woche",
        ("sensor", "booked_diff_total"): "Arbeitszeit Abweichung gesamt",
        ("switch", "tracking"): "Arbeitszeit Tracking",
        ("button", "stop_now"): "Arbeitszeit Jetzt stoppen",
    }
    for (platform, key), name in expected.items():
        found = state(hass, entry, key, platform)
        assert found.attributes["friendly_name"] == name
