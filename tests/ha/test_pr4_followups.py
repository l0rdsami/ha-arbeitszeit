from __future__ import annotations

from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from ._helpers import call, hours, setup, state
from ._store_data import KEY, file_of


def stored(hass_storage: dict, name: str) -> list[dict]:
    return hass_storage[KEY]["data"][name]


@pytest.mark.parametrize(
    ("before", "base"),
    [
        (None, {"start_date": "2026-12-09", "start_minutes": 0}),
        (
            {"start_date": "2026-11-01", "start_minutes": 150},
            {"start_date": "2026-11-01", "start_minutes": 150},
        ),
    ],
)
async def test_setup_stores_the_creation_day_as_balance_start_unless_one_exists(
    hass, hass_storage, freezer, before, base
):
    if before:
        hass_storage[KEY] = file_of({"balance_base": before})
    await setup(hass, freezer, "2026-12-09 10:00")

    assert stored(hass_storage, "balance_base") == base


@pytest.mark.parametrize(
    ("end", "refused"),
    [("2026-12-07T12:01:00", True), ("2026-12-07T12:00:00", False)],
)
async def test_a_stop_after_now_is_refused_and_the_session_keeps_running(
    hass, hass_storage, freezer, end, refused
):
    entry = await setup(hass, freezer, "2026-12-07 12:00")
    await call(hass, "start", start_time="2026-12-07T08:00:00")

    if refused:
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "stop", end_time=end)
        assert err.value.translation_key == "in_future"
        assert state(hass, entry, "status").state == "arbeitet"
        assert stored(hass_storage, "sessions")[0]["end"] is None
        with pytest.raises(ServiceValidationError) as err:
            await call(
                hass, "add_session", date="2026-12-08", start="08:00:00", end="09:00:00"
            )
        assert err.value.translation_key == "in_future"
    else:
        await call(hass, "stop", end_time=end)
        assert hours(hass, entry, "today") == pytest.approx(4.0)


async def test_a_failed_save_rolls_back_an_add_and_a_delete(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:30")
    session = {"date": "2026-12-07", "start": "08:00:00", "end": "15:00:00"}
    disk_full = patch.object(Store, "async_save", side_effect=OSError("disk full"))

    with disk_full, pytest.raises(HomeAssistantError) as err:
        await call(hass, "add_session", **session)
    assert err.value.translation_key == "save_failed"
    assert hours(hass, entry, "today") == pytest.approx(0.0)
    assert stored(hass_storage, "sessions") == []
    created = await call(hass, "add_session", **session)
    assert hours(hass, entry, "today") == pytest.approx(7.0)

    with disk_full, pytest.raises(HomeAssistantError):
        await call(hass, "delete_session", session_id=created["session_id"])
    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert len(stored(hass_storage, "sessions")) == 1


@pytest.mark.parametrize(
    ("end", "key"),
    [
        ("2026-12-08T01:00:00", None),
        ("2026-12-09T01:00:00", "credit_day_too_long"),
        ("2026-12-07T21:00:00", "credit_day_not_applicable"),
    ],
)
async def test_a_credit_day_needs_a_call_over_one_or_two_calendar_days(
    hass, hass_storage, freezer, end, key
):
    await setup(hass, freezer, "2026-12-09 10:00")
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="19:00:00",
        kind="einsatz",
    )
    sid = created["session_id"]
    await call(
        hass, "edit_session", session_id=sid, start="2026-12-07T20:00:00", end=end
    )
    before = stored(hass_storage, "sessions")

    if key is None:
        await call(hass, "edit_einsatz", session_id=sid, credit_next_day=True)
        assert stored(hass_storage, "sessions")[0]["credit_next_day"] is True
    else:
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "edit_einsatz", session_id=sid, credit_next_day=True)
        assert err.value.translation_key == key
        assert stored(hass_storage, "sessions") == before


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
    hass_storage[KEY] = file_of(
        {
            "holidays": {
                "2027": {"Heilige Drei Könige": {"datum": "2027-01-06", "hinweis": ""}}
            }
        }
    )
    await setup(hass, freezer, "2026-12-14 10:00")

    result = await call(
        hass, "add_absence", start_date=first, end_date=last, kind="buerotag"
    )

    assert result == {"created": len(dates), "skipped": [], "holidays": []}
    assert [a["date"] for a in stored(hass_storage, "absences")] == dates


async def _call_with_credit(hass, freezer) -> tuple[object, str]:
    entry = await setup(hass, freezer, "2026-12-07 21:00")
    await call(hass, "add_session", date="2026-12-07", start="08:00:00", end="14:30:00")
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="20:00:00",
        kind="einsatz",
    )
    session_id = created["session_id"]
    await call(
        hass, "edit_einsatz", session_id=session_id, employer_credit_hours="1:00"
    )
    return entry, session_id


async def test_clear_employer_credit_restores_the_rule(hass, hass_storage, freezer):
    entry, session_id = await _call_with_credit(hass, freezer)
    assert hours(hass, entry, "today") == pytest.approx(7.5)

    await call(hass, "edit_einsatz", session_id=session_id, clear_employer_credit=True)

    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert stored(hass_storage, "sessions")[1]["employer_credit_minutes"] is None


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        (
            {"clear_employer_credit": True, "employer_credit_hours": "0:30"},
            "employer_credit_conflict",
        ),
        ({"clear_employer_credit": False}, "nothing_to_change"),
    ],
)
async def test_a_contradicting_or_empty_credit_edit_is_refused(
    hass, hass_storage, freezer, extra, key
):
    entry, session_id = await _call_with_credit(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=session_id, **extra)

    assert err.value.translation_key == key
    assert hours(hass, entry, "today") == pytest.approx(7.5)
