"""PR 10b: the detection in the options (IMPLEMENTATION §6, §7.5).

Options -> „Erkennung“ is a menu: the settings (mode, pins), „Neu einlernen“ and
„Laptop-Eingang einlernen“. The delays are in „Verhalten“ (§7.5). Everything is
synthetic: made-up monitor serials, made-up watts.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers.translation import async_get_translations

from custom_components.arbeitszeit.core import learner_codec
from custom_components.arbeitszeit.core.detection import Calibration, LearnerState

from ._detect import LEARNER_KEY, at, monitors, put, run_to, setup_detection
from ._helpers import setup, state
from .test_options_flow import open_step, submit

NOW = "2026-12-07 07:50"
T0 = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)
MONITORS_BEFORE = monitors('{"SN-A":"0x05","SN-B":"0x05"}', "pc")


def learned_file(hass_storage, calib: Calibration, learner: LearnerState) -> None:
    hass_storage[LEARNER_KEY] = {
        "version": 2,
        "minor_version": 1,
        "key": LEARNER_KEY,
        "data": learner_codec.encode(calib, learner),
    }


def full_learner() -> tuple[Calibration, LearnerState]:
    samples = tuple(
        (datetime(2026, 12, 1, 3, i, tzinfo=UTC), 100.0 + i) for i in range(5)
    )
    calib = Calibration(
        sleep_delta_w=88.0,
        monitors_w=112.0,
        pc_use_w=330.0,
        pc_use_p1_w=300.0,
        laptop_sleep_max_w=250.0,
        laptop_inputs={"SN-A": "0x11"},
    )
    learner = LearnerState(
        monitors=(110.0, 112.0, 114.0),
        pc_use=samples,
        laptop_sleep=samples,
        off_samples=samples,
        sleep_samples=samples,
        provisional_base=40.0,
        step_total=3.0,
    )
    return calib, learner


def stored_learner(hass_storage) -> tuple[Calibration, LearnerState]:
    return learner_codec.decode(hass_storage[LEARNER_KEY]["data"])


# -- the menu ------------------------------------------------------------------------


async def test_the_detection_menu_lists_its_parts(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, NOW)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "detection"}
    )

    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == [
        "detection_settings",
        "relearn",
        "learn_inputs",
    ]


# -- mode and pins -------------------------------------------------------------------


async def test_the_mode_defaults_to_shadow_and_live_can_be_chosen(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, NOW)

    result = await open_step(hass, entry, "detection", "detection_settings")

    assert result["type"] is FlowResultType.FORM
    schema = {str(k): k for k in result["data_schema"].schema}
    assert schema["detection_mode"].default() == "shadow"
    result = await submit(hass, result, {"detection_mode": "live"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["detection_mode"] == "live"
    result = await open_step(hass, entry, "detection", "detection_settings")
    result = await submit(hass, result, {"detection_mode": "shadow"})
    assert entry.options["detection_mode"] == "shadow"


async def test_an_unknown_mode_is_refused(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, NOW)
    result = await open_step(hass, entry, "detection", "detection_settings")

    with pytest.raises(InvalidData):
        await submit(hass, result, {"detection_mode": "turbo"})


async def test_a_pinned_base_load_is_used_and_not_learned(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, NOW)
    assert float(state(hass, entry, "base_load").state) == 41.0

    result = await open_step(hass, entry, "detection", "detection_settings")
    await submit(hass, result, {"detection_mode": "shadow", "base_w": 55})
    await hass.async_block_till_done()

    assert entry.options["base_w"] == 55
    assert float(state(hass, entry, "base_load").state) == 55.0


async def test_a_pinned_sleep_delta_is_used(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, NOW)

    result = await open_step(hass, entry, "detection", "detection_settings")
    await submit(hass, result, {"detection_mode": "shadow", "sleep_delta_w": 100})
    await hass.async_block_till_done()

    assert float(state(hass, entry, "sleep_delta").state) == 100.0


async def test_clearing_a_pin_lets_the_learner_decide_again(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, NOW, options={"base_w": 55})
    assert float(state(hass, entry, "base_load").state) == 55.0

    result = await open_step(hass, entry, "detection", "detection_settings")
    shown = {str(k): k.description for k in result["data_schema"].schema}
    assert shown["base_w"]["suggested_value"] == 55
    await submit(hass, result, {"detection_mode": "shadow"})
    await hass.async_block_till_done()

    assert "base_w" not in entry.options
    assert float(state(hass, entry, "base_load").state) == 41.0


async def test_saving_the_detection_keeps_the_other_options(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, NOW, options={"crediting": False})

    result = await open_step(hass, entry, "detection", "detection_settings")
    await submit(hass, result, {"detection_mode": "shadow", "base_w": 50})

    assert entry.options["crediting"] is False
    assert entry.options["presence"]  # the sensors stay


async def test_a_pin_must_be_a_sensible_wattage(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, NOW)
    result = await open_step(hass, entry, "detection", "detection_settings")

    with pytest.raises(InvalidData):
        await submit(hass, result, {"detection_mode": "shadow", "base_w": -5})


# -- delays (Verhalten) --------------------------------------------------------------


async def test_the_delays_are_in_behaviour_with_their_defaults(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-09 10:00")

    result = await open_step(hass, entry, "behaviour")

    defaults = {str(k): k.default() for k in result["data_schema"].schema}
    assert defaults["away_delay"] == 5
    assert defaults["auto_stop"] == 60
    assert defaults["crediting"] is True


async def test_a_longer_away_delay_postpones_the_question(hass, hass_storage, freezer):
    """Leaving at 12:00: with 5 min the question comes 12:05, with 20 min 12:20."""
    entry = await setup_detection(hass, freezer, NOW)
    result = await open_step(hass, entry, "behaviour")
    await submit(
        hass,
        result,
        {"crediting": True, "calendar_view": True, "away_delay": 20, "auto_stop": 30},
    )
    await hass.async_block_till_done()
    assert (entry.options["away_delay"], entry.options["auto_stop"]) == (20, 30)

    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "12:10")
    assert (
        state(hass, entry, "status").state == "inaktiv"
    )  # shadow: Status is real only
    engine = entry.runtime_data.engine
    assert engine.snapshot.state.value == "away"
    await run_to(hass, freezer, "12:25")
    assert engine.snapshot.state.value == "asking"
    await run_to(hass, freezer, "12:55")  # 20 + 30 min after leaving
    assert engine.snapshot.state.value == "idle"


async def test_a_delay_of_zero_is_refused(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-09 10:00")
    result = await open_step(hass, entry, "behaviour")

    with pytest.raises(InvalidData):
        await submit(
            hass,
            result,
            {"crediting": True, "calendar_view": True, "away_delay": 0},
        )


# -- „Neu einlernen“ -----------------------------------------------------------------


async def relearn(hass, entry, part: str) -> dict:
    result = await open_step(hass, entry, "detection", "relearn")
    assert result["type"] is FlowResultType.FORM
    return await submit(hass, result, {"part": part})


async def test_relearning_the_monitors_drops_only_their_samples(
    hass, hass_storage, freezer
):
    learned_file(hass_storage, *full_learner())
    entry = await setup_detection(hass, freezer, NOW)

    result = await relearn(hass, entry, "monitors")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    learner = stored_learner(hass_storage)[1]  # written at once, not at unload
    assert learner.monitors == ()
    full = full_learner()[1]
    assert learner.pc_use == full.pc_use
    assert learner.laptop_sleep == full.laptop_sleep
    assert learner.off_samples == full.off_samples
    assert learner.sleep_samples == full.sleep_samples


async def test_relearning_the_pc_hardware_drops_only_the_pc_samples(
    hass, hass_storage, freezer
):
    learned_file(hass_storage, *full_learner())
    entry = await setup_detection(hass, freezer, NOW)

    await relearn(hass, entry, "pc_hardware")

    _, learner = stored_learner(hass_storage)
    full = full_learner()[1]
    assert learner.monitors == full.monitors
    assert (learner.pc_use, learner.laptop_sleep) == ((), ())
    assert (learner.off_samples, learner.sleep_samples) == ((), ())


async def test_relearning_keeps_the_learned_values_until_new_ones_exist(
    hass, hass_storage, freezer
):
    learned_file(hass_storage, *full_learner())
    entry = await setup_detection(hass, freezer, NOW)

    await relearn(hass, entry, "monitors")
    await relearn(hass, entry, "pc_hardware")

    calib, _ = stored_learner(hass_storage)
    assert calib == full_learner()[0]
    assert float(state(hass, entry, "sleep_delta").state) == 88.0


async def test_relearning_survives_a_restart(hass, hass_storage, freezer):
    learned_file(hass_storage, *full_learner())
    entry = await setup_detection(hass, freezer, NOW)
    await relearn(hass, entry, "monitors")

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert stored_learner(hass_storage)[1].monitors == ()


async def test_a_part_must_be_chosen_from_the_two(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, NOW)
    result = await open_step(hass, entry, "detection", "relearn")

    with pytest.raises(InvalidData):
        await submit(hass, result, {"part": "everything"})


async def test_without_detection_there_is_nothing_to_relearn(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-09 10:00")  # no sensors

    for step in ("relearn", "learn_inputs"):
        result = await open_step(hass, entry, "detection", step)
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "no_detection"


# -- „Laptop-Eingang einlernen“ ------------------------------------------------------


async def agent_setup(hass, freezer, **extra):
    return await setup_detection(
        hass, freezer, NOW, pc_agent="on", monitors=MONITORS_BEFORE, **extra
    )


async def test_the_input_of_the_monitor_that_changed_is_stored(
    hass, hass_storage, freezer
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")
    assert result["type"] is FlowResultType.FORM

    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x05"}', "pc"))
    result = await submit(hass, result, {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    calib, _ = stored_learner(hass_storage)
    assert dict(calib.laptop_inputs) == {"SN-A": "0x0f"}  # SN-B did not change
    assert calib.unusable_monitors == frozenset()


async def test_a_monitor_going_dark_is_marked_not_evaluable(
    hass, hass_storage, freezer
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    put(hass, monitors=monitors('{"SN-A":"aus","SN-B":"0x05"}', "pc"))
    await submit(hass, result, {})

    calib, _ = stored_learner(hass_storage)
    assert dict(calib.laptop_inputs) == {}
    assert calib.unusable_monitors == frozenset({"SN-A"})
    await at(hass, freezer, "07:55")
    reasons = str(state(hass, entry, "detection").attributes["gruende"])
    assert "nicht auswertbar" in reasons


async def test_a_monitor_missing_from_the_reading_counts_as_aus(
    hass, hass_storage, freezer
):
    """It stops answering on the other input and LNXlink leaves it out."""
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    put(hass, monitors=monitors('{"SN-B":"0x05"}', "pc"))  # SN-A is gone
    result = await submit(hass, result, {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    calib, _ = stored_learner(hass_storage)
    assert dict(calib.laptop_inputs) == {}
    assert calib.unusable_monitors == frozenset({"SN-A"})


async def test_two_monitors_can_be_learned_at_once(hass, hass_storage, freezer):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x11"}', "pc"))
    await submit(hass, result, {})

    calib, _ = stored_learner(hass_storage)
    assert dict(calib.laptop_inputs) == {"SN-A": "0x0f", "SN-B": "0x11"}


async def test_the_learned_input_is_used_at_once(hass, hass_storage, freezer):
    entry = await agent_setup(hass, freezer, presence="on", power="160.0")
    result = await open_step(hass, entry, "detection", "learn_inputs")
    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x05"}', "pc"))
    await submit(hass, result, {})
    await run_to(hass, freezer, "07:55")

    sensor = state(hass, entry, "detection")
    assert "Laptop-Eingang für Monitor SN-A nicht eingelernt" not in str(
        sensor.attributes["gruende"]
    )
    assert sensor.attributes["signale"]["laptop_in_use"] is True


async def test_pressing_without_a_change_stores_nothing_and_says_so(
    hass, hass_storage, freezer
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    result = await submit(hass, result, {})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "nothing_changed"}
    calib, _ = (
        stored_learner(hass_storage)
        if LEARNER_KEY in hass_storage
        else (
            Calibration(),
            None,
        )
    )
    assert dict(calib.laptop_inputs) == {}


async def test_it_can_be_tried_again_after_the_error(hass, hass_storage, freezer):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")
    result = await submit(hass, result, {})
    assert result["errors"]

    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x05"}', "pc"))
    result = await submit(hass, result, {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert dict(stored_learner(hass_storage)[0].laptop_inputs) == {"SN-A": "0x0f"}


async def test_without_a_monitor_reading_there_is_nothing_to_learn(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, NOW, monitors="unavailable")

    result = await open_step(hass, entry, "detection", "learn_inputs")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_monitors"


async def test_the_sensor_failing_while_the_form_is_open_is_an_error(
    hass, hass_storage, freezer
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    put(hass, monitors="unavailable")
    result = await submit(hass, result, {})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_monitors"}


async def test_a_monitor_that_only_appears_later_is_not_learned(
    hass, hass_storage, freezer
):
    """A new serial has no „before“: it is not a change of an input."""
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    put(hass, monitors=monitors('{"SN-A":"0x05","SN-B":"0x05","SN-C":"0x0f"}', "pc"))
    result = await submit(hass, result, {})

    assert result["errors"] == {"base": "nothing_changed"}


async def test_the_learned_input_survives_a_restart(hass, hass_storage, freezer):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")
    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x05"}', "pc"))
    await submit(hass, result, {})

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert dict(stored_learner(hass_storage)[0].laptop_inputs) == {"SN-A": "0x0f"}


# -- German texts --------------------------------------------------------------------


async def test_the_detection_steps_have_german_texts(hass, hass_storage, freezer):
    texts = await async_get_translations(hass, "de", "options", ["arbeitszeit"])
    prefix = "component.arbeitszeit.options"

    assert texts[f"{prefix}.step.init.menu_options.detection"] == "Erkennung"
    menu = f"{prefix}.step.detection.menu_options"
    assert texts[f"{menu}.relearn"] == "Neu einlernen"
    assert texts[f"{menu}.learn_inputs"] == "Laptop-Eingang einlernen"
    assert texts[f"{menu}.detection_settings"]
    for key in ("detection_mode", "base_w", "sleep_delta_w"):
        assert texts[f"{prefix}.step.detection_settings.data.{key}"]
    assert texts[f"{prefix}.step.relearn.data.part"]
    assert (
        "PC-Hardware" in texts[f"{prefix}.step.relearn.data.part"]
        or texts[f"{prefix}.step.relearn.description"]
    )
    for key in ("away_delay", "auto_stop"):
        assert texts[f"{prefix}.step.behaviour.data.{key}"]
    assert texts[f"{prefix}.step.learn_inputs.description"]
    assert (
        "kurz warten, bis die Monitore den neuen Eingang melden"
        in texts[f"{prefix}.step.learn_inputs.description"]
    )
    for error in ("nothing_changed", "no_monitors"):
        assert texts[f"{prefix}.error.{error}"]
    for reason in ("no_detection", "no_monitors"):
        assert texts[f"{prefix}.abort.{reason}"]
