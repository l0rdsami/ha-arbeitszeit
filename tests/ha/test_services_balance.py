from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from ._helpers import call, hours, nothing_stored, setup, state
from ._store_data import KEY, file_of


def stored(hass_storage: dict, name: str) -> list[dict]:
    return hass_storage[KEY]["data"][name]


@pytest.mark.parametrize(
    ("text", "day", "minutes", "balance"),
    [
        ("2:00", "2026-12-12", 120, 2.0),
        ("-0:30", "2026-12-12", -30, -0.5),
        ("1,5", "2026-12-12", 90, 1.5),
        ("+0.25", "2026-12-12", 15, 0.25),
        ("1:00", "2026-12-13", 60, 0.0),
    ],
)
async def test_an_adjustment_counts_from_its_date_on(
    hass, hass_storage, freezer, text, day, minutes, balance
):
    entry = await setup(hass, freezer, "2026-12-12 10:00")

    await call(hass, "adjust_balance", hours=text, reason="synthetic", date=day)

    assert hours(hass, entry, "balance") == pytest.approx(balance)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(balance)
    [adjustment] = stored(hass_storage, "adjustments")
    assert (adjustment["date"], adjustment["minutes"], adjustment["reason"]) == (
        day,
        minutes,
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


async def test_a_booking_is_compared_replaced_and_deleted_but_never_counts(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    await call(hass, "add_session", date="2026-12-07", start="08:00:00", end="15:00:00")

    await call(hass, "set_booking", date="2026-12-07", hours="7:15")
    assert hours(hass, entry, "booked_diff_week") == pytest.approx(0.25)
    assert hours(hass, entry, "booked_diff_total") == pytest.approx(0.25)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(0.0)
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

    assert hours(hass, entry, "einsatz_today") == pytest.approx(2.0)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    missing = state(hass, entry, "einsatz_credited_today").attributes[
        "anrechnungstag_fehlt"
    ]
    assert [m["id"] for m in missing] == [session_id]

    await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=False)
    assert hours(hass, entry, "einsatz_today") == pytest.approx(3.5)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)
    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert (
        state(hass, entry, "einsatz_credited_today").attributes["anrechnungstag_fehlt"]
        == []
    )

    await call(hass, "edit_einsatz", session_id=session_id, credit_next_day=True)
    assert hours(hass, entry, "einsatz_today") == pytest.approx(0.0)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    assert stored(hass_storage, "sessions")[1]["credit_next_day"] is True


async def test_no_credit_and_employer_credit_override_the_rule(
    hass, hass_storage, freezer
):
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
