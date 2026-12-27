from dataclasses import replace
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events

from ._detect import (
    LIVE_EVENTS,
    at,
    exactly,
    put,
    run_to,
    setup_detection,
    span,
    utc,
)
from ._helpers import call, entity_id, local, state
from ._store_data import stored
from .test_notifications import ON, phone_of, v
from .test_panel import non_admin_client

LIVE = ON
SESSION_TAG = "arbeitszeit_session"
QUESTION_TAG = "arbeitszeit_frage"


def of_tag(calls, tag: str) -> list:
    return [
        c
        for c in calls
        if v(c)["data"].get("tag") == tag and v(c)["message"] != "clear_notification"
    ]


def cleared_tags(calls) -> list[str]:
    return [
        v(c)["data"]["tag"] for c in calls if v(c)["message"] == "clear_notification"
    ]


def refusals(calls) -> list:
    return [c for c in calls if v(c)["message"].startswith("Nicht übernommen")]


async def tap(hass, action: str) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()


def button(phone, name: str) -> str:
    for one in reversed(phone):
        for action in v(one)["data"].get("actions", []):
            if action["action"].split(":")[0] == f"ARBEITSZEIT_{name}":
                return action["action"]
    raise AssertionError(f"no {name} button on any notification")


async def press(hass, name: str) -> None:
    await tap(hass, button(phone_of(hass), name))


def status(hass, entry) -> str:
    return state(hass, entry, "status").state


async def working(hass, freezer, options=LIVE):
    entry = await setup_detection(hass, freezer, options=options)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    return entry


async def asked(hass, freezer, options=LIVE):
    entry = await working(hass, freezer, options)
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:06")
    return entry


def action_ids(call) -> list[tuple[str, str]]:
    return [(a["action"], a["title"]) for a in v(call)["data"]["actions"]]


async def test_a_detected_session_is_real(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")

    (session,) = exactly(stored(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("12:00"))
    assert session["source"] == "detected"
    assert [c for c in phone if v(c)["message"].startswith("Erkannt")] == []


async def test_the_tracker_events_go_out_on_the_bus(hass, hass_storage, freezer):
    seen = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in LIVE_EVENTS}
    await working(hass, freezer)
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")

    assert [n for n, events in seen.items() if events] == [
        "started",
        "left_desk",
        "stopped",
    ]
    assert seen["stopped"][0].data["reason"] == "auto"


async def test_the_status_follows_the_tracker(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, options=LIVE)
    assert status(hass, entry) == "inaktiv"
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    assert status(hass, entry) == "arbeitet"
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:02")
    assert status(hass, entry) == "weg"
    await run_to(hass, freezer, "09:06")
    assert status(hass, entry) == "nachfrage"


async def test_the_session_notification_runs_a_stopwatch_and_follows_the_desk(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    assert (v(note)["title"], v(note)["persons"]) == (
        "Arbeitszeit",
        ["person.test_user"],
    )
    assert "08:02" in v(note)["message"]
    started = int(local("2026-12-07 08:02").timestamp())
    assert v(note)["data"] == {
        "tag": SESSION_TAG,
        "sticky": True,
        "persistent": True,
        "chronometer": True,
        "alert_once": True,
        "when": started,
        "channel": "Arbeitszeit",
        "importance": "low",
        "actions": v(note)["data"]["actions"],
        "clickAction": "/arbeitszeit",
        "url": "/arbeitszeit",
    }
    (running,) = stored(hass_storage)
    assert action_ids(note) == [
        (f"ARBEITSZEIT_STOP:{running['id']}", "Stoppen"),
        (f"ARBEITSZEIT_DISCARD:{running['id']}", "Sitzung verwerfen"),
    ]

    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:06")
    away = of_tag(phone, SESSION_TAG)[-1]
    assert "09:00" in v(away)["message"]
    assert (v(away)["data"]["when"], v(away)["data"]["sticky"]) == (started, True)

    await press(hass, "CONTINUE")
    back = of_tag(phone, SESSION_TAG)[-1]
    assert "08:02" in v(back)["message"]
    assert "09:00" not in v(back)["message"]


async def test_leaving_the_desk_asks_with_the_three_actions(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)

    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    assert v(question)["data"]["channel"] == "Arbeitszeit"
    assert v(question)["data"]["sticky"] is True
    (running,) = stored(hass_storage)
    token = f"{running['id']}:{int(local('2026-12-07 09:05').timestamp())}"
    assert action_ids(question) == [
        (f"ARBEITSZEIT_STOP_LEFT:{token}", "Als ich gegangen bin (09:00)"),
        (f"ARBEITSZEIT_STOP_NOW:{token}", "Jetzt"),
        (f"ARBEITSZEIT_CONTINUE:{token}", "Weiterarbeiten"),
    ]
    assert "09:00" in v(question)["message"]


async def answer_left(hass, freezer):
    await run_to(hass, freezer, "09:20")
    await press(hass, "STOP_LEFT")


async def answer_now(hass, freezer):
    await run_to(hass, freezer, "09:20")
    await press(hass, "STOP_NOW")


async def no_answer(hass, freezer):
    await run_to(hass, freezer, "10:10")


async def stop_service(hass, freezer):
    await call(hass, "stop")


async def pc_takes_over(hass, freezer):
    await at(hass, freezer, "09:30", power="400.0")
    await run_to(hass, freezer, "09:40")


@pytest.mark.parametrize(
    ("answer", "end"),
    [
        (answer_left, "09:00"),
        (answer_now, "09:20"),
        (no_answer, "09:00"),
        (stop_service, "09:06"),
        (pc_takes_over, None),
    ],
)
async def test_every_way_out_of_the_stop_question_clears_both_tags(
    hass, hass_storage, freezer, answer, end
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)

    await answer(hass, freezer)

    first = stored(hass_storage)[0]
    assert first["start"] == utc("08:02")
    if end is not None:
        assert first["end"] == utc(end)
        assert status(hass, entry) == "inaktiv"
    replaced = answer is pc_takes_over
    assert sorted(cleared_tags(phone)) == [
        *([] if replaced else [QUESTION_TAG]),
        SESSION_TAG,
    ]
    if replaced:
        assert v(of_tag(phone, QUESTION_TAG)[-1])["message"].startswith("Pause 09:00")


async def test_weiterarbeiten_keeps_the_session_and_takes_the_question_away(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)

    await press(hass, "CONTINUE")
    await run_to(hass, freezer, "11:00")

    (session,) = exactly(stored(hass_storage), 1)
    assert session["end"] is None
    assert status(hass, entry) == "arbeitet"
    assert cleared_tags(phone) == [QUESTION_TAG]
    assert exactly(of_tag(phone, QUESTION_TAG), 1)


async def walk_past(hass, freezer, moment: str) -> None:
    await at(hass, freezer, moment, presence="on")
    freezer.tick(1)
    put(hass, presence="off")
    await hass.async_block_till_done()


async def test_walking_past_after_weiterarbeiten_asks_again_only_after_a_return(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    await press(hass, "CONTINUE")

    for moment in ("09:10", "09:20"):
        await walk_past(hass, freezer, moment)
    await run_to(hass, freezer, "09:30")

    assert status(hass, entry) == "arbeitet"
    exactly(of_tag(phone, QUESTION_TAG), 1)

    await at(hass, freezer, "09:40", presence="on")
    await run_to(hass, freezer, "09:43")
    await at(hass, freezer, "09:50", presence="off")
    await run_to(hass, freezer, "09:57")

    assert status(hass, entry) == "nachfrage"
    (_, again) = exactly(of_tag(phone, QUESTION_TAG), 2)
    assert v(again)["message"] == "Weg seit 09:50. Arbeitszeit beenden?"


async def break_asked(hass, freezer):
    entry = await asked(hass, freezer)
    await at(hass, freezer, "09:20", presence="on")
    await run_to(hass, freezer, "09:30")
    return entry


async def test_the_break_question_replaces_the_stop_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)

    assert QUESTION_TAG not in cleared_tags(phone)
    _stop_question, break_question = exactly(of_tag(phone, QUESTION_TAG), 2)
    assert "09:00–09:20 (20 min)" in v(break_question)["message"]
    assert v(break_question)["data"]["sticky"] is True
    (session,) = exactly(stored(hass_storage), 1)
    (brk,) = session["breaks"]
    assert action_ids(break_question) == [
        (f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}", "Ja, abziehen"),
        (f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}", "Nein, war Arbeit"),
    ]
    assert brk["status"] == "pending"


async def test_a_break_question_is_not_pushed_twice_for_the_same_moment(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (session,) = exactly(stored(hass_storage), 1)
    (brk,) = session["breaks"]

    hass.bus.async_fire(
        "arbeitszeit_break_question",
        {
            "break_id": brk["id"],
            "start": brk["start"],
            "end": brk["end"],
        },
    )
    await hass.async_block_till_done()

    exactly(of_tag(phone, QUESTION_TAG), 2)


@pytest.mark.parametrize(
    ("how", "status_after"),
    [("DEDUCT", "deducted"), ("KEEP", "kept"), ("panel", "deducted")],
)
async def test_a_break_answer_settles_the_break_and_clears_the_question(
    hass, hass_ws_client, hass_storage, freezer, how, status_after
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]

    if how == "panel":
        client = await non_admin_client(hass, hass_ws_client)
        await client.send_json_auto_id(
            {"type": "arbeitszeit/answer_break", "break_id": brk["id"], "deduct": True}
        )
        assert (await client.receive_json())["success"]
    else:
        await tap(hass, f"ARBEITSZEIT_BREAK_{how}_{brk['id']}")

    (session,) = stored(hass_storage)
    assert [b["status"] for b in session["breaks"]] == [status_after]
    assert session["end"] is None
    assert cleared_tags(phone) == [QUESTION_TAG]


async def test_an_unanswered_break_question_outlives_the_session(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)

    await call(hass, "stop")

    assert cleared_tags(phone) == [SESSION_TAG]
    (brk,) = stored(hass_storage)[0]["breaks"]
    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}")
    (session,) = stored(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["deducted"]
    assert QUESTION_TAG in cleared_tags(phone)


async def test_stimmt_nicht_discards_the_session_and_blocks_a_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    discarded = async_capture_events(hass, "arbeitszeit_discarded")
    entry = await working(hass, freezer)

    await press(hass, "DISCARD")
    await run_to(hass, freezer, "08:30")

    assert stored(hass_storage) == []
    assert len(discarded) == 1
    assert status(hass, entry) == "inaktiv"
    assert cleared_tags(phone) == [SESSION_TAG]
    log = stored(hass_storage, "detection_log")
    assert "false_positive" in [e["verdict"] for e in log]


async def test_stoppen_on_the_session_notification_stops_now(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await press(hass, "STOP")
    await run_to(hass, freezer, "10:00")

    (session,) = exactly(stored(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))
    assert cleared_tags(phone) == [SESSION_TAG]


@pytest.mark.parametrize(
    ("asked_first", "action"),
    [
        (True, "STOP_NOW"),
        (False, "ARBEITSZEIT_STOP_LEFT:nosuchsession:123"),
        (False, "ARBEITSZEIT_BREAK_DEDUCT_nosuchbreak"),
    ],
)
async def test_a_late_or_unknown_answer_is_refused_with_a_reason(
    hass, hass_storage, freezer, asked_first, action
):
    phone = phone_of(hass)
    if asked_first:
        await asked(hass, freezer)
        await run_to(hass, freezer, "10:10")
        action = button(phone, action)
    else:
        await working(hass, freezer)
    before = stored(hass_storage)

    await tap(hass, action)

    assert stored(hass_storage) == before
    (refusal,) = exactly(refusals(phone), 1)
    assert len(v(refusal)["message"]) > len("Nicht übernommen: ")
    assert v(refusal)["data"]["channel"] == "Arbeitszeit"


async def test_a_tap_with_an_action_of_another_app_is_none_of_our_business(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    before = len(phone)

    await tap(hass, "SOMETHING_ELSE")

    assert len(phone) == before


async def test_the_start_service_starts_a_tracked_session(hass, hass_storage, freezer):
    started = async_capture_events(hass, "arbeitszeit_started")
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)

    result = await call(hass, "start")
    with pytest.raises(ServiceValidationError):
        await call(hass, "start")

    (session,) = exactly(stored(hass_storage), 1)
    assert result["session_id"] == session["id"]
    assert (session["source"], session["start"]) == ("manual", utc("08:00"))
    assert len(started) == 1
    assert status(hass, entry) == "arbeitet"
    exactly(of_tag(phone, SESSION_TAG), 1)
    await run_to(hass, freezer, "08:07")
    assert status(hass, entry) == "nachfrage"
    exactly(of_tag(phone, QUESTION_TAG), 1)


async def test_the_stop_service_stops_through_the_tracker(hass, hass_storage, freezer):
    stopped = async_capture_events(hass, "arbeitszeit_stopped")
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await call(hass, "stop")
    with pytest.raises(ServiceValidationError):
        await call(hass, "stop")
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "11:00")

    (session,) = exactly(stored(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))
    assert [e.data["reason"] for e in stopped] == ["manual"]
    assert status(hass, entry) == "inaktiv"


async def test_after_a_manual_stop_only_a_known_leaving_rearms(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    await call(hass, "stop")

    await at(hass, freezer, "08:40", presence="unavailable")
    await at(hass, freezer, "08:41", presence="on")
    await run_to(hass, freezer, "08:45")
    exactly(stored(hass_storage), 1)

    await at(hass, freezer, "08:46", presence="off")
    await at(hass, freezer, "08:50", presence="on")
    await run_to(hass, freezer, "08:55")

    first, second = exactly(stored(hass_storage), 2)
    assert span(first) == (utc("08:02"), utc("08:30"))
    assert second["start"] == utc("08:50")


async def test_deleting_the_running_session_leaves_the_tracker_idle(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    (session,) = stored(hass_storage)

    await call(hass, "delete_session", session_id=session["id"])

    assert stored(hass_storage) == []
    assert status(hass, entry) == "inaktiv"


async def test_the_switch_starts_and_stops_through_the_tracker(
    hass, hass_storage, freezer
):
    started = async_capture_events(hass, "arbeitszeit_started")
    stopped = async_capture_events(hass, "arbeitszeit_stopped")
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)
    switch = entity_id(entry, hass, "switch", "tracking")

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": switch}, blocking=True
    )
    await hass.async_block_till_done()
    assert len(started) == 1
    assert status(hass, entry) == "arbeitet"

    await run_to(hass, freezer, "08:03")
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": switch}, blocking=True
    )
    await hass.async_block_till_done()
    assert [e.data["reason"] for e in stopped] == ["manual"]
    assert status(hass, entry) == "inaktiv"


async def test_a_restart_shows_the_session_again_once_and_asks_nothing_again(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    phone.clear()

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    assert v(note)["data"]["when"] == int(local("2026-12-07 08:02").timestamp())
    assert of_tag(phone, QUESTION_TAG) == []
    exactly(stored(hass_storage), 1)


async def test_a_question_settled_during_the_downtime_is_taken_away_at_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    freezer.move_to(local("2026-12-07 10:10"))

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    (session,) = exactly(stored(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("09:00"))
    assert set(cleared_tags(phone)) == {QUESTION_TAG, SESSION_TAG}


async def test_a_restart_without_anything_open_sends_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, options=LIVE)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert phone == []


async def test_a_manual_session_open_at_a_reload_is_adopted(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=ON)
    await call(hass, "start")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await at(hass, freezer, "08:01", presence="on", power="160.0")
    await run_to(hass, freezer, "08:30")

    exactly(stored(hass_storage), 1)
    assert status(hass, entry) == "arbeitet"
    await call(hass, "stop")
    (session,) = exactly(stored(hass_storage), 1)
    assert session["end"] == utc("08:30")


async def stop_question_over_old_break(hass, freezer, options=LIVE):
    entry = await break_asked(hass, freezer)
    await at(hass, freezer, "11:00", presence="off")
    await run_to(hass, freezer, "11:06")
    return entry


def last_question(phone):
    return v(of_tag(phone, QUESTION_TAG)[-1])


@pytest.mark.parametrize(
    "settle",
    ["auto", "STOP_NOW", "STOP_LEFT", "CONTINUE", "service"],
)
async def test_a_settled_stop_question_gives_the_phone_back_the_pending_break(
    hass, hass_storage, freezer, settle
):
    phone = phone_of(hass)
    await stop_question_over_old_break(hass, freezer)
    assert "beenden" in last_question(phone)["message"]

    if settle == "auto":
        await run_to(hass, freezer, "12:10")
    elif settle == "service":
        await call(hass, "stop")
    else:
        await press(hass, settle)

    last = last_question(phone)
    assert "Pause 09:00–09:20 (20 min) abziehen?" in last["message"]
    assert "beenden" not in last["message"]
    assert [a["title"] for a in last["data"]["actions"]] == [
        "Ja, abziehen",
        "Nein, war Arbeit",
    ]
    assert QUESTION_TAG not in cleared_tags(phone)


async def test_answering_the_re_asked_break_clears_the_tag(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await stop_question_over_old_break(hass, freezer)
    await run_to(hass, freezer, "12:10")
    (session,) = stored(hass_storage)
    (brk,) = session["breaks"]

    await tap(hass, f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}")

    assert cleared_tags(phone).count(QUESTION_TAG) == 1


async def test_a_newer_break_settles_the_older_one_as_kept_and_is_the_one_asked(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")
    await at(hass, freezer, "10:15", presence="on")
    await run_to(hass, freezer, "10:30")
    assert "Pause 10:00" in last_question(phone)["message"]
    await at(hass, freezer, "11:00", presence="off")
    await run_to(hass, freezer, "11:06")

    await press(hass, "STOP_NOW")

    assert "Pause 10:00–10:15" in last_question(phone)["message"]
    (session,) = stored(hass_storage)
    older = next(b for b in session["breaks"] if b["start"] == utc("09:00"))
    assert older["status"] == "kept"
    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{older['id']}")
    assert (
        next(b for b in stored(hass_storage)[0]["breaks"] if b["id"] == older["id"])[
            "status"
        ]
        == "kept"
    )


async def test_editing_the_end_of_detected_work_allows_a_new_start_after_reload(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    (running,) = stored(hass_storage)
    await call(
        hass,
        "edit_session",
        session_id=running["id"],
        end="2026-12-07 08:15:00",
        note="Korrektur",
    )
    assert status(hass, entry) == "inaktiv"

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await call(hass, "start")
    closed, opened = stored(hass_storage)
    assert span(closed) == (utc("08:02"), utc("08:15"))
    assert (closed["source"], closed["note"]) == ("edited", "Korrektur")
    assert opened["end"] is None
    assert status(hass, entry) == "arbeitet"


@pytest.mark.parametrize("service", ["stop", "discard_current", "start"])
async def test_a_failed_save_of_a_live_service_changes_nothing(
    hass, hass_storage, freezer, service
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    if service == "start":
        await call(hass, "stop")
    await hass.async_block_till_done()
    stops = async_capture_events(hass, "arbeitszeit_stopped")
    before = [dict(s) for s in stored(hass_storage)]

    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError) as err,
    ):
        await call(hass, service)

    assert err.value.translation_key == "save_failed"
    sessions = entry.runtime_data.data.sessions
    if service == "start":
        assert [s.end is not None for s in sessions] == [True]
        assert status(hass, entry) == "inaktiv"
    else:
        assert [s.end for s in sessions] == [None]
        assert status(hass, entry) == "arbeitet"
    await hass.async_block_till_done()
    assert stored(hass_storage) == before
    assert stops == []
    if service == "start":
        await call(hass, "start")
        assert status(hass, entry) == "arbeitet"
    if service == "stop":
        await call(hass, "stop")
        await hass.async_block_till_done()
        assert len(stops) == 1
        (session,) = exactly(stored(hass_storage), 1)
        assert span(session) == (utc("08:02"), utc("08:30"))
        assert status(hass, entry) == "inaktiv"


@pytest.mark.parametrize("how", ["tap", "panel"])
async def test_a_failed_save_of_a_break_answer_changes_nothing(
    hass, hass_ws_client, hass_storage, freezer, how
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    await hass.async_block_till_done()
    (brk,) = stored(hass_storage)[0]["breaks"]
    before = [dict(s) for s in stored(hass_storage)]
    client = await non_admin_client(hass, hass_ws_client)

    async def answer() -> bool:
        if how == "tap":
            await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}")
            return True
        await client.send_json_auto_id(
            {"type": "arbeitszeit/answer_break", "break_id": brk["id"], "deduct": True}
        )
        return (await client.receive_json())["success"]

    with patch.object(Store, "async_save", side_effect=OSError("disk full")):
        assert (await answer()) is (how == "tap")

    await hass.async_block_till_done()
    assert stored(hass_storage) == before
    assert cleared_tags(phone) == []
    assert await answer() is True
    assert [b["status"] for b in stored(hass_storage)[0]["breaks"]] == ["deducted"]


async def test_a_session_closed_in_the_record_but_open_in_the_tracker_is_settled(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    data = entry.runtime_data.data
    data.sessions = [
        replace(s, end=dt_util.parse_datetime(utc("08:03"))) for s in data.sessions
    ]

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert status(hass, entry) == "inaktiv"
    (closed,) = stored(hass_storage)
    assert span(closed) == (utc("08:02"), utc("08:03"))
    await call(hass, "start")
    assert status(hass, entry) == "arbeitet"
    assert len(stored(hass_storage)) == 2


async def test_settled_work_is_not_restarted_while_the_desk_signals_stay_on(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    data = entry.runtime_data.data
    data.sessions = [
        replace(s, end=dt_util.parse_datetime(utc("08:03"))) for s in data.sessions
    ]

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, "09:00")

    assert status(hass, entry) == "inaktiv"
    assert len(stored(hass_storage)) == 1


async def test_editing_the_start_of_detected_work_moves_the_tracker_start(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    (running,) = stored(hass_storage)

    await call(
        hass, "edit_session", session_id=running["id"], start="2026-12-07 07:30:00"
    )

    assert stored(hass_storage, "snapshot")["open_session_start"] == utc("07:30")


def false_positives(hass_storage) -> list:
    log = stored(hass_storage, "detection_log")
    return [e for e in log if e["verdict"] == "false_positive"]


@pytest.mark.parametrize("how", ["discard_current", "delete_session", "tap"])
async def test_discarding_a_manual_session_is_no_false_positive(
    hass, hass_storage, freezer, how
):
    phone_of(hass)
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)
    session_id = (await call(hass, "start"))["session_id"]

    if how == "tap":
        await press(hass, "DISCARD")
    else:
        await call(
            hass, how, **({"session_id": session_id} if how == "delete_session" else {})
        )
    assert await hass.config_entries.async_unload(entry.entry_id)

    assert stored(hass_storage) == []
    assert false_positives(hass_storage) == []
