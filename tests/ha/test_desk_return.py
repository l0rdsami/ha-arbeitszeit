from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events

from ._detect import (
    DAY,
    advance,
    at,
    exactly,
    put,
    run_to,
    setup_detection,
    utc,
)
from ._helpers import call, local
from ._store_data import KEY, file_of, populated, stored
from .test_detection_restart import restart
from .test_einsatz_runtime import EINSATZ
from .test_live_mode import press
from .test_notifications import ON, phone_of


async def working_then_away(hass, freezer):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:53", presence="off")
    await run_to(hass, freezer, "11:20")
    return entry


async def test_a_sensor_flapping_every_second_counts_as_presence(
    hass, hass_storage, freezer
):
    await working_then_away(hass, freezer)
    await at(hass, freezer, "11:26", presence="off")
    for _ in range(120):
        freezer.tick(1)
        put(hass, presence="on")
        await hass.async_block_till_done()
        freezer.tick(1)
        put(hass, presence="off")
        await hass.async_block_till_done()
    await run_to(hass, freezer, "12:40")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("11:30"))
    (brk,) = exactly(done["breaks"], 1)
    assert brk["start"] == utc("10:53")
    assert brk["end"] == utc(f"{DAY} 11:26:01")


async def test_presence_that_stays_ends_the_break_at_the_return(
    hass, hass_storage, freezer
):
    entry = await working_then_away(hass, freezer)
    await at(hass, freezer, "11:26", presence="on")
    await run_to(hass, freezer, "11:30")
    assert entry.runtime_data.engine.snapshot.state.value == "working"
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("12:00"))
    (brk,) = exactly(done["breaks"], 1)
    assert (brk["start"], brk["end"]) == (utc("10:53"), utc("11:26"))


async def test_dropouts_before_leaving_change_nothing_then_absence_counts_from_start(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    for minute in range(1, 7):
        await at(hass, freezer, f"10:0{minute}", presence="off")
        freezer.tick(20)
        put(hass, presence="on")
        await hass.async_block_till_done()
    await at(hass, freezer, "10:07", presence="off")
    await run_to(hass, freezer, f"{DAY} 10:08:30", step=1)
    snap = entry.runtime_data.engine.snapshot
    assert snap.state.value == "away"
    assert snap.away_since == local("2026-12-07 10:07")

    await run_to(hass, freezer, "10:13")
    snap = entry.runtime_data.engine.snapshot
    assert snap.state.value == "asking"
    assert snap.asked_at == local("2026-12-07 10:12")


async def test_a_departure_is_decided_by_the_timer_without_a_new_reading(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, f"{DAY} 10:00:20", presence="off")
    await run_to(hass, freezer, f"{DAY} 10:01:19", step=1)
    assert entry.runtime_data.engine.snapshot.state.value == "working"
    await run_to(hass, freezer, f"{DAY} 10:01:21", step=1)
    snap = entry.runtime_data.engine.snapshot
    assert snap.state.value == "away"
    assert snap.away_since == local("2026-12-07 10:00:20")


async def test_a_dropout_that_ends_before_the_minute_leaves_no_trace_in_the_log(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    logged = len(entry.runtime_data.data.detection_log)
    await at(hass, freezer, "09:00", presence="off")
    freezer.tick(30)
    put(hass, presence="on")
    await run_to(hass, freezer, "09:05")
    assert entry.runtime_data.engine.snapshot.state.value == "working"
    assert len(entry.runtime_data.data.detection_log) == logged


async def test_a_restart_during_a_dropout_ends_nothing_and_leaves_nothing_pending(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, f"{DAY} 10:00:00", presence="off")
    await restart(hass, entry, freezer, f"{DAY} 10:00:20", presence="off")
    await run_to(hass, freezer, f"{DAY} 10:00:50", step=1)
    assert entry.runtime_data.engine.snapshot.state.value == "working"
    await run_to(hass, freezer, f"{DAY} 10:01:10", step=1)
    snap = entry.runtime_data.engine.snapshot
    assert snap.state.value == "away"
    assert snap.away_since == local("2026-12-07 10:00")
    await at(hass, freezer, "10:03", presence="on")
    await run_to(hass, freezer, "10:06")
    assert entry.runtime_data.engine.snapshot.state.value == "working"


async def test_leaving_with_the_laptop_ends_work_at_the_departure(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off", laptop="not_home")
    await run_to(hass, freezer, "11:10")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("10:00"))


async def test_a_restart_shortly_after_leaving_keeps_the_original_departure(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off")

    await restart(hass, entry, freezer, "10:01", presence="off")
    await run_to(hass, freezer, "12:10")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("10:00"))


@pytest.mark.parametrize(
    ("tap", "begin"),
    [
        ("08:20", "08:20"),
        ("09:10", "09:10"),
        ("09:10", "08:30"),
        ("09:10", "07:55"),
    ],
)
async def test_a_manual_start_at_an_empty_desk_asks_two_hours_after_the_tap(
    hass, hass_storage, freezer, tap, begin
):
    entry = await setup_detection(hass, freezer)
    engine = entry.runtime_data.engine
    await advance(hass, freezer, tap)
    assert engine.manual_start(local(f"{DAY} {begin}")) is not None
    await hass.async_block_till_done()
    tapped = local(f"{DAY} {tap}")
    await run_to(hass, freezer, tapped + timedelta(minutes=5, seconds=30))
    assert engine.snapshot.state.value == "working"
    assert engine.snapshot.asked_at is None
    await run_to(hass, freezer, tapped + timedelta(hours=1, minutes=59))
    assert engine.snapshot.asked_at is None
    await run_to(hass, freezer, tapped + timedelta(hours=2, seconds=30))
    assert engine.snapshot.state.value == "working"
    assert engine.snapshot.asked_at == tapped + timedelta(hours=2)
    assert engine.tracks_real_session


async def test_a_manual_session_adopted_at_a_reload_asks_five_minutes_after_it(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, "09:10")
    data = populated()
    data["sessions"] = [{**data["sessions"][0], "end": None, "source": "manual"}]
    data["sessions"][0].update(id="m1", start=utc("07:55"), breaks=[])
    del data["snapshot"]
    hass_storage[KEY] = file_of(data)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    engine = entry.runtime_data.engine
    assert engine.snapshot.open_session_id == "m1"
    await run_to(hass, freezer, f"{DAY} 09:14:30")
    assert engine.snapshot.state.value == "away"
    await run_to(hass, freezer, "09:16")
    assert engine.snapshot.state.value == "asking"
    assert engine.snapshot.asked_at == local(f"{DAY} 09:15")


async def test_a_visit_of_70_seconds_does_not_end_the_break_question(
    hass, hass_storage, freezer
):
    await working_then_away(hass, freezer)
    await at(hass, freezer, "11:26", presence="on")
    await run_to(hass, freezer, f"{DAY} 11:27:10", step=10)
    put(hass, presence="off")
    await run_to(hass, freezer, f"{DAY} 11:29", step=10)
    await run_to(hass, freezer, "13:10")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("10:53"))
    assert done["breaks"] == []


async def test_a_visit_of_70_seconds_starts_no_session(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, f"{DAY} 08:03:10", step=10)
    put(hass, presence="off")
    await run_to(hass, freezer, "08:10", step=10)
    assert entry.runtime_data.engine.snapshot.state.value == "idle"
    assert stored(hass_storage) == []


@pytest.mark.parametrize("how", ["service", "engine"])
@pytest.mark.parametrize("answer", ["none", "restart"])
async def test_an_unanswered_manual_start_at_an_empty_desk_ends_at_the_question(
    hass, hass_storage, freezer, how, answer
):
    phone_of(hass)
    stops = async_capture_events(hass, "arbeitszeit_stopped")
    entry = await setup_detection(hass, freezer, options=ON)
    await advance(hass, freezer, f"{DAY} 09:10:07")
    if how == "service":
        await call(hass, "start")
    else:
        entry.runtime_data.engine.manual_start(dt_util.utcnow())
    await run_to(hass, freezer, f"{DAY} 11:12")
    if answer == "restart":
        await restart(hass, entry, freezer, f"{DAY} 11:30")
    await run_to(hass, freezer, "13:30")

    (done,) = exactly(stored(hass_storage), 1)
    assert done["source"] == "manual"
    assert done["start"] == utc(f"{DAY} 09:10:07")
    assert done["end"] == utc(f"{DAY} 11:10:07")
    (stopped,) = stops
    assert stopped.data["end"] == done["end"]


async def test_an_edited_manual_start_at_an_empty_desk_keeps_its_note(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options=ON)
    await advance(hass, freezer, f"{DAY} 09:10:07")
    await call(hass, "start")
    await run_to(hass, freezer, f"{DAY} 09:12")
    (session,) = stored(hass_storage)
    await call(hass, "edit_session", session_id=session["id"], note="kept")
    await run_to(hass, freezer, "13:30")

    (done,) = exactly(stored(hass_storage), 1)
    assert done["note"] == "kept"
    assert done["start"] == utc(f"{DAY} 09:10:07")
    assert done["end"] == utc(f"{DAY} 11:10:07")


async def test_an_alarm_that_confirms_ends_a_manual_start_at_an_empty_desk_at_the_alarm(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options={**ON, **EINSATZ})
    await advance(hass, freezer, f"{DAY} 09:10:07")
    await call(hass, "start")
    await run_to(hass, freezer, f"{DAY} 09:16")
    await at(hass, freezer, "09:50", einsatz_alarm="on")
    await at(hass, freezer, "09:53", person="not_home")
    await run_to(hass, freezer, "10:30")

    work = [s for s in stored(hass_storage) if s["kind"] == "work"]
    (done,) = exactly(work, 1)
    assert (done["start"], done["end"]) == (
        utc(f"{DAY} 09:10:07"),
        utc(f"{DAY} 09:50"),
    )
    assert len([s for s in stored(hass_storage) if s["kind"] == "einsatz"]) == 1


async def test_a_new_alarm_after_a_stall_carries_the_time_of_its_own_evaluation(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, options={**ON, **EINSATZ})
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off")
    freezer.move_to(local(f"{DAY} 10:01:15"))
    put(hass, presence="on", einsatz_alarm="on")
    await hass.async_block_till_done()
    ein = entry.runtime_data.engine.snapshot.einsatz
    assert ein.alarm_at == local(f"{DAY} 10:01:15")


async def question_open_after_leaving(hass, freezer):
    entry = await setup_detection(hass, freezer, options=ON)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")
    return entry


async def test_an_edited_start_of_a_detected_session_takes_over_its_source(
    hass, hass_storage, freezer
):
    phone_of(hass)
    entry = await question_open_after_leaving(hass, freezer)
    (session,) = stored(hass_storage)
    await call(
        hass,
        "edit_session",
        session_id=session["id"],
        start=f"{DAY} 10:00:00",
        note="corrected",
    )
    assert entry.runtime_data.engine.snapshot.open_session_source.value == "edited"
    await press(hass, "STOP_LEFT")
    await run_to(hass, freezer, "10:30")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("10:00"), utc("10:01"))
    assert done["note"] == "corrected"


async def test_an_edited_note_of_a_detected_session_takes_over_its_source(
    hass, hass_storage, freezer
):
    entry = await question_open_after_leaving(hass, freezer)
    (session,) = stored(hass_storage)
    await call(hass, "edit_session", session_id=session["id"], note="only a note")
    assert entry.runtime_data.engine.snapshot.open_session_source.value == "edited"
