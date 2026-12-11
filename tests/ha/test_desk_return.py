"""PR 16: a blip of presence is no return (end to end, anonymised real case).

Away from 10:53, one second of presence at 11:26, then gone: the session ends at
10:53 with no break. Presence that stays for two minutes does end the break.
"""

from __future__ import annotations

from ._detect import at, exactly, put, run_to, setup_detection, shadow_sessions, utc


async def working_then_away(hass, freezer):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:53", presence="off")
    await run_to(hass, freezer, "11:20")  # asked since 10:58
    return entry


async def test_a_one_second_blip_does_not_end_the_break_or_the_session(
    hass, hass_storage, freezer
):
    await working_then_away(hass, freezer)
    await at(hass, freezer, "11:26", presence="on")
    freezer.tick(1)
    put(hass, presence="off")
    await hass.async_block_till_done()
    await run_to(hass, freezer, "12:10")

    (done,) = exactly(shadow_sessions(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("10:53"))
    assert done["breaks"] == []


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

    (done,) = exactly(shadow_sessions(hass_storage), 1)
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

    (done,) = exactly(shadow_sessions(hass_storage), 1)
    assert (done["start"], done["end"]) == (utc("08:02"), utc("12:00"))
    (brk,) = exactly(done["breaks"], 1)
    assert (brk["start"], brk["end"]) == (utc("10:53"), utc("11:26"))
