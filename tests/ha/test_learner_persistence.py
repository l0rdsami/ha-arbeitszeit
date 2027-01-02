from copy import deepcopy

from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
)

from custom_components.arbeitszeit.core import learner_codec
from custom_components.arbeitszeit.core.detection import Calibration, LearnerState

from ._detect import ENTITY, LEARNER_KEY, run_to, setup_detection
from ._helpers import DOMAIN, loads
from ._store_data import KEY

QUIET = {
    "presence": "off",
    "laptop": "not_home",
    "person": "home",
    "power": "61.0",
}


def learner_writes() -> int:
    return sum(
        1
        for c in Store._async_write_data.mock_calls
        if c.args and getattr(c.args[0], "key", None) == LEARNER_KEY
    )


async def test_the_learner_has_its_own_file_and_the_main_file_stays_small(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")
    assert await hass.config_entries.async_unload(entry.entry_id)

    assert LEARNER_KEY in hass_storage
    main = hass_storage[KEY]["data"]
    assert not [k for k in main if "learn" in k or "calib" in k]
    assert "61" not in str(main.get("snapshot"))


async def test_the_learner_is_written_rarely_not_every_minute(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "11:00")

    assert 1 <= learner_writes() <= 9


async def test_the_learned_base_survives_a_restart(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert (await loads(hass, entry))["base_w"] == 61.0


async def test_a_fixed_load_is_dropped_and_learning_goes_on_from_the_last_value(
    hass, hass_storage, freezer
):
    hass_storage[LEARNER_KEY] = {
        "version": 2,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": learner_codec.encode(
            Calibration(base_w=47.0, sleep_delta_w=88.0), LearnerState()
        ),
    }
    entry = await setup_detection(
        hass,
        freezer,
        "2026-12-07 07:00",
        options={"base_w": 55, "sleep_delta_w": 100},
        **QUIET,
    )
    assert (await loads(hass, entry))["base_w"] == 47.0
    assert (await loads(hass, entry))["sleep_delta_w"] == 88.0

    await run_to(hass, freezer, "09:40")

    assert (await loads(hass, entry))["base_w"] == 61.0
    assert (await loads(hass, entry))["sleep_delta_w"] == 88.0


async def test_an_unreadable_learner_file_falls_back_to_the_defaults(
    hass, hass_storage, freezer
):
    hass_storage[LEARNER_KEY] = {
        "version": 2,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": {"garbage": True, "base_w": "not a number"},
    }
    entry = await setup_detection(hass, freezer)

    assert (await loads(hass, entry))["base_w"] == 41.0


async def test_a_learner_file_of_a_newer_version_is_never_saved_over(
    hass, hass_storage, freezer
):
    newer = {
        "version": 3,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": {"future": "format"},
    }
    hass_storage[LEARNER_KEY] = deepcopy(newer)
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    assert await hass.config_entries.async_unload(entry.entry_id)

    assert hass_storage[LEARNER_KEY] == newer


async def test_a_restart_without_unloading_loses_no_samples(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")

    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()

    engine = entry.runtime_data.engine
    assert hass_storage[LEARNER_KEY]["data"] == learner_codec.encode(
        engine.calib, engine.learner
    )


async def test_unknown_person_state_gives_no_samples(hass, hass_storage, freezer):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", **{**QUIET, "person": "unavailable"}
    )
    await run_to(hass, freezer, "09:40")

    assert (await loads(hass, entry))["base_w"] == 41.0


async def test_a_person_without_any_sensor_does_not_start_the_detection(
    hass, hass_storage, freezer
):
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.states.async_set(ENTITY["person"], "home")
    entry = MockConfigEntry(
        domain=DOMAIN, title="Arbeitszeit", options={"person": ENTITY["person"]}
    )
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.runtime_data.engine is None


async def test_without_a_configured_person_quiet_samples_need_no_presence(
    hass, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", options={"person": ""}, **QUIET
    )
    await run_to(hass, freezer, "09:40")

    assert (await loads(hass, entry))["base_w"] == 61.0
