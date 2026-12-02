"""PR 4: balance adjustments, bookings and Einsatz edits through services.

Dec 2026: Mo 7, Sa 12, So 13. Balance start = the day the integration is set up.
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from ._helpers import call, hours, nothing_stored, setup, state
from ._store_data import KEY


def stored(hass_storage: dict, name: str) -> list[dict]:
    return hass_storage[KEY]["data"][name]


async def test_adjustment_dated_today_counts_in_both_balances_at_once(
    hass, hass_storage, freezer
):
    # S-L10b, on a Saturday so that today's own delta is 0
    entry = await setup(hass, freezer, "2026-12-12 10:00")

    await call(hass, "adjust_balance", hours="2:00", reason="synthetic")

    assert hours(hass, entry, "balance") == pytest.approx(2.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(2.0)
    [adjustment] = stored(hass_storage, "adjustments")
    assert (adjustment["date"], adjustment["minutes"], adjustment["reason"]) == (
        "2026-12-12",
        120,
        "synthetic",
    )


@pytest.mark.parametrize(
    ("text", "expected"), [("-0:30", -0.5), ("1,5", 1.5), ("+0.25", 0.25)]
)
async def test_adjustment_accepts_signed_hours(
    hass, hass_storage, freezer, text, expected
):
    entry = await setup(hass, freezer, "2026-12-12 10:00")

    await call(hass, "adjust_balance", hours=text, reason="synthetic")

    assert hours(hass, entry, "balance") == pytest.approx(expected)


async def test_adjustment_dated_tomorrow_does_not_count_yet(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-12 10:00")

    await call(
        hass, "adjust_balance", hours="1:00", reason="synthetic", date="2026-12-13"
    )

    assert hours(hass, entry, "balance") == pytest.approx(0.0)


async def test_unparseable_adjustment_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "adjust_balance", hours="abc", reason="synthetic")

    assert err.value.translation_key == "invalid_hours"
    nothing_stored(hass_storage)


@pytest.mark.parametrize("text", ["7:15", "7,25", "7.25"])
async def test_booking_formats_all_mean_435_minutes(hass, hass_storage, freezer, text):
    await setup(hass, freezer, "2026-12-07 16:00")

    await call(hass, "set_booking", date="2026-12-07", hours=text, note="synthetic")

    [booking] = stored(hass_storage, "bookings")
    assert (booking["date"], booking["minutes"], booking["note"]) == (
        "2026-12-07",
        435,
        "synthetic",
    )


@pytest.mark.parametrize(
    ("text", "key"), [("abc", "invalid_hours"), ("-1", "negative_hours")]
)
async def test_bad_booking_is_refused(hass, hass_storage, freezer, text, key):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_booking", date="2026-12-07", hours=text)

    assert err.value.translation_key == key
    nothing_stored(hass_storage)


async def test_booking_is_compared_but_never_changes_the_balance(
    hass, hass_storage, freezer
):
    # S-L16/S-L18: 7:00 tracked, 7:15 booked -> +0:15 difference, balance untouched
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="15:00:00",
        kind="work",
    )
    balance_before = hours(hass, entry, "balance_incl_today")

    await call(hass, "set_booking", date="2026-12-07", hours="7:15")

    assert hours(hass, entry, "booked_diff_week") == pytest.approx(0.25)
    assert hours(hass, entry, "booked_diff_total") == pytest.approx(0.25)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(balance_before)
    assert balance_before == pytest.approx(0.0)


async def test_booking_for_a_date_is_replaced_and_can_be_deleted(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="15:00:00",
        kind="work",
    )
    await call(hass, "set_booking", date="2026-12-07", hours="7:15")

    await call(hass, "set_booking", date="2026-12-07", hours="6:30")
    assert len(stored(hass_storage, "bookings")) == 1
    assert hours(hass, entry, "booked_diff_week") == pytest.approx(-0.5)

    await call(hass, "delete_booking", date="2026-12-07")
    assert stored(hass_storage, "bookings") == []
    assert hours(hass, entry, "booked_diff_week") == pytest.approx(0.0)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_booking", date="2026-12-07")
    assert err.value.translation_key == "booking_not_found"


async def _call_on_monday(hass, start, end):
    result = await call(
        hass, "add_session", date="2026-12-07", start=start, end=end, kind="einsatz"
    )
    return result["session_id"]


async def test_call_over_22_oclock_needs_a_credit_day(hass, hass_storage, freezer):
    # S-L12: Einsatz Mon 20:00-23:30 with 6:00 worked
    entry = await setup(hass, freezer, "2026-12-07 23:50")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="14:00:00",
        kind="work",
    )
    session_id = await _call_on_monday(hass, "20:00:00", "23:30:00")

    # not picked: split by the 22:00 rule for display, nothing credited
    assert hours(hass, entry, "einsatz_today") == pytest.approx(2.0)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    missing = state(hass, entry, "einsatz_credited_today").attributes[
        "anrechnungstag_fehlt"
    ]
    assert [m["id"] for m in missing] == [session_id]

    # picked: start day -> whole call on Monday, credit capped at 7:00 - 6:00
    await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=False)
    assert hours(hass, entry, "einsatz_today") == pytest.approx(3.5)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)
    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert (
        state(hass, entry, "einsatz_credited_today").attributes["anrechnungstag_fehlt"]
        == []
    )

    # picked: next day -> nothing on Monday any more
    await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=True)
    assert hours(hass, entry, "einsatz_today") == pytest.approx(0.0)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    assert stored(hass_storage, "sessions")[1]["credit_next_day"] is True


async def test_no_credit_and_employer_credit_override_the_rule(
    hass, hass_storage, freezer
):
    # S-L13/S-L14: 6:30 worked + a 2:00 call
    entry = await setup(hass, freezer, "2026-12-07 21:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="14:30:00",
        kind="work",
    )
    session_id = await _call_on_monday(hass, "18:00:00", "20:00:00")
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.5)
    assert hours(hass, entry, "today") == pytest.approx(7.0)

    await call(hass, "edit_einsatz", session_id=session_id, no_credit=True)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    assert hours(hass, entry, "today") == pytest.approx(6.5)

    await call(
        hass,
        "edit_einsatz",
        session_id=session_id,
        no_credit=False,
        employer_credit_hours="1:00",
    )
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)
    assert hours(hass, entry, "today") == pytest.approx(7.5)
    assert stored(hass_storage, "sessions")[1]["employer_credit_minutes"] == 60

    await call(hass, "edit_einsatz", session_id=session_id, employer_credit_hours="")
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.5)
    assert stored(hass_storage, "sessions")[1]["employer_credit_minutes"] is None


async def test_credit_day_is_refused_for_a_call_inside_one_day(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-07 21:00")
    session_id = await _call_on_monday(hass, "18:00:00", "20:00:00")
    before = stored(hass_storage, "sessions")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=True)

    assert err.value.translation_key == "credit_day_not_applicable"
    assert stored(hass_storage, "sessions") == before


@pytest.mark.parametrize(
    ("text", "key"), [("abc", "invalid_hours"), ("-1", "negative_hours")]
)
async def test_bad_employer_credit_is_refused(hass, hass_storage, freezer, text, key):
    await setup(hass, freezer, "2026-12-07 21:00")
    session_id = await _call_on_monday(hass, "18:00:00", "20:00:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass, "edit_einsatz", session_id=session_id, employer_credit_hours=text
        )

    assert err.value.translation_key == key


async def test_edit_einsatz_needs_an_einsatz_and_something_to_change(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-07 21:00")
    work = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )
    einsatz_id = await _call_on_monday(hass, "18:00:00", "20:00:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=work["session_id"], no_credit=True)
    assert err.value.translation_key == "not_einsatz"

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=einsatz_id)
    assert err.value.translation_key == "nothing_to_change"

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id="does-not-exist", no_credit=True)
    assert err.value.translation_key == "session_not_found"
