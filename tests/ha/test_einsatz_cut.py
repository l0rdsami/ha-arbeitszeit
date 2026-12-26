import pytest
from homeassistant.exceptions import ServiceValidationError

from ._detect import at, exactly, run_to, setup_detection, span, utc
from ._helpers import call
from ._store_data import stored
from .test_einsatz_runtime import LIVE, calls_of, working
from .test_live_mode import QUESTION_TAG, cleared_tags, of_tag, press
from .test_notifications import phone_of, v

D = "2026-12-07"


def works(hass_storage) -> list[dict]:
    return calls_of(stored(hass_storage), "work")


@pytest.mark.parametrize(("new_start", "cut"), [("09:50", "09:50"), ("10:01", "10:01")])
async def test_an_edited_einsatz_start_is_where_the_work_is_cut(
    hass, hass_storage, freezer, new_start, cut
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:02")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    await call(
        hass, "edit_session", session_id=einsatz["id"], start=f"{D} {new_start}:00"
    )

    await at(hass, freezer, "10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "10:30")

    (work,) = works(hass_storage)
    assert span(work) == (utc("08:02"), utc(cut))
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    assert (einsatz["start"], einsatz["confirmed"]) == (utc(new_start), True)


async def test_the_work_is_cut_at_the_alarm_when_the_start_was_not_edited(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "10:30")

    (work,) = works(hass_storage)
    assert span(work) == (utc("08:02"), utc("10:00"))


async def test_a_note_edit_keeps_the_cut_at_the_alarm(hass, hass_storage, freezer):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:01")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=einsatz["id"], note="Übung")

    await at(hass, freezer, "10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "10:30")

    (work,) = works(hass_storage)
    assert work["end"] == utc("10:00")


async def test_confirming_by_service_still_matches_the_alarm_time(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:01")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=einsatz["id"], start=f"{D} 09:50:00")
    await run_to(hass, freezer, "10:20")

    with pytest.raises(ServiceValidationError):
        await call(hass, "confirm_einsatz", alarm_time=f"{D}T09:50:00")
    await call(hass, "confirm_einsatz", alarm_time=f"{D}T10:00:00")

    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    assert (einsatz["start"], einsatz["confirmed"]) == (utc("09:50"), True)


async def break_then_alarm(hass, freezer, alarm: str, stop: bool):
    entry = await setup_detection(hass, freezer, options=LIVE)
    steps = {
        "08:00:00": {"presence": "on", "power": "160.0"},
        "08:21:00": {"presence": "off"},
        "08:26:30": {"presence": "on"},
        "08:29:00": {},
    }
    steps[alarm] = {**steps.get(alarm, {}), "einsatz_alarm": "on"}
    for when, states in sorted(steps.items()):
        await at(hass, freezer, f"{D} {when}", **states)
    await run_to(hass, freezer, f"{D} 08:29:10")
    if stop:
        await call(hass, "stop")
    await at(hass, freezer, f"{D} 08:29:30", person="not_home", presence="off")
    await run_to(hass, freezer, "08:45")
    return entry


def questions(phone) -> list[str]:
    return [
        m
        for c in of_tag(phone, QUESTION_TAG)
        if (m := v(c)["message"]).startswith("Pause")
    ]


@pytest.mark.parametrize("stop", [True, False])
async def test_the_break_question_shows_the_clipped_times(
    hass, hass_storage, freezer, stop
):
    phone = phone_of(hass)
    entry = await break_then_alarm(hass, freezer, "08:23:00", stop)

    (work,) = works(hass_storage)
    (brk,) = work["breaks"]
    assert work["end"] == utc("08:23")
    assert (brk["start"], brk["end"], brk["status"]) == (
        utc("08:21"),
        utc("08:23"),
        "pending",
    )
    assert questions(phone) == [
        "Pause 08:21–08:26 (6 min) abziehen?",
        "Pause 08:21–08:23 (2 min) abziehen?",
    ]
    actions = [
        a["action"] for a in v(of_tag(phone, QUESTION_TAG)[-1])["data"]["actions"]
    ]
    assert actions == [
        f"ARBEITSZEIT_BREAK_DEDUCT_{brk['id']}",
        f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}",
    ]
    assert entry.runtime_data.engine.snapshot.pending_breaks == (brk["id"],)
    assert entry.runtime_data.engine.snapshot.break_sessions == {brk["id"]: work["id"]}
    assert QUESTION_TAG not in cleared_tags(phone)


@pytest.mark.parametrize("stop", [True, False])
async def test_a_break_after_the_alarm_is_dropped_and_its_question_cleared(
    hass, hass_storage, freezer, stop
):
    phone = phone_of(hass)
    entry = await break_then_alarm(hass, freezer, "08:20:30", stop)

    (work,) = works(hass_storage)
    assert (work["end"], work["breaks"]) == (utc(f"{D} 08:20:30"), [])
    snapshot = entry.runtime_data.engine.snapshot
    assert (snapshot.pending_breaks, snapshot.break_sessions) == ((), {})
    assert cleared_tags(phone).count(QUESTION_TAG) == 1
    exactly(questions(phone), 1)


@pytest.mark.parametrize("answer", ["KEEP", "DEDUCT"])
async def test_an_answered_break_of_open_work_is_clipped_with_its_status(
    hass, hass_storage, freezer, answer
):
    phone_of(hass)
    entry = await setup_detection(hass, freezer, options=LIVE)
    for when, states in (
        ("08:00:00", {"presence": "on", "power": "160.0"}),
        ("08:21:00", {"presence": "off"}),
        ("08:23:00", {"einsatz_alarm": "on"}),
        ("08:26:30", {"presence": "on"}),
    ):
        await at(hass, freezer, f"{D} {when}", **states)
    await run_to(hass, freezer, f"{D} 08:29:10")
    (brk,) = works(hass_storage)[0]["breaks"]
    await press(hass, f"BREAK_{answer}_{brk['id']}")
    await at(hass, freezer, f"{D} 08:29:30", person="not_home", presence="off")
    await run_to(hass, freezer, "08:45")

    (work,) = works(hass_storage)
    (clipped,) = work["breaks"]
    assert work["end"] == utc("08:23")
    assert (clipped["start"], clipped["end"], clipped["status"]) == (
        utc("08:21"),
        utc("08:23"),
        {"KEEP": "kept", "DEDUCT": "deducted"}[answer],
    )
    assert entry.runtime_data.engine.snapshot.pending_breaks == ()
