import pytest

from ._detect import ENTITY, at, exactly, run_to, setup_detection, utc
from ._helpers import state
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
