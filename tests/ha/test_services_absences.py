from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from ._helpers import call, hours, nothing_stored, setup
from ._store_data import KEY, file_of

HOLIDAY_CACHE = {
    "holidays": {
        "2027": {"Heilige Drei Könige": {"datum": "2027-01-06", "hinweis": ""}}
    }
}


def absences(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["absences"]


async def absent(hass, day: str, kind: str = "urlaub", **extra):
    return await call(
        hass, "add_absence", start_date=day, end_date=day, kind=kind, **extra
    )


@pytest.mark.parametrize(
    ("first", "last", "kind", "result", "booked"),
    [
        (
            "2027-01-04",
            "2027-01-08",
            "urlaub",
            {"created": 4, "skipped": ["2027-01-06"], "holidays": ["2027-01-06"]},
            ["2027-01-04", "2027-01-05", "2027-01-07", "2027-01-08"],
        ),
        (
            "2026-12-11",
            "2026-12-14",
            "krank",
            {"created": 2, "skipped": ["2026-12-12", "2026-12-13"], "holidays": []},
            ["2026-12-11", "2026-12-14"],
        ),
    ],
)
async def test_a_range_skips_holidays_and_weekends_and_reports_them(
    hass, hass_storage, freezer, first, last, kind, result, booked
):
    hass_storage[KEY] = file_of(HOLIDAY_CACHE)
    await setup(hass, freezer)

    got = await call(
        hass, "add_absence", start_date=first, end_date=last, kind=kind, note="x"
    )

    assert got == result
    assert sorted(a["date"] for a in absences(hass_storage)) == booked
    assert {(a["kind"], a["source"]) for a in absences(hass_storage)} == {
        (kind, "manual")
    }


@pytest.mark.parametrize(
    ("start", "end", "key"),
    [
        ("2026-12-12", "2026-12-13", "no_days_to_book"),
        ("2026-12-09", "2026-12-08", "range_end_before_start"),
    ],
)
async def test_an_unbookable_range_is_refused(
    hass, hass_storage, freezer, start, end, key
):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "add_absence", start_date=start, end_date=end, kind="urlaub")

    assert err.value.translation_key == key
    nothing_stored(hass_storage)


@pytest.mark.parametrize(
    ("kind", "target", "balance"),
    [("urlaub", 0.0, 0.0), ("krank", 0.0, 0.0), ("gleittag", 7.0, -7.0)],
)
async def test_an_absence_today_sets_the_target_and_deleting_it_restores_it(
    hass, hass_storage, freezer, kind, target, balance
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    await absent(hass, "2026-12-07", kind)

    assert hours(hass, entry, "target_today") == pytest.approx(target)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(balance)
    await call(hass, "delete_absence", date="2026-12-07")
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)
    assert absences(hass_storage) == []
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_absence", date="2026-12-07")
    assert err.value.translation_key == "absence_not_found"


async def a_session(hass):
    await call(hass, "add_session", date="2026-12-07", start="08:00:00", end="12:00:00")


async def a_vacation(hass):
    await absent(hass, "2026-12-07")


@pytest.mark.parametrize(
    ("before", "key"),
    [(a_session, "absence_session_conflict"), (a_vacation, "absence_exists")],
)
async def test_an_absence_over_a_taken_day_needs_force_and_replaces(
    hass, hass_storage, freezer, before, key
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await before(hass)
    kinds = [a["kind"] for a in absences(hass_storage)]

    with pytest.raises(ServiceValidationError) as err:
        await absent(hass, "2026-12-07", "krank")
    assert err.value.translation_key == key
    assert [a["kind"] for a in absences(hass_storage)] == kinds

    await absent(hass, "2026-12-07", "krank", force=True)
    assert [(a["date"], a["kind"]) for a in absences(hass_storage)] == [
        ("2026-12-07", "krank")
    ]
    assert hours(hass, entry, "target_today") == pytest.approx(0.0)


async def test_office_day_over_a_session_needs_no_force_and_is_left_out(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await a_session(hass)

    await absent(hass, "2026-12-07", "buerotag")

    assert hours(hass, entry, "week") == pytest.approx(0.0)
    assert hours(hass, entry, "month") == pytest.approx(0.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("first", "last", "dates"),
    [
        (
            "2026-12-11",
            "2026-12-14",
            ["2026-12-11", "2026-12-12", "2026-12-13", "2026-12-14"],
        ),
        ("2027-01-06", "2027-01-06", ["2027-01-06"]),
    ],
)
async def test_a_buerotag_is_booked_on_weekends_and_holidays(
    hass, hass_storage, freezer, first, last, dates
):
    hass_storage[KEY] = file_of(HOLIDAY_CACHE)
    await setup(hass, freezer, "2026-12-14 10:00")

    result = await call(
        hass, "add_absence", start_date=first, end_date=last, kind="buerotag"
    )

    assert result == {"created": len(dates), "skipped": [], "holidays": []}
    assert [a["date"] for a in absences(hass_storage)] == dates
