from ._detect import DAY, at, exactly, put, run_to, setup_detection, utc
from ._helpers import local
from ._store_data import stored
from .test_detection_restart import restart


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
