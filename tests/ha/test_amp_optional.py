import pytest

from custom_components.arbeitszeit.core import learner_codec
from custom_components.arbeitszeit.core.detection import Calibration, LearnerState
from custom_components.arbeitszeit.store import LEARNER_VERSION

from ._detect import (
    ENTITY,
    LEARNER_KEY,
    at,
    exactly,
    monitors,
    run_to,
    setup_detection,
    utc,
)
from ._helpers import local, state
from ._store_data import stored

NO_AMP = {"amp": "", "amp_music": ""}
QUIET = {"presence": "off", "laptop": "not_home", "power": "61.0"}


async def test_a_session_is_detected_by_power_without_an_amp(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options=NO_AMP)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")

    (running,) = exactly(stored(hass_storage), 1)
    assert running["start"] == utc("08:02")


@pytest.mark.parametrize(
    ("options", "amp"), [(NO_AMP, "off"), ({}, "standby")], ids=["none", "standby"]
)
async def test_the_base_load_is_learned(hass, hass_storage, freezer, options, amp):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", options=options, amp=amp, **QUIET
    )
    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 61.0


async def test_an_amp_without_a_music_entity_deducts_only_the_amp(
    hass, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, options={"amp_music": ""}, amp="on", amp_music="playing"
    )
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    assert stored(hass_storage) == []

    await at(hass, freezer, "08:05", power="162.0")
    await run_to(hass, freezer, "08:10")

    assert len(stored(hass_storage)) == 1
    assert state(hass, entry, "detection").attributes["leistung_w"] == 122.0


@pytest.mark.parametrize("amp", ["unavailable", "unknown", None])
async def test_a_configured_amp_that_is_unknown_blocks_the_power(
    hass, hass_storage, freezer, amp
):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    if amp is None:
        hass.states.async_remove(ENTITY["amp"])
    else:
        hass.states.async_set(ENTITY["amp"], amp)
    await run_to(hass, freezer, "09:40")
    await at(hass, freezer, "09:40", presence="on", laptop="home", power="160.0")
    await run_to(hass, freezer, "09:50")

    assert float(state(hass, entry, "base_load").state) == 41.0
    assert state(hass, entry, "detection").attributes["leistung_w"] is None
    assert stored(hass_storage) == []


async def test_idle_power_starts_nothing_while_the_sleep_load_is_still_a_default(
    hass, hass_storage, freezer
):
    await setup_detection(
        hass,
        freezer,
        options=NO_AMP,
        presence="on",
        laptop="not_home",
        pc_agent="on",
        power="80.0",
        monitors=monitors('{"S1": "0x11"}', "laptop"),
    )
    await run_to(hass, freezer, "09:10")

    await at(hass, freezer, "09:10", pc_agent="off", laptop="home")
    await run_to(hass, freezer, "09:20")
    await at(hass, freezer, "09:20", power="120.0")
    await run_to(hass, freezer, "09:30")
    assert stored(hass_storage) == []

    await at(hass, freezer, "09:30", power="122.0")
    await run_to(hass, freezer, "09:40")
    assert len(stored(hass_storage)) == 1


def learned(hass_storage, calib: Calibration, learner: LearnerState) -> None:
    hass_storage[LEARNER_KEY] = {
        "version": LEARNER_VERSION,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": learner_codec.encode(calib, learner),
    }


def loads(base: bool, sleep: bool) -> LearnerState:
    at = local("2026-12-06 03:00")
    return LearnerState(
        quiet=(25.0,) * 60 if base else (),
        quiet_off=(True,) * 60 if base else (),
        off_samples=((at, 25.0),) * 120 if sleep else (),
        sleep_samples=((at, 45.0),) * 120 if sleep else (),
    )


@pytest.mark.parametrize(
    ("calib", "learner", "pins", "sessions"),
    [
        (Calibration(base_w=25.0, sleep_delta_w=20.0), loads(True, True), {}, 1),
        (Calibration(), loads(False, False), {"base_w": 25, "sleep_delta_w": 20}, 1),
        (Calibration(base_w=25.0), loads(True, False), {}, 0),
        (Calibration(), loads(False, False), {"base_w": 25}, 0),
        (Calibration(sleep_delta_w=20.0), loads(False, True), {}, 0),
        (Calibration(), loads(False, False), {"sleep_delta_w": 20}, 0),
    ],
    ids=["learned", "fixed", "no-sleep", "fixed-base", "no-base", "fixed-sleep"],
)
async def test_the_monitor_load_is_learned_once_base_and_sleep_load_are_known(
    hass, hass_storage, freezer, calib, learner, pins, sessions
):
    learned(hass_storage, calib, learner)
    await setup_detection(
        hass,
        freezer,
        options={**NO_AMP, **pins},
        presence="on",
        laptop="not_home",
        pc_agent="on",
        power="75.0",
        monitors=monitors('{"S1": "0x11"}', "laptop"),
    )
    await run_to(hass, freezer, "09:10")

    await at(hass, freezer, "09:10", pc_agent="off", laptop="home", power="55.0")
    await run_to(hass, freezer, "09:20")

    assert len(stored(hass_storage)) == sessions


@pytest.mark.parametrize("music", ["unavailable", "unknown", None])
async def test_an_unknown_music_entity_blocks_the_power_while_the_amp_is_on(
    hass, hass_storage, freezer, music
):
    entry = await setup_detection(hass, freezer, amp="on")
    if music is None:
        hass.states.async_remove(ENTITY["amp_music"])
    else:
        hass.states.async_set(ENTITY["amp_music"], music)
    await at(hass, freezer, "08:00", presence="on", power="200.0")
    await run_to(hass, freezer, "08:10")

    assert state(hass, entry, "detection").attributes["leistung_w"] is None
    assert stored(hass_storage) == []
