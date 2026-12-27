from datetime import timedelta

import pytest
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from ._detect import (
    at,
    exactly,
    monitors,
    put,
    run_to,
    setup_detection,
    simulate_day,
    span,
    utc,
)
from ._helpers import call, state
from ._store_data import stored


async def test_a_detected_day_is_stored_with_exact_times(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)

    first, second = exactly(stored(hass_storage), 2)
    assert span(first) == (utc("08:02"), utc("12:00"))
    assert span(second) == (utc("14:00"), utc("16:00"))
    assert first["source"] == "detected"
    assert len(first["breaks"]) == 1
    assert (first["breaks"][0]["start"], first["breaks"][0]["end"]) == (
        utc("10:00"),
        utc("10:30"),
    )
    assert second["breaks"] == []


async def test_the_detection_log_keeps_changes_not_every_reading(
    hass, hass_storage, freezer
):
    await simulate_day(hass, freezer)

    log = stored(hass_storage, "detection_log")
    verdicts = [e["verdict"] for e in log]
    assert "arbeit" in verdicts
    assert 4 <= len(log) <= 40
    start = next(e for e in log if e["verdict"] == "arbeit")
    assert start["at"] == utc("08:02")
    assert start["signals"]["start_ok"] is True


async def test_the_power_window_is_re_evaluated_without_a_new_reading(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, presence="on")
    await at(hass, freezer, "08:00", power="160.0")
    await run_to(hass, freezer, "08:06")

    (running,) = exactly(stored(hass_storage), 1)
    assert running["start"] == utc("08:02")
    assert running["end"] is None


async def test_the_kvm_wait_is_re_evaluated_without_a_new_reading(
    hass, hass_storage, freezer
):
    await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        monitors=monitors('{"S1": "0x12"}', "pc"),
    )
    await at(hass, freezer, "08:00", monitors=monitors('{"S1": "0x11"}', "laptop"))
    await run_to(hass, freezer, "08:05")

    (running,) = exactly(stored(hass_storage), 1)
    assert running["start"] == utc("08:01")


async def test_the_kvm_key_is_not_taken_for_a_monitor(hass, hass_storage, freezer):
    entry = await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        monitors='{"S1":"0x12","kvm":"pc"}',
    )
    await run_to(hass, freezer, "07:55")

    reasons = state(hass, entry, "detection").attributes["gruende"]
    assert "Monitor S1" in str(reasons)
    assert "kvm" not in str(reasons).lower()


async def test_a_kvm_attribute_still_works_as_a_fallback(hass, hass_storage, freezer):
    await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        monitors=('{"S1":"0x12"}', {"kvm": "pc"}),
    )
    await at(hass, freezer, "08:00", monitors=('{"S1":"0x11"}', {"kvm": "laptop"}))
    await run_to(hass, freezer, "08:05")

    assert len(stored(hass_storage)) == 1


async def test_the_amplifier_offsets_are_subtracted_from_the_power(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    assert len(stored(hass_storage)) == 1
    await at(hass, freezer, "08:05", presence="off")
    await run_to(hass, freezer, "09:15")

    await at(hass, freezer, "09:15", amp="on", amp_music="playing", presence="on")
    await run_to(hass, freezer, "09:30")
    assert len(stored(hass_storage)) == 1


def counted(hass, signal):
    seen = []
    async_dispatcher_connect(hass, signal, lambda: seen.append(1))
    return seen


async def test_a_reading_does_not_keep_the_detection_busy_for_ever(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now="2026-12-07 08:00:00")
    runs = counted(hass, "arbeitszeit_detection_updated")
    for i in range(1, 11):
        await run_to(hass, freezer, f"2026-12-07 08:01:{5 * i:02d}", step=5)
        put(hass, power=f"{40 + i % 2}.0")
    await hass.async_block_till_done()

    await run_to(hass, freezer, "08:04", step=1)
    runs.clear()
    await run_to(hass, freezer, "08:14", step=1)

    assert 10 <= len(runs) <= 11


async def test_a_short_desk_dropout_recomputes_and_saves_nothing(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, presence="on", power="160.0")
    await run_to(hass, freezer, "08:10")
    figures = counted(hass, "arbeitszeit_updated")
    before = hass_storage["arbeitszeit.data"]

    for second in range(5, 55, 10):
        await run_to(hass, freezer, f"2026-12-07 08:10:{second:02d}", step=5)
        put(hass, presence="off")
        await hass.async_block_till_done()
        await run_to(hass, freezer, f"2026-12-07 08:10:{second + 5:02d}", step=5)
        put(hass, presence="on")
        await hass.async_block_till_done()

    assert figures == []
    assert hass_storage["arbeitszeit.data"] is before


async def test_a_break_right_after_a_start_by_hand_begins_with_the_start(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now="2026-12-07 07:50:00", presence="on")
    await run_to(hass, freezer, "2026-12-07 07:56:02", step=2)
    await call(hass, "start")

    await at(hass, freezer, "08:30", power="160.0")
    await run_to(hass, freezer, "08:40")

    (session,) = stored(hass_storage)
    (pause,) = session["breaks"]
    assert pause["start"] == utc("2026-12-07 07:56:02")


async def test_the_private_pc_ends_a_session_from_the_moment_of_the_start_by_hand(
    hass, hass_storage, freezer
):
    await setup_detection(
        hass,
        freezer,
        now="2026-12-07 07:50:00",
        presence="on",
        pc_online="on",
        pc_agent="on",
        power="300.0",
    )
    await run_to(hass, freezer, "2026-12-07 07:56:02", step=2)
    await call(hass, "start", start_time="2026-12-07T07:50:00+01:00")
    await run_to(hass, freezer, "2026-12-07 07:58:00", step=2)

    (session,) = stored(hass_storage)
    assert session["end"] == utc("2026-12-07 07:56:02")


@pytest.mark.parametrize("second", ["02", "10", "30", "50"])
async def test_a_start_by_hand_at_the_private_pc_stays_as_a_short_entry(
    hass, hass_storage, freezer, second
):
    await setup_detection(
        hass,
        freezer,
        now="2026-12-07 07:50:00",
        presence="on",
        pc_online="on",
        pc_agent="on",
        power="300.0",
    )
    begin = f"2026-12-07 07:56:{second}"
    await run_to(hass, freezer, begin, step=2)
    await call(hass, "start")
    while stored(hass_storage)[0]["end"] is None:
        await run_to(hass, freezer, dt_util.now() + timedelta(seconds=2), step=2)

    (short,) = stored(hass_storage)
    assert short["start"] == utc(begin)
    assert short["start"] < short["end"] <= dt_util.utcnow().isoformat()

    await call(hass, "start")
    assert len(stored(hass_storage)) == 2
