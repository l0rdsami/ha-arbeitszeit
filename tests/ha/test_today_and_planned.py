import pytest

from ._helpers import call, setup
from .test_panel import admin_client, ok_week

WED = "2026-12-09"
NOW = f"{WED} 16:00"


async def absence(hass, first: str, last: str, kind: str, **more) -> None:
    await call(hass, "add_absence", start_date=first, end_date=last, kind=kind, **more)


async def summary(client) -> dict:
    await client.send_json_auto_id({"type": "arbeitszeit/summary"})
    return (await client.receive_json())["result"]


async def test_the_figures_of_today_stay_with_today_on_every_week(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await call(hass, "add_session", date=WED, start="08:00", end="09:00")
    client = await admin_client(hass, hass_ws_client)
    expected = {"counted_h": 1.0, "target_h": 7.0, "counting": True}

    other = await ok_week(client, week_offset=-3)

    assert other["today_figures"] == pytest.approx(expected, abs=0.01)
    assert (await summary(client))["today_figures"] == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("kind", ["buerotag", "gleittag"])
async def test_a_day_that_does_not_count_says_so(hass, hass_ws_client, freezer, kind):
    await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, kind)
    client = await admin_client(hass, hass_ws_client)

    assert (await ok_week(client))["today_figures"]["counting"] is False


async def planned(client, **extra) -> list[tuple]:
    return [
        (p["kind"], p["first"], p["last"], p["days"])
        for p in (await ok_week(client, **extra))["planned"]
    ]


async def test_upcoming_absences_are_listed_by_range_and_date(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await absence(hass, "2027-01-04", "2027-01-05", "krank")
    await absence(hass, "2026-12-17", "2026-12-22", "urlaub")
    await absence(hass, "2026-12-01", "2026-12-02", "urlaub")
    client = await admin_client(hass, hass_ws_client)

    assert await planned(client) == [
        ("urlaub", "2026-12-17", "2026-12-22", 4),
        ("krank", "2027-01-04", "2027-01-05", 2),
    ]


async def test_a_begun_range_stays_while_days_after_today_are_left(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await absence(hass, "2026-12-08", "2026-12-10", "urlaub")
    client = await admin_client(hass, hass_ws_client)

    assert await planned(client) == [("urlaub", "2026-12-08", "2026-12-10", 3)]


@pytest.mark.parametrize("first", ["2026-12-08", WED])
async def test_a_range_ending_today_is_not_listed(hass, hass_ws_client, freezer, first):
    await setup(hass, freezer, NOW)
    await absence(hass, first, WED, "urlaub")
    client = await admin_client(hass, hass_ws_client)

    assert await planned(client) == []
