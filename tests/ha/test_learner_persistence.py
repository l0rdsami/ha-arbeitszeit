"""PR 10: the learned calibration is stored apart from the main file, rarely.

PR 9 review finding 4: the sample histories are capped at 20 000 entries each
(about 14 days of one sample a minute round the clock) and are far too big to
write with every change. The learner has its own file `arbeitszeit.learner`,
written at most every 30 minutes and when the entry unloads.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.arbeitszeit.core import learner_codec
from custom_components.arbeitszeit.core.detection import Calibration, LearnerState
from custom_components.arbeitszeit.store import LearnerStore

from ._detect import ENTITY, LEARNER_KEY, run_to, setup_detection
from ._helpers import DOMAIN, state
from ._store_data import KEY

# nobody at the desk, laptop away, everything else off, 61 W: a quiet night that is
# 20 W above the default 41 W base -> after 60 quiet samples the base steps to 61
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


async def test_a_quiet_stretch_moves_the_base_load(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 61.0


async def test_the_learner_has_its_own_file_and_the_main_file_stays_small(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")
    assert await hass.config_entries.async_unload(entry.entry_id)

    assert LEARNER_KEY in hass_storage
    main = hass_storage[KEY]["data"]
    assert not [k for k in main if "learn" in k or "calib" in k]
    assert "61" not in str(main.get("snapshot"))  # nothing of the histories


async def test_the_learner_is_written_rarely_not_every_minute(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "11:00")  # 4 hours = 240 one-minute readings

    assert 1 <= learner_writes() <= 9  # at most every 30 minutes (+ the first)


async def test_the_learned_base_survives_a_restart(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert float(state(hass, entry, "base_load").state) == 61.0


async def test_a_large_step_is_announced_once(hass, hass_storage, freezer):
    notified = async_mock_service(hass, "persistent_notification", "create")
    await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "11:00")

    assert len(notified) == 1
    assert "Grundlast geändert: 41 → 61 W" in notified[0].data["message"]


async def test_an_unreadable_learner_file_falls_back_to_the_defaults(
    hass, hass_storage, freezer
):
    hass_storage[LEARNER_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": {"garbage": True, "base_w": "not a number"},
    }
    entry = await setup_detection(hass, freezer)

    assert float(state(hass, entry, "base_load").state) == 41.0


async def test_a_restart_without_unloading_loses_no_samples(
    hass, hass_storage, freezer
):
    """HA does not unload entries on shutdown; it fires the final write."""
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")  # the last 30-minute mark was 09:30

    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()

    engine = entry.runtime_data.engine
    assert hass_storage[LEARNER_KEY]["data"] == learner_codec.encode(
        engine.calib, engine.learner
    )


async def test_an_away_day_does_not_move_the_base_load(hass, hass_storage, freezer):
    """Nobody home: sockets are off, so the low reading says nothing of the base."""
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", **{**QUIET, "person": "not_home"}
    )
    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 41.0


async def test_unknown_person_state_gives_no_samples(hass, hass_storage, freezer):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", **{**QUIET, "person": "unavailable"}
    )
    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 41.0


def v1_learner_file():
    calib = Calibration(base_w=33.0, sleep_delta_w=95.0, pc_use_w=330.0)
    t0 = datetime(2026, 12, 6, 3, 0, tzinfo=UTC)
    learner = LearnerState(
        step_total=20.5,
        pinned_warned=True,
        quiet=(14.0,) * 100,
        quiet_off=(True,) * 100,
        provisional_base=41.0,
        provisional_off=(14.0,) * 10,
        off_samples=tuple((t0 + timedelta(minutes=i), 14.0) for i in range(30)),
        sleep_samples=tuple((t0 + timedelta(minutes=i), 109.0) for i in range(30)),
        monitors=(115.0,),
        pc_use=tuple((t0 + timedelta(minutes=i), 330.0) for i in range(20)),
        laptop_sleep=tuple((t0 + timedelta(minutes=i), 250.0) for i in range(20)),
    )
    return {
        "version": 1,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": learner_codec.encode(calib, learner),
    }


async def test_upgrading_drops_the_quiet_histories_and_keeps_the_values(
    hass, hass_storage
):
    """Away and home samples can't be told apart in an old file: start them over."""
    hass_storage[LEARNER_KEY] = v1_learner_file()
    calib, learner = await LearnerStore(hass).async_load()

    assert (learner.quiet, learner.quiet_off) == ((), ())
    assert (learner.provisional_base, learner.provisional_off) == (None, ())
    assert (learner.off_samples, learner.sleep_samples) == ((), ())
    # the same reset as „Neu einlernen“: no step total or warning of the old samples
    assert (learner.step_total, learner.pinned_warned) == (0.0, False)
    assert (calib.base_w, calib.sleep_delta_w, calib.pc_use_w) == (33.0, 95.0, 330.0)
    # the samples that don't come from quiet stretches are kept
    assert learner.monitors == (115.0,)
    assert len(learner.pc_use) == 20
    assert len(learner.laptop_sleep) == 20


async def test_an_upgraded_file_relearns_the_base_from_home_samples(
    hass, hass_storage, freezer
):
    hass_storage[LEARNER_KEY] = v1_learner_file()
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    assert float(state(hass, entry, "base_load").state) == 33.0
    assert entry.runtime_data.engine.learner.step_total == 0.0

    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 61.0


async def test_upgrading_leaves_a_pinned_base_alone(hass, hass_storage, freezer):
    hass_storage[LEARNER_KEY] = v1_learner_file()
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", options={"base_w": 50.0}, **QUIET
    )
    assert entry.runtime_data.engine.learner.pinned_warned is False
    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 50.0


async def test_a_person_without_any_sensor_does_not_start_the_detection(
    hass, hass_storage, freezer
):
    """The person only says who is home; it is no input that detection runs on."""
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

    assert float(state(hass, entry, "base_load").state) == 61.0


async def test_an_upgraded_file_without_a_person_relearns_from_all_quiet_samples(
    hass, hass_storage, freezer
):
    hass_storage[LEARNER_KEY] = v1_learner_file()
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", options={"person": ""}, **QUIET
    )
    assert float(state(hass, entry, "base_load").state) == 33.0
    assert entry.runtime_data.engine.learner.quiet == ()

    await run_to(hass, freezer, "09:40")

    assert float(state(hass, entry, "base_load").state) == 61.0


async def test_an_upgraded_file_survives_save_restart_and_reload(
    hass, hass_storage, freezer
):
    hass_storage[LEARNER_KEY] = v1_learner_file()
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "09:40")
    assert float(state(hass, entry, "base_load").state) == 61.0
    learned = entry.runtime_data.engine.learner.quiet
    assert len(learned) >= 60

    for _ in range(2):  # a restart (unload writes the file) and a reload
        assert await hass.config_entries.async_unload(entry.entry_id)
        saved = hass_storage[LEARNER_KEY]
        assert saved["version"] == 2
        assert saved["data"]["learner"]["quiet"]  # the new home samples
        assert saved["data"]["learner"]["step_total"] != 20.5
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        engine = entry.runtime_data.engine
        assert float(state(hass, entry, "base_load").state) == 61.0
        assert engine.learner.quiet == learned
        assert engine.learner.pinned_warned is False
