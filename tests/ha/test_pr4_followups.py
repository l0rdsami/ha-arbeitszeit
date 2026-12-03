"""PR 4 review follow-ups, fixed in PR 5 (planner decisions 2026-12-02).

Dec 2026: Mo 7, Di 8, Mi 9, Sa 12, So 13. Jan 2027: Fr 8, Sa 9, So 10, Mo 11.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from ._helpers import DOMAIN, call, finish_flow, hours, move_to, setup, state
from ._store_data import KEY, file_of


def stored(hass_storage: dict, name: str) -> list[dict]:
    return hass_storage[KEY]["data"][name]


# -- 1. balance start survives a reinstall --


async def test_reinstall_with_takeover_keeps_the_balance(hass, hass_storage, freezer):
    # set up on Monday, worked 8:00 (target 7:00): Mon +1:00; by Wednesday morning
    # Tuesday has -7:00 on top, so Saldo = 1 - 7 = -6:00
    entry = await setup(hass, freezer, "2026-12-07 16:30")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="16:00:00",
        kind="work",
    )
    await move_to(hass, freezer, "2026-12-09 10:00")
    assert hours(hass, entry, "balance") == pytest.approx(-6.0)

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "keep"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    [new_entry] = hass.config_entries.async_entries(DOMAIN)
    assert hours(hass, new_entry, "balance") == pytest.approx(-6.0)
    assert stored(hass_storage, "balance_base") == {
        "start_date": "2026-12-07",
        "start_minutes": 0,
    }


async def test_first_setup_stores_the_creation_day_as_balance_start(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-09 10:00")

    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": "2026-12-09",
        "start_minutes": 0,
    }


async def test_an_existing_balance_start_is_not_overwritten_on_setup(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {"balance_base": {"start_date": "2026-11-01", "start_minutes": 150}}
    )
    await setup(hass, freezer, "2026-12-09 10:00")

    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": "2026-11-01",
        "start_minutes": 150,
    }


# -- 2. nothing in the future --


async def test_stop_after_now_is_refused_and_the_session_keeps_running(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 12:00")
    await call(hass, "start", start_time="2026-12-07T08:00:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "stop", end_time="2026-12-07T12:01:00")

    assert err.value.translation_key == "in_future"
    assert state(hass, entry, "status").state == "arbeitet"
    assert stored(hass_storage, "sessions")[0]["end"] is None


async def test_stop_exactly_now_is_allowed(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 12:00")
    await call(hass, "start", start_time="2026-12-07T08:00:00")

    await call(hass, "stop", end_time="2026-12-07T12:00:00")

    assert hours(hass, entry, "today") == pytest.approx(4.0)


async def test_add_session_ending_after_now_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 12:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_session",
            date="2026-12-07",
            start="08:00:00",
            end="12:01:00",
            kind="work",
        )

    assert err.value.translation_key == "in_future"
    assert stored(hass_storage, "sessions") == []


async def test_edit_session_end_after_now_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 12:00")
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="10:00:00",
        kind="work",
    )
    before = stored(hass_storage, "sessions")

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "edit_session",
            session_id=created["session_id"],
            end="2026-12-07T13:00:00",
        )

    assert err.value.translation_key == "in_future"
    assert stored(hass_storage, "sessions") == before


async def test_start_in_the_future_is_refused(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 12:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "start", start_time="2026-12-07T12:01:00")

    assert err.value.translation_key == "in_future"
    assert state(hass, entry, "status").state == "inaktiv"
    assert stored(hass_storage, "sessions") == []


async def test_in_future_has_a_german_text(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 12:00", language="de")
    texts = await async_get_translations(hass, "de", "exceptions", [DOMAIN])
    assert "Zukunft" in texts[f"component.{DOMAIN}.exceptions.in_future.message"]


# -- 3. a failed save leaves nothing behind --


async def test_failed_save_rolls_back_an_added_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 16:30")
    session = {
        "date": "2026-12-07",
        "start": "08:00:00",
        "end": "15:00:00",
        "kind": "work",
    }

    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError) as err,
    ):
        await call(hass, "add_session", **session)

    assert err.value.translation_key == "save_failed"
    assert hours(hass, entry, "today") == pytest.approx(0.0)
    assert stored(hass_storage, "sessions") == []
    # the same call works once saving does: no ghost session blocks it
    await call(hass, "add_session", **session)
    assert hours(hass, entry, "today") == pytest.approx(7.0)


async def test_failed_save_rolls_back_a_delete(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 16:30")
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="15:00:00",
        kind="work",
    )

    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError),
    ):
        await call(hass, "delete_session", session_id=created["session_id"])

    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert len(stored(hass_storage, "sessions")) == 1


# -- 4. credit day for calls over more than two calendar days --


async def _einsatz(hass, start: str, end: str) -> str:
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="19:00:00",
        kind="einsatz",
    )
    await call(
        hass,
        "edit_session",
        session_id=created["session_id"],
        start=start,
        end=end,
    )
    return created["session_id"]


async def test_credit_day_is_refused_for_a_call_over_three_calendar_days(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-09 10:00")
    session_id = await _einsatz(hass, "2026-12-07T20:00:00", "2026-12-09T01:00:00")
    before = stored(hass_storage, "sessions")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=True)

    assert err.value.translation_key == "credit_day_too_long"
    assert stored(hass_storage, "sessions") == before


async def test_credit_day_is_still_accepted_for_a_call_over_two_calendar_days(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-09 10:00")
    session_id = await _einsatz(hass, "2026-12-07T20:00:00", "2026-12-08T01:00:00")

    await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=True)

    assert stored(hass_storage, "sessions")[0]["credit_next_day"] is True


# -- 5. Bürotag ignores weekends and holidays --


async def test_buerotag_range_over_a_weekend_books_every_day(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-14 10:00")

    result = await call(
        hass,
        "add_absence",
        start_date="2026-12-11",
        end_date="2026-12-14",
        kind="buerotag",
    )

    assert result == {"created": 4, "skipped": [], "holidays": []}
    assert [a["date"] for a in stored(hass_storage, "absences")] == [
        "2026-12-11",
        "2026-12-12",
        "2026-12-13",
        "2026-12-14",
    ]


async def test_buerotag_on_a_holiday_is_booked(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(
        {
            "holidays": {
                "2027": {"Heilige Drei Könige": {"datum": "2027-01-06", "hinweis": ""}}
            }
        }
    )
    await setup(hass, freezer, "2026-12-14 10:00")

    result = await call(
        hass,
        "add_absence",
        start_date="2027-01-06",
        end_date="2027-01-06",
        kind="buerotag",
    )

    assert result == {"created": 1, "skipped": [], "holidays": []}


async def test_urlaub_on_a_weekend_is_still_skipped(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-14 10:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_absence",
            start_date="2026-12-12",
            end_date="2026-12-13",
            kind="urlaub",
        )

    assert err.value.translation_key == "no_days_to_book"


# -- 6. hours without a leading digit --


@pytest.mark.parametrize("text", [",5", ".5"])
async def test_booking_accepts_a_fraction_without_a_leading_digit(
    hass, hass_storage, freezer, text
):
    await setup(hass, freezer, "2026-12-07 16:30")

    await call(hass, "set_booking", date="2026-12-07", hours=text)

    assert stored(hass_storage, "bookings")[0]["minutes"] == 30


async def test_adjustment_accepts_a_negative_fraction_without_a_leading_digit(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-12 10:00")

    await call(hass, "adjust_balance", hours="-,5", reason="synthetic")

    assert hours(hass, entry, "balance") == pytest.approx(-0.5)


# -- 8. clearing the employer credit with a checkbox --


async def _call_with_credit(hass, freezer) -> tuple[object, str]:
    entry = await setup(hass, freezer, "2026-12-07 21:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="14:30:00",
        kind="work",
    )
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
    # 6:30 worked + employer credit 1:00 -> 7:30 credited (S-L14)
    assert hours(hass, entry, "today") == pytest.approx(7.5)

    await call(hass, "edit_einsatz", session_id=session_id, clear_employer_credit=True)

    # back to the cap: 6:30 + min(2:00, 7:00 - 6:30) = 7:00
    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert stored(hass_storage, "sessions")[1]["employer_credit_minutes"] is None


async def test_clear_and_set_employer_credit_together_is_refused(
    hass, hass_storage, freezer
):
    entry, session_id = await _call_with_credit(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "edit_einsatz",
            session_id=session_id,
            clear_employer_credit=True,
            employer_credit_hours="0:30",
        )

    assert err.value.translation_key == "employer_credit_conflict"
    assert hours(hass, entry, "today") == pytest.approx(7.5)


async def test_unchecked_clear_alone_changes_nothing(hass, hass_storage, freezer):
    _entry, session_id = await _call_with_credit(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass, "edit_einsatz", session_id=session_id, clear_employer_credit=False
        )

    assert err.value.translation_key == "nothing_to_change"


async def test_credit_day_too_long_text_names_both_limits(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-09 10:00", language="de")
    texts = await async_get_translations(hass, "de", "exceptions", [DOMAIN])
    message = texts[f"component.{DOMAIN}.exceptions.credit_day_too_long.message"]
    assert "zu lang, um sie einem Tag zuzuordnen" in message
    assert "mehr als zwei Kalendertage oder zweimal über 22:00" in message
