import pytest
from homeassistant.exceptions import ServiceValidationError

from ._export import absence
from ._helpers import call, setup
from ._store_data import KEY, file_of, stored
from .test_panel import NOW, non_admin_client, ok_week

WEEK = "2026-12-07"
BASE = {"balance_base": {"start_date": "2026-11-01", "start_minutes": 0}}
HOLIDAYS = {
    "holidays": {
        "2026": {
            "Testtag": {"datum": "2026-12-09", "hinweis": ""},
            "Augsburger Friedensfest": {"datum": "2026-12-10", "hinweis": ""},
        }
    },
    "holidays_fetched_at": "2026-12-10T03:00:00+00:00",
}


def trip(day, kind="urlaub", note="Skifahren") -> dict:
    return {**absence(day, kind), "note": note}


async def ranges(hass, hass_ws_client, week=WEEK) -> list:
    client = await non_admin_client(hass, hass_ws_client)
    return [
        d["absence_range"] for d in (await ok_week(client, week_start=week))["days"]
    ]


async def test_a_holiday_shows_its_name_and_an_unswitched_one_does_not(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, **HOLIDAYS})
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    days = (await ok_week(client, week_start=WEEK))["days"]

    assert [d["holiday"] for d in days] == [
        None,
        None,
        "Testtag",
        None,
        None,
        None,
        None,
    ]


async def test_a_run_of_the_same_kind_and_note_joins_over_a_weekend(
    hass, hass_ws_client, hass_storage, freezer
):
    days = ["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"]
    hass_storage[KEY] = file_of({**BASE, "absences": [trip(d) for d in days]})
    await setup(hass, freezer, NOW)

    shown = await ranges(hass, hass_ws_client)

    full = {"first": "2026-12-03", "last": "2026-12-08", "days": 4}
    assert shown == [full, full, None, None, None, None, None]


async def test_a_run_joins_over_a_holiday_but_not_over_a_working_day(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {
            **BASE,
            **HOLIDAYS,
            "absences": [trip("2026-12-07"), trip("2026-12-08"), trip("2026-12-11")],
        }
    )
    await setup(hass, freezer, NOW)

    shown = await ranges(hass, hass_ws_client)

    assert (
        shown[0] == shown[1] == {"first": "2026-12-07", "last": "2026-12-08", "days": 2}
    )
    assert shown[4] is None


async def test_a_run_stops_at_another_kind_or_another_note(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {
            **BASE,
            "absences": [
                trip("2026-12-07"),
                trip("2026-12-08", note="Anderes"),
                trip("2026-12-09", kind="krank", note="Skifahren"),
                trip("2026-12-10"),
            ],
        }
    )
    await setup(hass, freezer, NOW)

    assert await ranges(hass, hass_ws_client) == [None] * 7


async def test_removing_the_whole_range_removes_every_day_of_the_run_only(
    hass, hass_storage, freezer
):
    days = ["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"]
    other = trip("2026-12-10", kind="krank", note="x")
    hass_storage[KEY] = file_of({**BASE, "absences": [*[trip(d) for d in days], other]})
    await setup(hass, freezer, NOW)

    await call(hass, "delete_absence", date="2026-12-07", whole_range=True)

    assert [a["date"] for a in stored(hass_storage, "absences")] == ["2026-12-10"]


async def test_removing_a_single_day_still_removes_only_that_day(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {**BASE, "absences": [trip("2026-12-07"), trip("2026-12-08")]}
    )
    await setup(hass, freezer, NOW)

    await call(hass, "delete_absence", date="2026-12-07")

    assert [a["date"] for a in stored(hass_storage, "absences")] == ["2026-12-08"]


async def test_removing_a_range_from_an_empty_day_is_refused(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "absences": [trip("2026-12-07")]})
    await setup(hass, freezer, NOW)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_absence", date="2026-12-08", whole_range=True)

    assert err.value.translation_key == "absence_not_found"
