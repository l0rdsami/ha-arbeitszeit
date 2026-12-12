"""PR 17: live mode (IMPLEMENTATION §5.3–5.6, §7.4; PLAN §3, §7b).

In live mode the tracker's sessions are real sessions, nothing is reviewed, and the
integration talks to the phone itself: an ongoing notification while a session
runs, the question when the desk is left, the break question. Everything goes
through the notify script (the boundary, replaced by a recording service); taps
are `mobile_app_notification_action` events.

The day (all synthetic, Mon 7 Dec 2026, Berlin = UTC+1): arrive 08:00, the laptop
counts as in use from 08:02 and the session starts then. Leaving the desk at
09:00 is asked at 09:05 and, unanswered, ends at 09:00 when the hour is over at
10:05.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import async_capture_events

from ._detect import (
    LIVE_EVENTS,
    at,
    exactly,
    real_sessions,
    run_to,
    setup_detection,
    shadow_sessions,
    span,
    utc,
)
from ._helpers import call, entity_id, hours, local, state
from .test_notifications import ON, cleared, phone_of, v

LIVE = {**ON, "detection_mode": "live"}
SESSION_TAG = "arbeitszeit_session"
QUESTION_TAG = "arbeitszeit_frage"


def of_tag(calls, tag: str) -> list:
    """What was sent (not cleared) on one tag."""
    return [
        c
        for c in calls
        if v(c)["data"].get("tag") == tag and v(c)["message"] != "clear_notification"
    ]


def cleared_tags(calls) -> list[str]:
    return [v(c)["data"]["tag"] for c in cleared(calls)]


def refusals(calls) -> list:
    return [c for c in calls if v(c)["message"].startswith("Nicht übernommen")]


async def tap(hass, action: str) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()


def status(hass, entry) -> str:
    return state(hass, entry, "status").state


async def working(hass, freezer, options=LIVE):
    """Live mode, at the desk from 08:00: the session has started at 08:02."""
    entry = await setup_detection(hass, freezer, options=options)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    return entry


async def asked(hass, freezer, options=LIVE):
    """Left the desk at 09:00; the question came at 09:05."""
    entry = await working(hass, freezer, options)
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:06")
    return entry


def action_ids(call) -> list[tuple[str, str]]:
    return [(a["action"], a["title"]) for a in v(call)["data"]["actions"]]


# -- a live session is a real session --


async def test_a_detected_session_is_real_and_is_not_reviewed(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    reviews = async_capture_events(hass, "arbeitszeit_shadow_review")
    await working(hass, freezer)
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("12:00"))
    assert session["source"] == "detected"
    assert shadow_sessions(hass_storage) == []
    assert reviews == []
    assert [c for c in phone if v(c)["message"].startswith("Erkannt")] == []


async def test_the_tracker_events_go_out_on_the_bus_in_live_mode(
    hass, hass_storage, freezer
):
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


async def test_the_status_follows_the_tracker_in_live_mode(hass, hass_storage, freezer):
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


# -- the ongoing notification --


async def test_the_start_sends_the_ongoing_session_notification(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    assert v(note)["title"] == "Arbeitszeit"
    assert v(note)["persons"] == ["person.test_user"]
    assert "08:02" in v(note)["message"]
    data = v(note)["data"]
    assert data["tag"] == SESSION_TAG
    assert data["sticky"] is True
    assert data["persistent"] is True
    assert data["chronometer"] is True
    assert data["when"] == int(local("2026-12-07 08:02").timestamp())
    assert data["channel"] == "Arbeitszeit"
    assert data["importance"] == "low"


async def test_the_session_notification_offers_stop_and_stimmt_nicht(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    assert action_ids(note) == [
        ("ARBEITSZEIT_STOP", "Stoppen"),
        ("ARBEITSZEIT_DISCARD", "Stimmt nicht"),
    ]


async def test_leaving_the_desk_updates_the_session_notification_not_its_timer(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)

    last = of_tag(phone, SESSION_TAG)[-1]
    assert "Weg seit 09:00" in v(last)["message"]
    assert v(last)["data"]["when"] == int(local("2026-12-07 08:02").timestamp())
    assert v(last)["data"]["sticky"] is True


async def test_coming_back_updates_the_session_notification_again(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await tap(hass, "ARBEITSZEIT_CONTINUE")

    last = of_tag(phone, SESSION_TAG)[-1]
    assert "Weg seit" not in v(last)["message"]
    assert "08:02" in v(last)["message"]


# -- the question --


async def test_leaving_the_desk_asks_with_the_three_actions(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)

    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    assert v(question)["data"]["channel"] == "Arbeitszeit"
    assert action_ids(question) == [
        ("ARBEITSZEIT_STOP_LEFT", "Als ich gegangen bin (09:00)"),
        ("ARBEITSZEIT_STOP_NOW", "Jetzt"),
        ("ARBEITSZEIT_CONTINUE", "Weiterarbeiten"),
    ]
    assert "09:00" in v(question)["message"]


async def test_nothing_is_asked_while_the_desk_is_left_only_briefly(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "09:00", presence="off")
    await at(hass, freezer, "09:03", presence="on")
    await run_to(hass, freezer, "09:30")

    assert of_tag(phone, QUESTION_TAG) == []


async def test_als_ich_gegangen_bin_closes_the_session_at_the_time_of_leaving(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    await run_to(hass, freezer, "09:20")

    await tap(hass, "ARBEITSZEIT_STOP_LEFT")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("09:00"))
    assert status(hass, entry) == "inaktiv"
    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_jetzt_closes_the_session_now(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await run_to(hass, freezer, "09:20")

    await tap(hass, "ARBEITSZEIT_STOP_NOW")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("09:20"))
    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_weiterarbeiten_keeps_the_session_and_takes_the_question_away(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)

    await tap(hass, "ARBEITSZEIT_CONTINUE")
    await run_to(hass, freezer, "11:00")  # beyond the hour: no stop any more

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert session["end"] is None
    assert status(hass, entry) == "arbeitet"
    assert cleared_tags(phone) == [QUESTION_TAG]
    assert exactly(of_tag(phone, QUESTION_TAG), 1)


async def test_an_unanswered_question_closes_at_leaving_and_clears_both_tags(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)

    await run_to(hass, freezer, "10:10")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("09:00"))
    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_coming_back_to_the_desk_takes_the_stop_question_away(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, "09:20", presence="on")
    await run_to(hass, freezer, "09:30")

    assert QUESTION_TAG not in cleared_tags(phone)  # replaced by the break question
    last = of_tag(phone, QUESTION_TAG)[-1]
    assert "Pause" in v(last)["message"]


# -- the break question --


async def break_asked(hass, freezer):
    """Away 09:00–09:20, back: „Pause 09:00–09:20 (20 min) abziehen?“."""
    entry = await asked(hass, freezer)
    await at(hass, freezer, "09:20", presence="on")
    await run_to(hass, freezer, "09:30")
    return entry


async def test_the_break_question_replaces_the_stop_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)

    _stop_question, break_question = exactly(of_tag(phone, QUESTION_TAG), 2)
    assert "Pause 09:00–09:20 (20 min) abziehen?" in v(break_question)["message"]
    (session,) = exactly(real_sessions(hass_storage), 1)
    (brk,) = session["breaks"]
    assert action_ids(break_question) == [
        (f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}", "Ja, abziehen"),
        (f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}", "Nein, war Arbeit"),
    ]
    assert brk["status"] == "pending"


async def test_ja_abziehen_deducts_the_break_and_clears_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]

    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}")

    (session,) = real_sessions(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["deducted"]
    assert cleared_tags(phone) == [QUESTION_TAG]
    assert session["end"] is None  # the session itself runs on


async def test_nein_war_arbeit_keeps_the_break_as_work(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]

    await tap(hass, f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}")

    (session,) = real_sessions(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["kept"]
    assert cleared_tags(phone) == [QUESTION_TAG]


async def test_answering_in_the_panel_clears_the_break_question_too(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await break_asked(hass, freezer)
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]

    assert entry.runtime_data.engine.answer_break(brk["id"], True)
    await hass.async_block_till_done()

    assert cleared_tags(phone) == [QUESTION_TAG]


async def test_an_unanswered_break_question_outlives_the_session(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)

    await call(hass, "stop")

    assert cleared_tags(phone) == [SESSION_TAG]  # the break is still to be answered
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]
    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}")
    (session,) = real_sessions(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["deducted"]
    assert QUESTION_TAG in cleared_tags(phone)


# -- „Stimmt nicht“ and refusals --


async def test_stimmt_nicht_discards_the_session_and_clears(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    discarded = async_capture_events(hass, "arbeitszeit_discarded")
    entry = await working(hass, freezer)

    await tap(hass, "ARBEITSZEIT_DISCARD")

    assert real_sessions(hass_storage) == []
    assert len(discarded) == 1
    assert status(hass, entry) == "inaktiv"
    assert SESSION_TAG in cleared_tags(phone)
    log = hass_storage["arbeitszeit.data"]["data"]["detection_log"]
    assert "false_positive" in [e["verdict"] for e in log]


async def test_after_stimmt_nicht_the_session_does_not_restart_at_once(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await tap(hass, "ARBEITSZEIT_DISCARD")

    await run_to(hass, freezer, "08:30")  # still at the desk, start_ok holds

    assert real_sessions(hass_storage) == []


async def test_stoppen_on_the_session_notification_stops_now(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await tap(hass, "ARBEITSZEIT_STOP")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))
    assert SESSION_TAG in cleared_tags(phone)


async def test_a_late_answer_is_refused_with_a_reason(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await run_to(hass, freezer, "10:10")  # closed by itself at 09:00
    before = real_sessions(hass_storage)

    await tap(hass, "ARBEITSZEIT_STOP_NOW")

    assert real_sessions(hass_storage) == before  # never moves a closed session
    (refusal,) = exactly(refusals(phone), 1)
    assert v(refusal)["message"].startswith("Nicht übernommen: ")
    assert len(v(refusal)["message"]) > len("Nicht übernommen: ")
    assert v(refusal)["data"]["channel"] == "Arbeitszeit"


async def test_an_answer_to_a_question_that_is_not_asked_is_refused(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)

    await tap(hass, "ARBEITSZEIT_STOP_LEFT")  # nothing was asked

    assert status(hass, entry) == "arbeitet"
    exactly(refusals(phone), 1)


async def test_an_unknown_break_answer_is_refused(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)

    await tap(hass, "ARBEITSZEIT_BREAK_DEDUCT_nosuchbreak")

    exactly(refusals(phone), 1)


async def test_a_tap_with_an_action_of_another_app_is_none_of_our_business(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    before = len(phone)

    await tap(hass, "SOMETHING_ELSE")

    assert len(phone) == before


# -- every way a question is settled clears it --


async def test_the_stop_service_clears_both_tags(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)

    await call(hass, "stop")

    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_the_button_clears_both_tags(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entity_id(entry, hass, "button", "stop_now")},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_the_discard_service_clears_both_tags(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)

    await call(hass, "discard_current")

    assert real_sessions(hass_storage) == []
    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_a_pc_taking_over_clears_both_tags(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)

    await at(hass, freezer, "09:30", power="400.0")
    await run_to(hass, freezer, "09:40")

    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]


async def test_a_clear_is_sent_once_per_tag(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)
    await call(hass, "stop")
    await run_to(hass, freezer, "10:00")

    assert cleared_tags(phone) == [SESSION_TAG]


# -- the manual services go through the tracker --


async def test_the_start_service_starts_a_tracked_session(hass, hass_storage, freezer):
    started = async_capture_events(hass, "arbeitszeit_started")
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)

    result = await call(hass, "start")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert result["session_id"] == session["id"]
    assert session["source"] == "manual"
    assert session["start"] == utc("08:00")
    assert len(started) == 1
    assert status(hass, entry) == "arbeitet"
    exactly(of_tag(phone, SESSION_TAG), 1)


async def test_a_manually_started_session_follows_the_automatic_stops(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)
    await call(hass, "start")  # nobody is at the desk

    await run_to(hass, freezer, "08:07")

    assert status(hass, entry) == "nachfrage"
    exactly(of_tag(phone, QUESTION_TAG), 1)


async def test_the_start_service_with_a_time_in_the_past(hass, hass_storage, freezer):
    await setup_detection(hass, freezer, now="2026-12-07 09:00", options=LIVE)

    await call(hass, "start", start_time="2026-12-07 08:15:00")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert session["start"] == utc("08:15")


async def test_a_second_start_is_refused_as_before(hass, hass_storage, freezer):
    await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)
    await call(hass, "start")

    with pytest.raises(ServiceValidationError):
        await call(hass, "start")
    exactly(real_sessions(hass_storage), 1)


async def test_the_stop_service_stops_through_the_tracker(hass, hass_storage, freezer):
    stopped = async_capture_events(hass, "arbeitszeit_stopped")
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await call(hass, "stop")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))
    assert [e.data["reason"] for e in stopped] == ["manual"]
    assert status(hass, entry) == "inaktiv"


async def test_the_stop_service_with_an_end_time(hass, hass_storage, freezer):
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await call(hass, "stop", end_time="2026-12-07 08:20:00")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:20"))


async def test_a_stop_without_a_session_is_refused_as_before(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options=LIVE)

    with pytest.raises(ServiceValidationError):
        await call(hass, "stop")


async def test_a_manual_stop_is_not_overwritten_by_a_later_tracker_close(
    hass, hass_storage, freezer
):
    """The bug this PR closes: the tracker used to close what the service had closed."""
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    await call(hass, "stop")

    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "11:00")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))


async def test_after_a_manual_stop_at_the_desk_nothing_restarts_until_start_ok_fell(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    await call(hass, "stop")

    await run_to(hass, freezer, "08:45")  # still sitting there
    exactly(real_sessions(hass_storage), 1)

    await at(hass, freezer, "08:46", presence="off")  # known: not at the desk
    await at(hass, freezer, "08:50", presence="on")
    await run_to(hass, freezer, "08:55")

    first, second = exactly(real_sessions(hass_storage), 2)
    assert span(first) == (utc("08:02"), utc("08:30"))
    assert second["start"] == utc("08:50")


async def test_an_unknown_reading_does_not_clear_the_rearm(hass, hass_storage, freezer):
    await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    await call(hass, "stop")

    await at(hass, freezer, "08:40", presence="unavailable")  # unknown, not „away“
    await at(hass, freezer, "08:45", presence="on")
    await run_to(hass, freezer, "09:00")

    exactly(real_sessions(hass_storage), 1)


async def test_the_discard_service_discards_through_the_tracker(
    hass, hass_storage, freezer
):
    discarded = async_capture_events(hass, "arbeitszeit_discarded")
    entry = await working(hass, freezer)

    await call(hass, "discard_current")

    assert real_sessions(hass_storage) == []
    assert len(discarded) == 1
    assert status(hass, entry) == "inaktiv"
    await run_to(hass, freezer, "08:30")
    assert real_sessions(hass_storage) == []  # re-arm: still sitting there


async def test_deleting_the_running_session_leaves_the_tracker_idle(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    (session,) = real_sessions(hass_storage)

    await call(hass, "delete_session", session_id=session["id"])

    assert real_sessions(hass_storage) == []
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


# -- notifications off / shadow --


async def test_without_notifications_live_mode_still_tracks(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    options = {**LIVE, "notifications": False}
    await asked(hass, freezer, options)
    await run_to(hass, freezer, "10:10")

    assert phone == []
    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("09:00"))


async def test_without_a_script_live_mode_still_tracks(hass, hass_storage, freezer):
    await asked(hass, freezer, {"detection_mode": "live"})
    await run_to(hass, freezer, "10:10")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("09:00"))


async def test_shadow_mode_sends_no_live_notifications_to_the_phone(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer, ON)
    await run_to(hass, freezer, "10:10")

    assert of_tag(phone, SESSION_TAG) == []
    assert of_tag(phone, QUESTION_TAG) == []
    assert real_sessions(hass_storage) == []
    exactly(shadow_sessions(hass_storage), 1)


async def test_taps_of_the_live_questions_do_nothing_to_a_shadow_session(
    hass, hass_storage, freezer
):
    await working(hass, freezer, ON)

    await tap(hass, "ARBEITSZEIT_DISCARD")

    (shadow,) = exactly(shadow_sessions(hass_storage), 1)
    assert shadow["end"] is None
    assert shadow["id"]


# -- restart --


async def test_a_restart_during_a_session_shows_the_notification_again_once(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    phone.clear()

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    assert v(note)["data"]["when"] == int(local("2026-12-07 08:02").timestamp())
    exactly(real_sessions(hass_storage), 1)


async def test_a_question_settled_during_the_downtime_is_taken_away_at_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    freezer.move_to(local("2026-12-07 10:10"))  # the hour ran out while HA was down

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    (session,) = exactly(real_sessions(hass_storage), 1)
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


# -- switching the mode while a session runs --


async def switch_mode(hass, entry, mode: str) -> None:
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "detection_mode": mode}
    )
    await hass.async_block_till_done()


async def test_shadow_to_live_keeps_the_running_detected_session_as_live(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer, ON)
    (shadow,) = exactly(shadow_sessions(hass_storage), 1)
    assert real_sessions(hass_storage) == []

    await switch_mode(hass, entry, "live")
    await run_to(hass, freezer, "09:00")

    (session,) = exactly(real_sessions(hass_storage), 1)  # moved, not copied
    assert session["start"] == utc("08:02")
    assert session["id"] == shadow["id"]
    assert session["end"] is None
    assert [s for s in shadow_sessions(hass_storage) if s["id"] == session["id"]] == []
    assert status(hass, entry) == "arbeitet"
    assert v(of_tag(phone, SESSION_TAG)[-1])["data"]["when"] == int(
        local("2026-12-07 08:02").timestamp()
    )

    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")
    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("12:00"))
    assert [c for c in phone if v(c)["message"].startswith("Erkannt")] == []


async def test_a_manual_session_of_shadow_mode_is_adopted_when_going_live(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=ON)
    await call(hass, "start")  # shadow mode: a plain real session
    await switch_mode(hass, entry, "live")
    await at(hass, freezer, "08:01", presence="on", power="160.0")
    await run_to(hass, freezer, "08:30")  # detection would start one at 08:03

    exactly(real_sessions(hass_storage), 1)
    assert status(hass, entry) == "arbeitet"
    await call(hass, "stop")
    (session,) = exactly(real_sessions(hass_storage), 1)
    assert session["end"] == utc("08:30")


async def test_live_to_shadow_closes_nothing(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    stopped = async_capture_events(hass, "arbeitszeit_stopped")

    await switch_mode(hass, entry, "shadow")
    await run_to(hass, freezer, "09:00")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert session["end"] is None
    assert stopped == []
    assert status(hass, entry) == "arbeitet"
    assert shadow_sessions(hass_storage) == []

    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")
    (session,) = exactly(real_sessions(hass_storage), 1)  # ends once, as a real one
    assert span(session) == (utc("08:02"), utc("12:00"))
    assert shadow_sessions(hass_storage) == []  # and is not reviewed
    assert [c for c in phone if v(c)["message"].startswith("Erkannt")] == []

    await at(hass, freezer, "14:00", presence="on")
    await run_to(hass, freezer, "14:10")
    (new,) = exactly(shadow_sessions(hass_storage), 1)  # new detections: shadow
    assert new["start"] == utc("14:00")
    exactly(real_sessions(hass_storage), 1)


async def test_live_to_shadow_the_running_session_can_still_be_stopped_by_hand(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await switch_mode(hass, entry, "shadow")
    await run_to(hass, freezer, "08:30")

    await call(hass, "stop")
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "11:30")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))


async def test_a_pending_break_of_a_live_session_can_be_answered_after_going_shadow(
    hass, hass_storage, freezer
):
    entry = await break_asked(hass, freezer)
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]

    await switch_mode(hass, entry, "shadow")
    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}")

    (session,) = real_sessions(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["deducted"]


# -- review of 401d55d: B1, B2, S1 and the nits --


async def test_a_manual_and_a_detected_session_going_live_leave_exactly_one(
    hass, hass_storage, freezer
):
    """B1: the manual session wins; the detection it covers is dropped, unreviewed."""
    phone = phone_of(hass)
    entry = await working(hass, freezer, ON)  # detected (shadow) from 08:02
    await run_to(hass, freezer, "08:30")
    await call(hass, "start")  # a real manual session, 08:30
    assert len(real_sessions(hass_storage)) == 1

    await switch_mode(hass, entry, "live")
    await run_to(hass, freezer, "09:00")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert session["source"] == "manual"
    assert session["start"] == utc("08:30")
    assert session["end"] is None
    assert [s for s in shadow_sessions(hass_storage) if s["end"] is None] == []
    assert hours(hass, entry, "today") == pytest.approx(0.5)  # counted once
    assert status(hass, entry) == "arbeitet"
    assert [c for c in phone if v(c)["message"].startswith("Erkannt")] == []

    await call(hass, "stop")  # the tracker runs the manual one
    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:30"), utc("09:00"))


async def test_the_dropped_detection_is_not_reviewed_or_counted(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer, ON)
    await run_to(hass, freezer, "08:30")
    await call(hass, "start")
    await switch_mode(hass, entry, "live")
    await entry.runtime_data.async_flush()

    assert entry.runtime_data.open_reviews() == []
    assert [s for s in shadow_sessions(hass_storage) if s["end"] is None] == []


async def stop_question_over_old_break(hass, freezer, options=LIVE):
    """Break 09:00-09:20 unanswered; away again from 11:00, asked at 11:05."""
    entry = await break_asked(hass, freezer)
    await at(hass, freezer, "11:00", presence="off")
    await run_to(hass, freezer, "11:06")
    return entry


def last_question(phone):
    return v(of_tag(phone, QUESTION_TAG)[-1])


@pytest.mark.parametrize(
    "settle",
    ["auto", "STOP_NOW", "STOP_LEFT", "CONTINUE", "service", "pc"],
)
async def test_a_settled_stop_question_gives_the_phone_back_the_pending_break(
    hass, hass_storage, freezer, settle
):
    """B2: no stale „Arbeitszeit beenden?“; the older break is asked again."""
    phone = phone_of(hass)
    await stop_question_over_old_break(hass, freezer)
    assert "beenden" in last_question(phone)["message"]

    if settle == "auto":
        await run_to(hass, freezer, "12:10")
    elif settle == "service":
        await call(hass, "stop")
    elif settle == "pc":
        await at(hass, freezer, "11:10", power="400.0")
        await run_to(hass, freezer, "11:20")
    else:
        await tap(hass, f"ARBEITSZEIT_{settle}")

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
    await run_to(hass, freezer, "12:10")  # auto-stop at 11:00
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]

    await tap(hass, f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}")

    assert cleared_tags(phone).count(QUESTION_TAG) == 1


async def test_the_oldest_pending_break_is_asked_first(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await break_asked(hass, freezer)  # 09:00-09:20 pending
    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")
    await at(hass, freezer, "10:15", presence="on")
    await run_to(hass, freezer, "10:30")  # 10:00-10:15 pending, shown now
    assert "Pause 10:00" in last_question(phone)["message"]
    await at(hass, freezer, "11:00", presence="off")
    await run_to(hass, freezer, "11:06")

    await tap(hass, "ARBEITSZEIT_STOP_NOW")

    assert "Pause 09:00–09:20" in last_question(phone)["message"]
    (session,) = real_sessions(hass_storage)
    oldest = next(b for b in session["breaks"] if b["start"] == utc("09:00"))
    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{oldest['id']}")
    assert "Pause 10:00–10:15" in last_question(phone)["message"]


async def test_the_stop_question_is_still_cleared_when_no_break_is_pending(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)

    await tap(hass, "ARBEITSZEIT_STOP_NOW")

    assert QUESTION_TAG in cleared_tags(phone)


async def test_after_going_shadow_a_kept_session_still_asks_and_emits(
    hass, hass_storage, freezer
):
    """S1: the question and the bus events of a session kept as real."""
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    await switch_mode(hass, entry, "shadow")
    left = async_capture_events(hass, "arbeitszeit_left_desk")

    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:06")

    assert len(left) == 1
    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    assert "09:00" in v(question)["message"]


async def test_after_going_shadow_a_kept_session_asks_its_break_question(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await switch_mode(hass, entry, "shadow")
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:06")
    await at(hass, freezer, "09:20", presence="on")
    await run_to(hass, freezer, "09:30")

    (session,) = real_sessions(hass_storage)
    assert [b["status"] for b in session["breaks"]] == ["pending"]  # not auto-kept


async def test_after_going_shadow_a_discard_still_reaches_the_bus(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await switch_mode(hass, entry, "shadow")
    discarded = async_capture_events(hass, "arbeitszeit_discarded")

    await call(hass, "discard_current")

    assert len(discarded) == 1


async def test_after_going_shadow_a_late_break_answer_reaches_the_bus(
    hass, hass_storage, freezer
):
    entry = await break_asked(hass, freezer)
    await call(hass, "stop")
    await switch_mode(hass, entry, "shadow")
    answered = async_capture_events(hass, "arbeitszeit_break_answered")
    (session,) = real_sessions(hass_storage)
    (brk,) = session["breaks"]

    await tap(hass, f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}")

    assert [e.data["status"] for e in answered] == ["deducted"]


async def test_going_live_while_the_question_is_due_asks_it(
    hass, hass_storage, freezer
):
    """N2: the stop question was never sent in shadow mode."""
    phone = phone_of(hass)
    entry = await asked(hass, freezer, ON)
    assert of_tag(phone, QUESTION_TAG) == []

    await switch_mode(hass, entry, "live")

    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    assert "09:00" in v(question)["message"]
    assert ("ARBEITSZEIT_STOP_LEFT", "Als ich gegangen bin (09:00)") in action_ids(
        question
    )


async def test_a_restart_while_asking_does_not_ask_again(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    phone.clear()

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert of_tag(phone, QUESTION_TAG) == []


@pytest.mark.parametrize("service", ["stop", "discard_current", "start"])
async def test_a_failed_save_of_a_live_service_changes_nothing(
    hass, hass_storage, freezer, service
):
    """N3: like the direct path, a failed save rolls the change back."""
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    if service == "start":
        await call(hass, "stop")
    before = [dict(s) for s in real_sessions(hass_storage)]

    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError) as err,
    ):
        await call(hass, service)

    assert err.value.translation_key == "save_failed"
    sessions = entry.runtime_data.data.sessions
    if service == "start":
        assert [s.end is not None for s in sessions] == [True]  # no new session
        assert status(hass, entry) == "inaktiv"
    else:
        assert [s.end for s in sessions] == [None]  # still running
        assert status(hass, entry) == "arbeitet"
    assert real_sessions(hass_storage) == before or service == "start"


async def test_after_a_failed_stop_the_same_stop_works(hass, hass_storage, freezer):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError),
    ):
        await call(hass, "stop")

    await call(hass, "stop")

    (session,) = exactly(real_sessions(hass_storage), 1)
    assert span(session) == (utc("08:02"), utc("08:30"))
    assert status(hass, entry) == "inaktiv"


def false_positives(hass_storage) -> list:
    log = hass_storage["arbeitszeit.data"]["data"]["detection_log"]
    return [e for e in log if e["verdict"] == "false_positive"]


@pytest.mark.parametrize("how", ["discard_current", "delete_session"])
async def test_deleting_a_manual_session_is_no_false_positive(
    hass, hass_storage, freezer, how
):
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)
    session_id = (await call(hass, "start"))["session_id"]
    args = {"session_id": session_id} if how == "delete_session" else {}

    await call(hass, how, **args)
    await entry.runtime_data.async_flush()

    assert real_sessions(hass_storage) == []
    assert false_positives(hass_storage) == []


async def test_stimmt_nicht_on_a_manual_session_is_no_false_positive(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, now="2026-12-07 08:00", options=LIVE)
    await call(hass, "start")

    await tap(hass, "ARBEITSZEIT_DISCARD")
    await entry.runtime_data.async_flush()

    assert real_sessions(hass_storage) == []
    assert false_positives(hass_storage) == []
