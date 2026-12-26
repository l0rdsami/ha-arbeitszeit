import pytest

from ._helpers import call, setup
from ._store_data import stored
from .test_cards import send
from .test_panel import non_admin_client

NOW = "2026-12-07 16:00"
DAY = "2026-12-07"


async def started(hass, freezer):
    await setup(hass, freezer, NOW)
    added = await call(
        hass,
        "add_session",
        date=DAY,
        start="08:00:00",
        end="12:00:00",
        note="Plan",
    )
    return added["session_id"]


async def save(client, sid, shown=None, **fields):
    extra = {} if shown is None else {"shown": shown}
    return await send(
        client, "arbeitszeit/save_session", session_id=sid, **fields, **extra
    )


async def test_a_field_that_changed_meanwhile_stops_the_save_and_names_the_stored_value(
    hass, hass_ws_client, hass_storage, freezer
):
    sid = await started(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "edit_session", session_id=sid, end=f"{DAY} 15:00:00")
    before = stored(hass_storage)

    msg = await save(client, sid, {"end": f"{DAY} 12:00:00"}, end=f"{DAY} 14:50:00")

    assert msg["success"]
    assert msg["result"] == {
        "conflicts": [{"field": "end", "stored": f"{DAY} 15:00:00"}]
    }
    assert stored(hass_storage) == before


async def test_without_a_conflict_the_save_goes_through(
    hass, hass_ws_client, hass_storage, freezer
):
    sid = await started(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, sid, {"end": f"{DAY} 12:00:00"}, end=f"{DAY} 14:50:00")

    assert msg["success"] and msg["result"] == {}
    assert stored(hass_storage)[0]["end"] == "2026-12-07T13:50:00+00:00"


async def test_fields_the_user_did_not_touch_never_conflict(
    hass, hass_ws_client, hass_storage, freezer
):
    sid = await started(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "edit_session", session_id=sid, end=f"{DAY} 15:00:00")

    msg = await save(client, sid, {"note": "Plan"}, note="Neu")

    assert msg["success"] and msg["result"] == {}
    (row,) = stored(hass_storage)
    assert (row["note"], row["end"]) == ("Neu", "2026-12-07T14:00:00+00:00")


async def test_every_changed_field_that_differs_is_named(
    hass, hass_ws_client, hass_storage, freezer
):
    sid = await started(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    await call(
        hass,
        "edit_session",
        session_id=sid,
        start=f"{DAY} 07:30:00",
        note="Anders",
    )

    msg = await save(
        client,
        sid,
        {"start": f"{DAY} 08:00:00", "note": "Plan", "end": f"{DAY} 12:00:00"},
        start=f"{DAY} 08:10:00",
        note="Mein",
        end=f"{DAY} 12:30:00",
    )

    assert msg["result"]["conflicts"] == [
        {"field": "start", "stored": f"{DAY} 07:30:00"},
        {"field": "note", "stored": "Anders"},
    ]


async def test_a_running_session_that_ended_meanwhile_is_a_conflict_on_the_end(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-07 10:00")
    started_ = await call(hass, "start", start_time=f"{DAY}T08:00:00")
    sid = started_["session_id"]
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "stop", end_time=f"{DAY}T09:30:00")

    msg = await save(client, sid, {"end": ""}, end=f"{DAY} 09:45:00")

    assert msg["result"] == {
        "conflicts": [{"field": "end", "stored": f"{DAY} 09:30:00"}]
    }


async def test_the_credit_choices_are_checked_too(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-08 10:00")
    added = await call(
        hass,
        "add_session",
        date=DAY,
        start="21:30:00",
        end="23:00:00",
        kind="einsatz",
    )
    sid = added["session_id"]
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "edit_einsatz", session_id=sid, no_credit=True)
    await call(hass, "edit_einsatz", session_id=sid, employer_credit_hours="0:45")

    msg = await save(
        client,
        sid,
        {"no_credit": False, "employer_minutes": None},
        no_credit=True,
        employer_credit_hours="1:00",
    )

    assert msg["result"]["conflicts"] == [
        {"field": "no_credit", "stored": True},
        {"field": "employer_minutes", "stored": 45},
    ]


async def test_a_session_deleted_meanwhile_is_a_clear_refusal(
    hass, hass_ws_client, hass_storage, freezer
):
    sid = await started(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "delete_session", session_id=sid)

    msg = await save(client, sid, {"note": "Plan"}, note="Neu")

    assert msg["success"] is False
    assert msg["error"]["message"] == "This session does not exist"


async def test_the_services_used_by_automations_are_not_checked(
    hass, hass_storage, freezer
):
    sid = await started(hass, freezer)

    await call(hass, "edit_session", session_id=sid, end=f"{DAY} 15:00:00")
    await call(hass, "edit_session", session_id=sid, end=f"{DAY} 14:50:00")

    assert stored(hass_storage)[0]["end"] == "2026-12-07T13:50:00+00:00"


@pytest.mark.parametrize("shown", [{"end": 5}, {"colour": "red"}])
async def test_a_malformed_shown_is_refused_before_anything_changes(
    hass, hass_ws_client, hass_storage, freezer, shown
):
    sid = await started(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    before = stored(hass_storage)

    msg = await save(client, sid, shown, note="Neu")

    assert msg["success"] is False
    assert stored(hass_storage) == before


async def test_a_credit_day_chosen_meanwhile_is_a_conflict(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-08 10:00")
    added = await call(
        hass,
        "add_session",
        date=DAY,
        start="21:30:00",
        end="23:00:00",
        kind="einsatz",
    )
    sid = added["session_id"]
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "edit_einsatz", session_id=sid, credit_next_day=True)

    msg = await save(client, sid, {"credit_next_day": False}, credit_next_day=False)

    assert msg["result"]["conflicts"] == [{"field": "credit_next_day", "stored": True}]
