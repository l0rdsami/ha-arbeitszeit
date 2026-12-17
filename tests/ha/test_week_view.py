from unittest.mock import patch

import pytest
from homeassistant.helpers.storage import Store

from ._helpers import call, setup, state
from ._store_data import stored
from .test_live_mode import QUESTION_TAG, break_asked, cleared_tags, phone_of
from .test_panel import (
    NOW,
    admin_client,
    live_break_question,
    non_admin_client,
    ok_week,
)

MONDAY = "2026-12-07"


async def set_break(client, break_id: str, deduct: bool, shown: str) -> dict:
    await client.send_json_auto_id(
        {
            "type": "arbeitszeit/set_break",
            "break_id": break_id,
            "deduct": deduct,
            "shown": shown,
        }
    )
    return await client.receive_json()


async def monday(client) -> dict:
    return (await ok_week(client, week_start=MONDAY))["days"][0]


async def test_a_settled_break_can_be_switched_back_and_forth(
    hass, hass_ws_client, hass_storage, freezer
):
    await live_break_question(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    (brk,) = (await ok_week(client, week_start=MONDAY))["pending_breaks"]
    assert (await set_break(client, brk["id"], True, "pending"))["success"]
    deducted = (await monday(client))["worked_h"]

    assert (await set_break(client, brk["id"], False, "deducted"))["success"]

    (session,) = stored(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["kept"]
    assert (await monday(client))["worked_h"] == pytest.approx(deducted + 0.5)
    assert (await set_break(client, brk["id"], True, "kept"))["success"]
    assert (await monday(client))["worked_h"] == pytest.approx(deducted)
    assert stored(hass_storage)[0]["breaks"][0]["status"] == "deducted"


async def test_switching_an_open_break_also_settles_the_question_on_the_phone(
    hass, hass_ws_client, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    client = await non_admin_client(hass, hass_ws_client)

    assert (await set_break(client, brk["id"], True, "pending"))["success"]
    await hass.async_block_till_done()

    assert stored(hass_storage)[0]["breaks"][0]["status"] == "deducted"
    assert cleared_tags(phone) == [QUESTION_TAG]
    assert (await ok_week(client, week_start=MONDAY))["pending_breaks"] == []


async def test_switching_an_unknown_break_is_refused(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)

    msg = await set_break(client, "nope", True, "pending")

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "break_not_found"


async def test_a_failed_save_of_a_switched_break_changes_nothing(
    hass, hass_ws_client, hass_storage, freezer
):
    await live_break_question(hass, freezer)
    client = await admin_client(hass, hass_ws_client)
    (brk,) = (await ok_week(client, week_start=MONDAY))["pending_breaks"]
    assert (await set_break(client, brk["id"], True, "pending"))["success"]
    worked = (await monday(client))["worked_h"]

    with patch.object(Store, "async_save", side_effect=OSError("disk full")):
        msg = await set_break(client, brk["id"], False, "deducted")

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "save_failed"
    assert (await monday(client))["worked_h"] == worked
    assert stored(hass_storage)[0]["breaks"][0]["status"] == "deducted"


async def einsatz(hass, day: str, start: str, end: str, **extra) -> str:
    made = await call(
        hass,
        "add_session",
        date=day,
        start=start,
        end=end,
        kind="einsatz",
        **extra,
    )
    return made["session_id"]


async def test_a_call_over_22_has_no_day_until_one_is_chosen(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    session_id = await einsatz(hass, MONDAY, "21:30", "22:30")
    client = await admin_client(hass, hass_ws_client)

    days = (await ok_week(client))["days"]

    (call_view,) = days[0]["sessions"]
    assert call_view["crosses_cutoff"] is True
    assert call_view["too_long"] is False
    assert call_view["credit_date"] is None
    assert call_view["no_credit"] is False
    assert call_view["employer_minutes"] is None
    assert days[1]["carried"] == []

    await call(
        hass,
        "edit_einsatz",
        session_id=session_id,
        credit_next_day=True,
        employer_credit_hours="0:45",
    )
    days = (await ok_week(client))["days"]

    (call_view,) = days[0]["sessions"]
    assert call_view["credit_date"] == "2026-12-08"
    assert call_view["employer_minutes"] == 45
    assert days[0]["carried"] == []
    assert days[1]["carried"] == [
        {"date": MONDAY, "start_time": "21:30", "hours": 0.75}
    ]


async def test_a_call_that_began_after_22_counts_for_the_next_day(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await einsatz(hass, "2026-12-09", "23:20", "00:10", end_date="2026-12-10")
    client = await admin_client(hass, hass_ws_client)

    days = (await ok_week(client))["days"]

    (call_view,) = days[2]["sessions"]
    assert call_view["crosses_cutoff"] is False
    assert call_view["credit_date"] == "2026-12-10"
    assert days[2]["carried"] == []
    (carried,) = days[3]["carried"]
    assert (carried["date"], carried["start_time"]) == ("2026-12-09", "23:20")
    assert carried["hours"] == pytest.approx(50 / 60, abs=1e-4)


async def test_a_call_from_last_sunday_night_shows_up_on_monday(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await einsatz(hass, "2026-12-06", "23:00", "23:30")
    client = await admin_client(hass, hass_ws_client)

    day = (await ok_week(client))["days"][0]

    assert day["sessions"] == []
    assert day["carried"] == [
        {"date": "2026-12-06", "start_time": "23:00", "hours": 0.5}
    ]


async def test_a_call_that_is_not_credited_is_not_carried(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    session_id = await einsatz(hass, MONDAY, "23:00", "23:30")
    await call(hass, "edit_einsatz", session_id=session_id, no_credit=True)
    client = await admin_client(hass, hass_ws_client)

    days = (await ok_week(client))["days"]

    assert days[0]["sessions"][0]["no_credit"] is True
    assert days[1]["carried"] == []


async def test_the_week_carries_the_balance_and_the_booking_note(
    hass, hass_ws_client, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "set_booking", date=MONDAY, hours="7:15", note="Portal")
    client = await admin_client(hass, hass_ws_client)

    result = await ok_week(client)

    assert result["balance_h"] == float(state(hass, entry, "balance").state)
    assert result["crediting"] is True
    assert result["days"][0]["booked_note"] == "Portal"
    assert result["days"][1]["booked_note"] is None
    assert "forms" not in result
