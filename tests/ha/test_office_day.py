from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from ._helpers import call, hours, setup
from ._store_data import stored
from .test_panel import admin_client, ok_week

WED = "2026-12-09"
NOW = f"{WED} 16:00"


def absences(hass_storage) -> list[tuple]:
    return [
        (a["date"], a["kind"], a["office_minutes"])
        for a in stored(hass_storage, "absences")
    ]


async def absence(hass, first: str, last: str, kind: str, **more) -> None:
    await call(hass, "add_absence", start_date=first, end_date=last, kind=kind, **more)


async def test_hours_on_a_plain_day_make_it_a_buerotag(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)

    await call(hass, "set_office_hours", date=WED, hours="6:00")

    assert absences(hass_storage) == [(WED, "buerotag", 360)]
    assert stored(hass_storage, "absences")[0]["source"] == "manual"
    assert hours(hass, entry, "today") == pytest.approx(6.0)
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)


@pytest.mark.parametrize("day", ["2026-12-05", "2026-12-08"])
async def test_it_works_on_past_days_and_weekends(hass, hass_storage, freezer, day):
    await setup(hass, freezer, NOW)

    await call(hass, "set_office_hours", date=day, hours="2:00")

    assert absences(hass_storage) == [(day, "buerotag", 120)]


async def test_on_a_weekend_the_hours_count_with_a_target_of_zero(hass, freezer):
    freezer_day = "2026-12-12 16:00"
    entry = await setup(hass, freezer, freezer_day)

    await call(hass, "set_office_hours", date="2026-12-12", hours="2:00")

    assert hours(hass, entry, "today") == pytest.approx(2.0)
    assert hours(hass, entry, "target_today") == pytest.approx(0.0)


async def test_on_a_holiday_the_hours_count_with_a_target_of_zero(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-25 16:00")
    entry.runtime_data.data.holidays = {
        2026: {"1. Weihnachtstag": {"datum": "2026-12-25", "hinweis": ""}}
    }

    await call(hass, "set_office_hours", date="2026-12-25", hours="3:00")

    figures = entry.runtime_data.summarise().today
    assert figures.target.total_seconds() == 0
    assert figures.worked.total_seconds() == 3 * 3600


@pytest.mark.parametrize("kind", ["urlaub", "krank", "gleittag", "sonstiges"])
async def test_another_absence_is_not_replaced_unasked(
    hass, hass_storage, freezer, kind
):
    await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, kind)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_office_hours", date=WED, hours="6:00")

    assert err.value.translation_key == "absence_exists"
    assert absences(hass_storage) == [(WED, kind, None)]


async def test_told_to_it_replaces_only_that_day_of_a_range(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await absence(hass, "2026-12-07", "2026-12-09", "urlaub")

    await call(hass, "set_office_hours", date="2026-12-08", hours="6:00", force=True)

    assert absences(hass_storage) == [
        ("2026-12-07", "urlaub", None),
        ("2026-12-08", "buerotag", 360),
        (WED, "urlaub", None),
    ]


async def test_a_buerotag_keeps_its_note_when_the_hours_change(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, "buerotag", note="Audit")

    await call(hass, "set_office_hours", date=WED, hours="5:00")

    (found,) = stored(hass_storage, "absences")
    assert (found["note"], found["office_minutes"]) == ("Audit", 300)


async def test_a_future_day_does_not_become_a_buerotag(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_office_hours", date="2026-12-10", hours="6:00")

    assert err.value.translation_key == "office_in_future"
    assert absences(hass_storage) == []


async def test_a_future_buerotag_still_takes_hours(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await absence(hass, "2026-12-10", "2026-12-10", "buerotag")

    await call(hass, "set_office_hours", date="2026-12-10", hours="6:00")

    assert absences(hass_storage) == [("2026-12-10", "buerotag", 360)]


async def test_bad_hours_replace_nothing(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, "urlaub")

    with pytest.raises(ServiceValidationError):
        await call(hass, "set_office_hours", date=WED, hours="viel", force=True)

    assert absences(hass_storage) == [(WED, "urlaub", None)]


async def test_a_failed_save_leaves_the_other_absence(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, "urlaub")
    disk_full = patch.object(Store, "async_save", side_effect=OSError("disk full"))

    with disk_full, pytest.raises(HomeAssistantError):
        await call(hass, "set_office_hours", date=WED, hours="6:00", force=True)

    assert [a.kind.value for a in entry.runtime_data.data.absences] == ["urlaub"]
    assert absences(hass_storage) == [(WED, "urlaub", None)]


async def summary(client) -> dict:
    await client.send_json_auto_id({"type": "arbeitszeit/summary"})
    return (await client.receive_json())["result"]


async def test_the_figures_of_today_stay_with_today_on_every_week(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await call(hass, "add_session", date=WED, start="08:00", end="09:00")
    await call(hass, "set_office_hours", date=WED, hours="4:20")
    client = await admin_client(hass, hass_ws_client)
    expected = {"counted_h": 5.3333, "target_h": 7.0, "counting": True}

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


async def test_replacing_a_named_absence_replaces_just_that_kind(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, "urlaub")

    await call(hass, "set_office_hours", date=WED, hours="6:00", replaces="urlaub")

    assert absences(hass_storage) == [(WED, "buerotag", 360)]


@pytest.mark.parametrize("stored_now", ["krank", "buerotag"])
async def test_an_absence_that_changed_is_not_replaced(
    hass, hass_storage, freezer, stored_now
):
    await setup(hass, freezer, NOW)
    await absence(hass, WED, WED, stored_now)
    if stored_now == "buerotag":
        await call(hass, "set_office_hours", date=WED, hours="7:00")
    before = absences(hass_storage)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_office_hours", date=WED, hours="6:00", replaces="urlaub")

    assert err.value.translation_key == "absence_exists"
    assert absences(hass_storage) == before


async def test_replacing_an_absence_that_is_gone_just_enters_the_hours(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)

    await call(hass, "set_office_hours", date=WED, hours="6:00", replaces="urlaub")

    assert absences(hass_storage) == [(WED, "buerotag", 360)]
