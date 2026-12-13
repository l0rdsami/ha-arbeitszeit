from __future__ import annotations

from ._detect import (
    at,
    exactly,
    monitors,
    real_sessions,
    run_to,
    setup_detection,
    simulate_day,
    span,
    utc,
)
from ._helpers import state
from ._store_data import KEY


async def test_a_detected_day_is_stored_with_exact_times(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)

    first, second = exactly(real_sessions(hass_storage), 2)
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

    log = hass_storage[KEY]["data"]["detection_log"]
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

    (running,) = exactly(real_sessions(hass_storage), 1)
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
        pc_online="off",
        monitors=monitors('{"S1": "0x12"}', "pc"),
    )
    await at(hass, freezer, "08:00", monitors=monitors('{"S1": "0x11"}', "laptop"))
    await run_to(hass, freezer, "08:05")

    (running,) = exactly(real_sessions(hass_storage), 1)
    assert running["start"] == utc("08:01")


async def test_kvm_is_read_from_the_json_state_of_the_monitors_sensor(
    hass, hass_storage, freezer
):
    await setup_detection(
        hass, freezer, presence="on", pc_agent="on", monitors='{"S1":"0x12","kvm":"pc"}'
    )
    await at(hass, freezer, "08:00", monitors='{"S1":"0x11","kvm":"laptop"}')
    await run_to(hass, freezer, "08:05")

    (running,) = exactly(real_sessions(hass_storage), 1)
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

    assert len(real_sessions(hass_storage)) == 1


async def test_the_amplifier_offsets_are_subtracted_from_the_power(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    assert len(real_sessions(hass_storage)) == 1
    await at(hass, freezer, "08:05", presence="off")
    await run_to(hass, freezer, "09:15")

    await at(hass, freezer, "09:15", amp="on", amp_music="playing", presence="on")
    await run_to(hass, freezer, "09:30")
    assert len(real_sessions(hass_storage)) == 1
