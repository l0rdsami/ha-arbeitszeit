import pytest

from ._detect import at, exactly, run_to, setup_detection, span, utc
from ._helpers import call, local
from ._store_data import stored
from .test_detection_restart import restart
from .test_einsatz_runtime import CHECK, LIVE, TAG, asked_after_restart, calls_of
from .test_live_mode import (
    QUESTION_TAG,
    SESSION_TAG,
    asked,
    break_asked,
    button,
    cleared_tags,
    of_tag,
    press,
    refusals,
    tap,
    working,
)
from .test_notifications import phone_of, v

D = "2026-12-07"


def open_sessions(hass_storage) -> list[dict]:
    return [s for s in stored(hass_storage) if s["end"] is None]


async def second_session(hass, freezer, when: str = "09:00") -> str:
    await run_to(hass, freezer, "08:30")
    await call(hass, "stop")
    await run_to(hass, freezer, when)
    return (await call(hass, "start"))["session_id"]


@pytest.mark.parametrize("name", ["STOP", "DISCARD"])
async def test_a_late_tap_of_the_old_session_leaves_the_next_session_alone(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    await working(hass, freezer)
    late = button(phone, name)
    second = await second_session(hass, freezer)
    before = stored(hass_storage)

    await tap(hass, late)

    assert stored(hass_storage) == before
    assert [s["id"] for s in open_sessions(hass_storage)] == [second]
    exactly(refusals(phone), 1)


async def test_a_late_stimmt_nicht_of_a_detected_session_leaves_a_detected_one(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    late = button(phone, "DISCARD")
    await run_to(hass, freezer, "08:30")
    await call(hass, "stop")
    await at(hass, freezer, "09:00", presence="off")
    await at(hass, freezer, "09:30", presence="on", power="160.0")
    await run_to(hass, freezer, "09:40")
    (running,) = open_sessions(hass_storage)
    assert running["source"] == "detected"

    await tap(hass, late)

    assert [s["id"] for s in open_sessions(hass_storage)] == [running["id"]]
    assert entry.runtime_data.engine.snapshot.open_session_id == running["id"]
    exactly(refusals(phone), 1)


@pytest.mark.parametrize("name", ["STOP", "DISCARD"])
async def test_the_session_buttons_work_in_time_and_after_a_restart(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    old = button(phone, name)
    await restart(hass, entry, freezer, "08:30")

    await tap(hass, old)

    assert refusals(phone) == []
    if name == "STOP":
        assert [span(s) for s in stored(hass_storage)] == [(utc("08:02"), utc("08:30"))]
    else:
        assert stored(hass_storage) == []


@pytest.mark.parametrize("name", ["STOP", "DISCARD"])
async def test_a_late_session_tap_after_a_restart_changes_nothing(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    late = button(phone, name)
    second = await second_session(hass, freezer)
    await restart(hass, entry, freezer, "09:10")
    before = stored(hass_storage)

    await tap(hass, late)

    assert stored(hass_storage) == before
    assert [s["id"] for s in open_sessions(hass_storage)] == [second]
    exactly(refusals(phone), 1)


@pytest.mark.parametrize("name", ["STOP", "DISCARD"])
async def test_the_session_buttons_work_across_midnight(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, f"{D} 22:50", options=LIVE)
    await at(hass, freezer, f"{D} 23:00", presence="on", power="160.0")
    await run_to(hass, freezer, f"{D} 23:05")
    old = button(phone, name)
    await run_to(hass, freezer, "2026-12-08 00:30")

    await tap(hass, old)

    assert refusals(phone) == []
    if name == "STOP":
        assert [span(s) for s in stored(hass_storage)] == [
            (utc(f"{D} 23:02"), utc("2026-12-08 00:30"))
        ]
    else:
        assert stored(hass_storage) == []


@pytest.mark.parametrize("name", ["STOP_LEFT", "STOP_NOW", "CONTINUE"])
async def test_a_late_answer_of_an_earlier_absence_does_not_answer_the_later_question(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    late = button(phone, name)
    await press(hass, "CONTINUE")
    await at(hass, freezer, "09:40", presence="on")
    await run_to(hass, freezer, "09:43")
    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")
    asked_again = len(of_tag(phone, QUESTION_TAG))
    before = stored(hass_storage)

    await tap(hass, late)

    assert stored(hass_storage) == before
    assert entry.runtime_data.engine.snapshot.state.value == "asking"
    exactly(refusals(phone), 1)

    await press(hass, "STOP_LEFT")
    assert [span(s) for s in stored(hass_storage)] == [(utc("08:02"), utc("10:00"))]
    assert len(of_tag(phone, QUESTION_TAG)) == asked_again


async def test_a_late_answer_after_the_session_ended_changes_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    late = button(phone, "STOP_NOW")
    await run_to(hass, freezer, "10:10")
    await call(hass, "start", start_time=f"{D}T10:00:00")
    before = stored(hass_storage)

    await tap(hass, late)

    assert stored(hass_storage) == before
    exactly(refusals(phone), 1)


@pytest.mark.parametrize("name", ["STOP_LEFT", "STOP_NOW", "CONTINUE"])
async def test_the_stop_question_answers_in_time_and_after_a_restart(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    old = button(phone, name)
    await restart(hass, entry, freezer, "09:20", presence="off")

    await tap(hass, old)

    assert refusals(phone) == []
    (session,) = stored(hass_storage)
    ends = {"STOP_LEFT": utc("09:00"), "STOP_NOW": utc("09:20"), "CONTINUE": None}
    assert session["end"] == ends[name]


async def test_a_late_answer_after_a_restart_in_a_later_absence_changes_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    late = button(phone, "STOP_NOW")
    await press(hass, "CONTINUE")
    await at(hass, freezer, "09:40", presence="on")
    await run_to(hass, freezer, "09:43")
    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")
    await restart(hass, entry, freezer, "10:10", presence="off")
    before = stored(hass_storage)

    await tap(hass, late)

    assert stored(hass_storage) == before
    exactly(refusals(phone), 1)


@pytest.mark.parametrize("name", ["STOP_LEFT", "STOP_NOW", "CONTINUE"])
async def test_the_stop_question_answers_across_midnight(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, f"{D} 22:50", options=LIVE)
    await at(hass, freezer, f"{D} 23:00", presence="on", power="160.0")
    await run_to(hass, freezer, f"{D} 23:05")
    await at(hass, freezer, f"{D} 23:50", presence="off")
    await run_to(hass, freezer, "2026-12-08 00:00")
    old = button(phone, name)

    await tap(hass, old)

    assert refusals(phone) == []
    (session,) = stored(hass_storage)
    ends = {
        "STOP_LEFT": utc(f"{D} 23:50"),
        "STOP_NOW": utc("2026-12-08 00:00"),
        "CONTINUE": None,
    }
    assert session["end"] == ends[name]


@pytest.mark.parametrize(
    "action",
    [
        "ARBEITSZEIT_STOP",
        "ARBEITSZEIT_DISCARD",
        "ARBEITSZEIT_STOP_LEFT",
        "ARBEITSZEIT_STOP_NOW",
        "ARBEITSZEIT_CONTINUE",
        "ARBEITSZEIT_EINSATZ_ENDED",
        "ARBEITSZEIT_STOP:",
        "ARBEITSZEIT_STOP:nosuchsession",
        "ARBEITSZEIT_STOP_NOW:nosuchsession:0",
        "ARBEITSZEIT_STOP_NOW:nosuchsession",
        "ARBEITSZEIT_STOP:nosuchsession:1796630700",
    ],
)
async def test_an_old_or_unbound_action_changes_nothing_and_is_refused(
    hass, hass_storage, freezer, action
):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    before = stored(hass_storage)
    snapshot = entry.runtime_data.engine.snapshot

    await tap(hass, action)

    assert stored(hass_storage) == before
    assert entry.runtime_data.engine.snapshot == snapshot
    exactly(refusals(phone), 1)


async def test_an_unbound_einsatz_action_does_not_end_the_call(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer)

    await tap(hass, "ARBEITSZEIT_EINSATZ_ENDED")

    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    assert einsatz["end"] is None
    exactly(refusals(phone), 1)
    assert TAG not in cleared_tags(phone)


async def test_a_late_einsatz_question_does_not_end_the_next_call(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked_after_restart(hass, freezer)
    late = button(phone, "EINSATZ_ENDED")
    await at(hass, freezer, "10:50", einsatz_end="on")
    await at(hass, freezer, "10:55", einsatz_end="off", einsatz_alarm="off")
    await at(hass, freezer, "11:00", einsatz_alarm="on")
    await run_to(hass, freezer, "11:15")
    await restart(hass, entry, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:35")
    assert [v(c)["message"] for c in of_tag(phone, TAG)] == [CHECK, CHECK]
    running = [e for e in calls_of(stored(hass_storage), "einsatz") if not e["end"]]
    assert len(running) == 1

    await tap(hass, late)

    assert [e for e in calls_of(stored(hass_storage), "einsatz") if not e["end"]] == (
        running
    )
    exactly(refusals(phone), 1)

    await press(hass, "EINSATZ_ENDED")
    assert all(e["end"] for e in calls_of(stored(hass_storage), "einsatz"))


async def test_the_einsatz_button_works_in_time_and_after_another_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked_after_restart(hass, freezer)
    old = button(phone, "EINSATZ_ENDED")
    await restart(hass, entry, freezer, "10:50", einsatz_alarm="off")

    await tap(hass, old)

    assert refusals(phone) == []
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    assert einsatz["end"] == utc("10:50")


@pytest.mark.parametrize("how", ["answered", "discarded", "replaced"])
async def test_a_break_answer_that_no_longer_has_its_question_changes_nothing(
    hass, hass_storage, freezer, how
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    late = button(phone, f"BREAK_DEDUCT_{brk['id']}")
    if how == "answered":
        await tap(hass, button(phone, f"BREAK_KEEP_{brk['id']}"))
    elif how == "discarded":
        await call(hass, "discard_current")
    elif how == "replaced":
        await at(hass, freezer, "10:00", presence="off")
        await run_to(hass, freezer, "10:06")
        await at(hass, freezer, "10:15", presence="on")
        await run_to(hass, freezer, "10:30")
    before = stored(hass_storage)

    await tap(hass, late)

    assert stored(hass_storage) == before
    exactly(refusals(phone), 1)


async def test_a_break_answer_is_still_valid_after_the_session_ended(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    late = button(phone, f"BREAK_DEDUCT_{brk['id']}")
    await call(hass, "stop")

    await tap(hass, late)

    assert refusals(phone) == []
    assert [b["status"] for b in stored(hass_storage)[0]["breaks"]] == ["deducted"]


async def test_the_new_buttons_name_the_session_and_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    (running,) = stored(hass_storage)
    asked_at = int(local(f"{D} 09:05").timestamp())

    assert button(phone, "STOP") == f"ARBEITSZEIT_STOP:{running['id']}"
    assert button(phone, "DISCARD") == f"ARBEITSZEIT_DISCARD:{running['id']}"
    assert (
        button(phone, "STOP_LEFT")
        == f"ARBEITSZEIT_STOP_LEFT:{running['id']}:{asked_at}"
    )
    assert (
        button(phone, "STOP_NOW") == f"ARBEITSZEIT_STOP_NOW:{running['id']}:{asked_at}"
    )
    assert (
        button(phone, "CONTINUE") == f"ARBEITSZEIT_CONTINUE:{running['id']}:{asked_at}"
    )
    assert SESSION_TAG in {v(c)["data"].get("tag") for c in phone}
    assert QUESTION_TAG in {v(c)["data"].get("tag") for c in phone}


async def test_an_open_break_question_is_not_sent_again_by_restarts_or_a_reload(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await break_asked(hass, freezer)
    await run_to(hass, freezer, "12:00")
    await call(hass, "stop")
    sent = len(of_tag(phone, QUESTION_TAG))

    await restart(hass, entry, freezer, "20:00")
    await restart(hass, entry, freezer, "2026-12-08 07:00")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert len(of_tag(phone, QUESTION_TAG)) == sent
    (brk,) = stored(hass_storage)[0]["breaks"]
    assert brk["status"] == "pending"
