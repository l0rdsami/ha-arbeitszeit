from ._detect import at, exactly, put, run_to, setup_detection, utc
from ._helpers import local, state
from ._store_data import stored
from .test_detection_restart import restart


async def working_then_away(hass, freezer):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:53", presence="off")
    await run_to(hass, freezer, "11:20")
    return entry


async def test_a_sensor_flapping_every_second_changes_nothing(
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
    await run_to(hass, freezer, "12:10")

    (done,) = exactly(stored(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("10:53"))
    assert done["breaks"] == []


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


async def test_short_presence_dropouts_stay_out_of_the_detection_log(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:10")
    before = len(entry.runtime_data.data.detection_log)

    for minute in ("08:20", "08:40", "09:10"):
        await at(hass, freezer, minute, presence="off")
        freezer.tick(20)
        put(hass, presence="on")
        await hass.async_block_till_done()
    await run_to(hass, freezer, "09:30")

    assert len(entry.runtime_data.data.detection_log) == before
    assert entry.runtime_data.engine.snapshot.state.value == "working"


async def test_chattering_presence_before_leaving_asks_on_time_from_the_first_dropout(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off")
    for minute in range(1, 8):
        await at(hass, freezer, f"10:0{minute}", presence="on")
        freezer.tick(20)
        put(hass, presence="off")
        await hass.async_block_till_done()
    await run_to(hass, freezer, "10:09")

    snap = entry.runtime_data.engine.snapshot
    assert snap.state.value == "asking"
    assert snap.away_since == local("2026-12-07 10:00")
    assert snap.asked_at == local("2026-12-07 10:05")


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


async def test_short_pulses_after_leaving_do_not_keep_showing_work_next_to_the_question(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off")
    for minute in range(1, 21):
        await at(hass, freezer, f"10:{minute:02d}", presence="on")
        freezer.tick(1)
        put(hass, presence="off")
        await hass.async_block_till_done()

    assert entry.runtime_data.engine.snapshot.state.value == "asking"
    assert state(hass, entry, "detection").state != "arbeit"
