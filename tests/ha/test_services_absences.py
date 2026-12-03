"""PR 4: absences through services (IMPL §7.2, PLAN §7c).

Dec 2026: Mo 7, Di 8, Mi 9, Do 10, Fr 11. Jan 2027: Mo 4 .. Fr 8, Mi 6 = holiday
(seeded into the holiday cache; fetching holidays is not part of this PR).
"""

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


async def test_range_skips_the_holiday_and_reports_it(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(HOLIDAY_CACHE)
    await setup(hass, freezer)

    result = await call(
        hass,
        "add_absence",
        start_date="2027-01-04",
        end_date="2027-01-08",
        kind="urlaub",
        note="synthetic",
    )

    assert result == {
        "created": 4,
        "skipped": ["2027-01-06"],
        "holidays": ["2027-01-06"],
    }
    assert sorted(a["date"] for a in absences(hass_storage)) == [
        "2027-01-04",
        "2027-01-05",
        "2027-01-07",
        "2027-01-08",
    ]
    assert {a["kind"] for a in absences(hass_storage)} == {"urlaub"}
    assert {a["source"] for a in absences(hass_storage)} == {"manual"}


async def test_weekend_inside_a_range_is_skipped(hass, hass_storage, freezer):
    await setup(hass, freezer)

    # Fri 11 Dec - Mon 14 Dec 2026
    result = await call(
        hass,
        "add_absence",
        start_date="2026-12-11",
        end_date="2026-12-14",
        kind="krank",
    )

    assert result == {
        "created": 2,
        "skipped": ["2026-12-12", "2026-12-13"],
        "holidays": [],
    }


async def test_range_without_a_bookable_day_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_absence",
            start_date="2026-12-12",
            end_date="2026-12-13",
            kind="urlaub",
        )

    assert err.value.translation_key == "no_days_to_book"
    nothing_stored(hass_storage)


async def test_range_end_before_start_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_absence",
            start_date="2026-12-09",
            end_date="2026-12-08",
            kind="urlaub",
        )

    assert err.value.translation_key == "range_end_before_start"
    nothing_stored(hass_storage)


async def test_vacation_today_sets_the_target_to_zero(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)

    await call(
        hass,
        "add_absence",
        start_date="2026-12-07",
        end_date="2026-12-07",
        kind="urlaub",
    )

    assert hours(hass, entry, "target_today") == pytest.approx(0.0)


async def test_flex_day_keeps_the_target(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    await call(
        hass,
        "add_absence",
        start_date="2026-12-07",
        end_date="2026-12-07",
        kind="gleittag",
    )

    assert hours(hass, entry, "target_today") == pytest.approx(7.0)
    # S-L6: nothing worked on a Gleittag, so today's delta is -7:00
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(-7.0)


async def test_absence_over_a_day_with_a_session_needs_force(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_absence",
            start_date="2026-12-07",
            end_date="2026-12-07",
            kind="urlaub",
        )
    assert err.value.translation_key == "absence_session_conflict"
    assert absences(hass_storage) == []

    await call(
        hass,
        "add_absence",
        start_date="2026-12-07",
        end_date="2026-12-07",
        kind="urlaub",
        force=True,
    )
    assert len(absences(hass_storage)) == 1
    assert hours(hass, entry, "target_today") == pytest.approx(0.0)


async def test_office_day_over_a_session_needs_no_force_and_is_left_out(
    hass, hass_storage, freezer
):
    # S-L5: a Bürotag with 2:00 of home work changes neither week nor balance
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="10:00:00",
        kind="work",
    )

    await call(
        hass,
        "add_absence",
        start_date="2026-12-07",
        end_date="2026-12-07",
        kind="buerotag",
    )

    assert hours(hass, entry, "week") == pytest.approx(0.0)
    assert hours(hass, entry, "month") == pytest.approx(0.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(0.0)


async def test_second_absence_on_the_same_day_needs_force_and_replaces(
    hass, hass_storage, freezer
):
    await setup(hass, freezer)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="urlaub",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_absence",
            start_date="2026-12-09",
            end_date="2026-12-09",
            kind="krank",
        )
    assert err.value.translation_key == "absence_exists"
    assert [a["kind"] for a in absences(hass_storage)] == ["urlaub"]

    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="krank",
        force=True,
    )
    assert [(a["date"], a["kind"]) for a in absences(hass_storage)] == [
        ("2026-12-09", "krank")
    ]


async def test_delete_absence_restores_the_target(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-07",
        end_date="2026-12-07",
        kind="krank",
    )
    assert hours(hass, entry, "target_today") == pytest.approx(0.0)

    await call(hass, "delete_absence", date="2026-12-07")

    assert hours(hass, entry, "target_today") == pytest.approx(7.0)
    assert absences(hass_storage) == []


async def test_delete_unknown_absence_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_absence", date="2026-12-07")

    assert err.value.translation_key == "absence_not_found"
