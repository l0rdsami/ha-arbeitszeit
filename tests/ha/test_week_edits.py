from dataclasses import replace
from unittest.mock import patch

import pytest
from homeassistant.helpers.storage import Store

from custom_components.arbeitszeit.core.model import (
    Break,
    BreakStatus,
    Session,
    SessionKind,
)

from ._detect import at, exactly, run_to
from ._helpers import call, local, setup
from ._store_data import stored
from .test_detection_restart import restart
from .test_einsatz_runtime import calls_of, leave_for_call, working
from .test_live_mode import break_asked
from .test_panel import NOW, admin_client, non_admin_client, ok_week

MONDAY = "2026-12-07"


async def send(client, command: str, **extra) -> dict:
    await client.send_json_auto_id({"type": f"arbeitszeit/{command}", **extra})
    return await client.receive_json()


async def add(hass, day: str, start: str, end: str, **extra) -> str:
    made = await call(hass, "add_session", date=day, start=start, end=end, **extra)
    return made["session_id"]


async def test_times_note_and_credit_are_saved_together(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "18:00", "19:00", kind="einsatz")
    client = await non_admin_client(hass, hass_ws_client)

    msg = await send(
        client,
        "save_session",
        session_id=session_id,
        end="2026-12-07 22:30:00",
        note="Leitstelle",
        employer_credit_hours="0:45",
    )

    assert msg["success"], msg
    (session,) = stored(hass_storage)
    assert session["end"] == "2026-12-07T21:30:00+00:00"
    assert session["note"] == "Leitstelle"
    assert session["source"] == "edited"
    assert session["employer_credit_minutes"] == 45


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        ({"credit_next_day": True}, "credit_day_after_save"),
        ({"employer_credit_hours": "viel"}, "invalid_hours"),
    ],
)
async def test_a_refused_part_stores_nothing_of_the_save(
    hass, hass_ws_client, hass_storage, freezer, extra, key
):
    await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "21:30", "22:30", kind="einsatz")
    before = [dict(s) for s in stored(hass_storage)]
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client,
        "save_session",
        session_id=session_id,
        end="2026-12-07 21:50:00",
        note="neu",
        **extra,
    )

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == key
    assert stored(hass_storage) == before


async def test_a_save_that_overlaps_stores_no_einsatz_fields(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await add(hass, MONDAY, "10:00", "11:00", kind="einsatz")
    session_id = await add(hass, MONDAY, "12:00", "13:00", kind="einsatz")
    before = [dict(s) for s in stored(hass_storage)]
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client,
        "save_session",
        session_id=session_id,
        start="2026-12-07 10:30:00",
        no_credit=True,
    )

    assert msg["error"]["translation_key"] == "session_overlap"
    assert stored(hass_storage) == before


async def test_an_entry_past_midnight_can_start_on_the_following_day(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "23:50", "00:30", end_date="2026-12-08")
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client, "save_session", session_id=session_id, start="2026-12-08 00:10:00"
    )

    assert msg["success"], msg
    (session,) = stored(hass_storage)
    assert session["start"] == "2026-12-07T23:10:00+00:00"
    assert session["end"] == "2026-12-07T23:30:00+00:00"


async def test_a_running_detected_call_ends_with_its_alarm(
    hass, hass_ws_client, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    client = await admin_client(hass, hass_ws_client)

    day = (await ok_week(client, week_start=MONDAY))["days"][0]
    (view,) = [s for s in day["sessions"] if s["kind"] == "einsatz"]
    assert view["ends_with_alarm"] is True
    assert [s["ends_with_alarm"] for s in day["sessions"] if s["kind"] == "work"] == [
        False
    ]

    await at(hass, freezer, "10:20", einsatz_alarm="off")

    client = await non_admin_client(hass, hass_ws_client)
    day = (await ok_week(client, week_start=MONDAY))["days"][0]
    (view,) = [s for s in day["sessions"] if s["kind"] == "einsatz"]
    assert view["ends_with_alarm"] is False


async def test_a_call_with_a_moved_start_can_be_confirmed_by_its_session(
    hass, hass_ws_client, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:20", einsatz_alarm="off")
    (made,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=made["id"], start="2026-12-07 10:08:00")
    client = await non_admin_client(hass, hass_ws_client)

    msg = await send(client, "confirm_session", session_id=made["id"])

    assert msg["success"], msg
    (session,) = calls_of(stored(hass_storage), "einsatz")
    assert session["confirmed"] is True
    await run_to(hass, freezer, "2026-12-08 12:00", step=600)
    assert [s["confirmed"] for s in calls_of(stored(hass_storage), "einsatz")] == [True]


async def test_an_unconfirmed_session_without_a_tracked_call_can_be_confirmed(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "10:00", "11:00", kind="einsatz")
    data = entry.runtime_data.data
    data.sessions = [replace(s, confirmed=False) for s in data.sessions]
    client = await admin_client(hass, hass_ws_client)

    msg = await send(client, "confirm_session", session_id=session_id)

    assert msg["success"], msg
    assert stored(hass_storage)[0]["confirmed"] is True


async def test_confirming_work_is_refused(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "10:00", "11:00")
    client = await admin_client(hass, hass_ws_client)

    msg = await send(client, "confirm_session", session_id=session_id)

    assert msg["error"]["translation_key"] == "not_einsatz"


async def test_a_break_of_a_vanished_session_is_refused(
    hass, hass_ws_client, hass_storage, freezer
):
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    entry = hass.config_entries.async_loaded_entries("arbeitszeit")[0]
    entry.runtime_data.data.sessions = []
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client, "set_break", break_id=brk["id"], deduct=True, shown="pending"
    )

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "break_not_found"


async def test_an_answer_given_without_detection_stays_final(
    hass, hass_ws_client, hass_storage, freezer
):
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    (entry,) = hass.config_entries.async_loaded_entries("arbeitszeit")
    options = dict(entry.options)
    hass.config_entries.async_update_entry(entry, options={})
    await hass.async_block_till_done()
    assert entry.runtime_data.engine is None
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client, "set_break", break_id=brk["id"], deduct=True, shown="pending"
    )
    assert msg["success"], msg
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()
    assert entry.runtime_data.engine is not None

    assert (await ok_week(client, week_start=MONDAY))["pending_breaks"] == []
    await at(hass, freezer, "11:00", presence="off")
    await at(hass, freezer, "11:30", presence="on")
    await run_to(hass, freezer, "11:35")
    (session,) = exactly(stored(hass_storage), 1)
    assert session["breaks"][0]["status"] == "deducted"


def spans(day: dict) -> list[tuple[int, int, str, str]]:
    return [(b["from"], b["to"], b["date"], b["start_time"]) for b in day["blocks"]]


async def test_blocks_are_cut_at_midnight(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    await add(hass, MONDAY, "23:50", "00:30", end_date="2026-12-08")
    client = await admin_client(hass, hass_ws_client)

    monday, tuesday = (await ok_week(client))["days"][:2]

    assert spans(monday) == [(1430, 1440, MONDAY, "23:50")]
    assert spans(tuesday) == [(0, 30, MONDAY, "23:50")]
    assert tuesday["sessions"] == []


async def test_a_session_from_sunday_night_is_drawn_on_monday(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await add(hass, "2026-12-06", "22:00", "01:00", end_date=MONDAY)
    client = await admin_client(hass, hass_ws_client)

    day = (await ok_week(client))["days"][0]

    assert spans(day) == [(0, 60, "2026-12-06", "22:00")]
    assert day["worked_h"] == pytest.approx(1.0)


async def test_a_running_session_is_drawn_up_to_now(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-10 23:00:00")
    client = await admin_client(hass, hass_ws_client)

    days = (await ok_week(client))["days"]

    assert spans(days[3]) == [(1380, 1440, "2026-12-10", "23:00")]
    assert spans(days[4]) == [(0, 960, "2026-12-10", "23:00")]
    assert days[5]["blocks"] == []


async def test_deducted_gaps_are_cut_with_their_block(hass, hass_ws_client, freezer):
    entry = await setup(hass, freezer, NOW)
    breaks = [
        Break(
            "cut",
            local(f"{MONDAY} 23:55"),
            local("2026-12-08 00:10"),
            BreakStatus.DEDUCTED,
        ),
        Break(
            "kept",
            local("2026-12-08 00:15"),
            local("2026-12-08 00:20"),
            BreakStatus.KEPT,
        ),
    ]
    entry.runtime_data.data.sessions = [
        Session(
            "s",
            SessionKind.WORK,
            local(f"{MONDAY} 23:00"),
            local("2026-12-08 01:00"),
            breaks=breaks,
        )
    ]
    client = await admin_client(hass, hass_ws_client)

    monday, tuesday = (await ok_week(client))["days"][:2]

    assert monday["blocks"][0]["gaps"] == [
        {"break_id": "cut", "from": 1435, "to": 1440}
    ]
    assert tuesday["blocks"][0]["gaps"] == [{"break_id": "cut", "from": 0, "to": 10}]


async def carried_on_tuesday(hass, hass_ws_client, freezer, worked_until, options=None):
    await setup(hass, freezer, NOW, options=options)
    await add(hass, MONDAY, "23:00", "23:30", kind="einsatz")
    await add(hass, "2026-12-08", "08:00", worked_until)
    client = await admin_client(hass, hass_ws_client)
    result = await ok_week(client)
    return result, [c["hours"] for c in result["days"][1]["carried"]]


@pytest.mark.parametrize(
    ("worked_until", "credited"), [("14:45", [0.25]), ("15:00", [])]
)
async def test_only_the_credited_part_of_a_call_is_carried(
    hass, hass_ws_client, freezer, worked_until, credited
):
    _, hours = await carried_on_tuesday(hass, hass_ws_client, freezer, worked_until)

    assert hours == credited


async def test_nothing_is_carried_while_crediting_is_off(hass, hass_ws_client, freezer):
    result, hours = await carried_on_tuesday(
        hass, hass_ws_client, freezer, "10:00", options={"crediting": False}
    )

    assert hours == []
    assert result["crediting"] is False


async def test_a_save_that_cannot_be_written_changes_nothing(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "18:00", "19:00", kind="einsatz")
    before = [dict(s) for s in stored(hass_storage)]
    client = await admin_client(hass, hass_ws_client)

    with patch.object(Store, "async_save", side_effect=OSError("disk full")):
        msg = await send(
            client, "save_session", session_id=session_id, note="x", no_credit=True
        )

    assert msg["error"]["translation_key"] == "save_failed"
    assert stored(hass_storage) == before


async def reconfigure(hass, entry, options) -> None:
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()


async def test_a_call_confirmed_without_detection_survives_its_expiry(
    hass, hass_ws_client, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:20", einsatz_alarm="off")
    (made,) = calls_of(stored(hass_storage), "einsatz")
    (entry,) = hass.config_entries.async_loaded_entries("arbeitszeit")
    options = dict(entry.options)
    await reconfigure(hass, entry, {})
    assert entry.runtime_data.engine is None
    client = await admin_client(hass, hass_ws_client)

    msg = await send(client, "confirm_session", session_id=made["id"])

    assert msg["success"], msg
    await reconfigure(hass, entry, options)
    await run_to(hass, freezer, "2026-12-08 12:00", step=600)
    assert [s["confirmed"] for s in calls_of(stored(hass_storage), "einsatz")] == [True]


@pytest.mark.parametrize(
    ("start", "kept"), [("2026-12-08 21:30:00", None), ("2026-12-07 23:10:00", True)]
)
async def test_a_moved_start_day_clears_the_chosen_credit_day(
    hass, hass_ws_client, hass_storage, freezer, start, kept
):
    entry = await setup(hass, freezer, NOW)
    session_id = await add(
        hass, MONDAY, "23:00", "22:30", kind="einsatz", end_date="2026-12-08"
    )
    data = entry.runtime_data.data
    data.sessions = [replace(s, credit_next_day=True) for s in data.sessions]
    client = await admin_client(hass, hass_ws_client)

    msg = await send(client, "save_session", session_id=session_id, start=start)

    assert msg["success"], msg
    (session,) = stored(hass_storage)
    assert session.get("credit_next_day") is kept


async def test_an_end_is_refused_while_the_alarm_runs(
    hass, hass_ws_client, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:10")
    (made,) = calls_of(stored(hass_storage), "einsatz")
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client,
        "save_session",
        session_id=made["id"],
        end="2026-12-07 10:05:00",
        note="neu",
    )

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "ends_with_alarm"
    assert calls_of(stored(hass_storage), "einsatz") == [made]


async def test_a_late_break_answer_does_not_reverse_another(
    hass, hass_ws_client, hass_storage, freezer
):
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    client = await admin_client(hass, hass_ws_client)
    answer = {"break_id": brk["id"], "shown": "pending"}
    assert (await send(client, "set_break", deduct=False, **answer))["success"]

    msg = await send(client, "set_break", deduct=True, **answer)

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "break_changed"
    assert stored(hass_storage)[0]["breaks"][0]["status"] == "kept"


@pytest.mark.parametrize(
    "moved",
    [{"start": "2026-12-08 21:30:00"}, {"end": "2026-12-08 22:45:00"}],
)
async def test_a_credit_day_is_refused_together_with_changed_times(
    hass, hass_ws_client, hass_storage, freezer, moved
):
    await setup(hass, freezer, NOW)
    session_id = await add(
        hass, MONDAY, "23:00", "22:30", kind="einsatz", end_date="2026-12-08"
    )
    before = [dict(s) for s in stored(hass_storage)]
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client,
        "save_session",
        session_id=session_id,
        note="neu",
        credit_next_day=False,
        **moved,
    )

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "credit_day_after_save"
    assert stored(hass_storage) == before


async def test_a_credit_day_is_stored_with_unchanged_times(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    session_id = await add(hass, MONDAY, "21:30", "22:30", kind="einsatz")
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client,
        "save_session",
        session_id=session_id,
        start="2026-12-07 21:30:00",
        end="2026-12-07 22:30:00",
        credit_next_day=True,
    )

    assert msg["success"], msg
    assert stored(hass_storage)[0]["credit_next_day"] is True


async def test_an_alarm_that_ended_during_a_restart_waits_for_the_answer(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")
    await run_to(hass, freezer, "10:35")
    (made,) = calls_of(stored(hass_storage), "einsatz")
    client = await admin_client(hass, hass_ws_client)

    day = (await ok_week(client, week_start=MONDAY))["days"][0]
    (view,) = [s for s in day["sessions"] if s["kind"] == "einsatz"]
    msg = await send(
        client, "save_session", session_id=made["id"], end="2026-12-07 10:20:00"
    )

    assert (view["ends_with_alarm"], view["alarm_unanswered"]) == (True, True)
    assert msg["error"]["translation_key"] == "alarm_unanswered"
    assert calls_of(stored(hass_storage), "einsatz") == [made]


async def test_the_second_half_past_two_counts_as_another_time(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    entry.runtime_data.data.sessions = [
        Session(
            "s",
            SessionKind.EINSATZ,
            local("2026-10-24 21:00"),
            local("2026-10-25 02:30").replace(fold=1),
        )
    ]
    client = await admin_client(hass, hass_ws_client)
    await ok_week(client)
    before = [dict(s) for s in hass_storage_sessions(hass_storage)]

    msg = await send(
        client,
        "save_session",
        session_id="s",
        end="2026-10-25 02:30:00",
        credit_next_day=True,
    )

    assert msg["success"] is False
    assert msg["error"]["translation_key"] == "credit_day_after_save"
    assert hass_storage_sessions(hass_storage) == before
    assert entry.runtime_data.data.sessions[0].credit_next_day is None


def hass_storage_sessions(hass_storage) -> list[dict]:
    return hass_storage.get("arbeitszeit", {}).get("data", {}).get("sessions", [])
