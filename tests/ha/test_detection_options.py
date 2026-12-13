from __future__ import annotations

from datetime import UTC, datetime

import pytest
from homeassistant.data_entry_flow import FlowResultType, InvalidData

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


async def test_pins_are_used_instead_of_the_learner_until_cleared(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, NOW)
    assert float(state(hass, entry, "base_load").state) == 41.0
    result = await open_step(hass, entry, "detection", "detection_settings")
    with pytest.raises(InvalidData):
        await submit(hass, result, {"base_w": -5})

    result = await open_step(hass, entry, "detection", "detection_settings")
    await submit(hass, result, {"base_w": 55, "sleep_delta_w": 100})
    assert entry.options["base_w"] == 55
    assert float(state(hass, entry, "base_load").state) == 55.0
    assert float(state(hass, entry, "sleep_delta").state) == 100.0

    result = await open_step(hass, entry, "detection", "detection_settings")
    shown = {str(k): k.description for k in result["data_schema"].schema}
    assert shown["base_w"]["suggested_value"] == 55
    await submit(hass, result, {})
    assert "base_w" not in entry.options
    assert float(state(hass, entry, "base_load").state) == 41.0


async def test_a_longer_away_delay_postpones_the_question(hass, hass_storage, freezer):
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
    assert state(hass, entry, "status").state == "weg"
    engine = entry.runtime_data.engine
    assert engine.snapshot.state.value == "away"
    await run_to(hass, freezer, "12:25")
    assert engine.snapshot.state.value == "asking"
    await run_to(hass, freezer, "12:55")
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


async def relearn(hass, entry, part: str) -> dict:
    result = await open_step(hass, entry, "detection", "relearn")
    assert result["type"] is FlowResultType.FORM
    return await submit(hass, result, {"part": part})


@pytest.mark.parametrize(
    ("part", "kept", "dropped"),
    [
        (
            "monitors",
            ("pc_use", "laptop_sleep", "off_samples", "sleep_samples"),
            ("monitors",),
        ),
        (
            "pc_hardware",
            ("monitors",),
            ("pc_use", "laptop_sleep", "off_samples", "sleep_samples"),
        ),
    ],
)
async def test_relearning_drops_only_that_parts_samples_and_keeps_the_values(
    hass, hass_storage, freezer, part, kept, dropped
):
    learned_file(hass_storage, *full_learner())
    entry = await setup_detection(hass, freezer, NOW)
    calib_before, full = full_learner()

    result = await relearn(hass, entry, part)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    calib, learner = stored_learner(hass_storage)
    assert {name: getattr(learner, name) for name in kept} == {
        name: getattr(full, name) for name in kept
    }
    assert all(getattr(learner, name) == () for name in dropped)
    assert calib == calib_before
    assert float(state(hass, entry, "sleep_delta").state) == 88.0


@pytest.mark.parametrize(
    ("step", "extra", "reason"),
    [
        ("relearn", None, "no_detection"),
        ("learn_inputs", None, "no_detection"),
        ("learn_inputs", {"monitors": "unavailable"}, "no_monitors"),
    ],
)
async def test_a_detection_step_without_its_inputs_aborts(
    hass, hass_storage, freezer, step, extra, reason
):
    if extra is None:
        entry = await setup(hass, freezer, "2026-12-09 10:00")
    else:
        entry = await setup_detection(hass, freezer, NOW, **extra)

    result = await open_step(hass, entry, "detection", step)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


async def agent_setup(hass, freezer, **extra):
    return await setup_detection(
        hass, freezer, NOW, pc_agent="on", monitors=MONITORS_BEFORE, **extra
    )


@pytest.mark.parametrize(
    ("reading", "inputs", "unusable"),
    [
        ('{"SN-A":"0x0f","SN-B":"0x05"}', {"SN-A": "0x0f"}, set()),
        ('{"SN-A":"0x0f","SN-B":"0x11"}', {"SN-A": "0x0f", "SN-B": "0x11"}, set()),
        ('{"SN-A":"aus","SN-B":"0x05"}', {}, {"SN-A"}),
        ('{"SN-B":"0x05"}', {}, {"SN-A"}),
    ],
)
async def test_the_input_of_each_monitor_that_changed_is_learned_and_kept(
    hass, hass_storage, freezer, reading, inputs, unusable
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")
    assert result["type"] is FlowResultType.FORM

    put(hass, monitors=monitors(reading, "pc"))
    result = await submit(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    calib, _ = stored_learner(hass_storage)
    assert dict(calib.laptop_inputs) == inputs
    assert calib.unusable_monitors == frozenset(unusable)


@pytest.mark.parametrize(
    ("reading", "error"),
    [
        (MONITORS_BEFORE, "nothing_changed"),
        (
            monitors('{"SN-A":"0x05","SN-B":"0x05","SN-C":"0x0f"}', "pc"),
            "nothing_changed",
        ),
        ("unavailable", "no_monitors"),
    ],
)
async def test_a_reading_without_a_usable_change_is_an_error_and_can_be_retried(
    hass, hass_storage, freezer, reading, error
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")

    put(hass, monitors=reading)
    result = await submit(hass, result, {})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert (
        LEARNER_KEY not in hass_storage
        or not stored_learner(hass_storage)[0].laptop_inputs
    )

    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x05"}', "pc"))
    result = await submit(hass, result, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert dict(stored_learner(hass_storage)[0].laptop_inputs) == {"SN-A": "0x0f"}


async def test_the_learned_input_is_used_at_once(hass, hass_storage, freezer):
    entry = await agent_setup(hass, freezer, presence="on", power="160.0")
    result = await open_step(hass, entry, "detection", "learn_inputs")
    put(hass, monitors=monitors('{"SN-A":"0x0f","SN-B":"0x05"}', "pc"))
    await submit(hass, result, {})
    await run_to(hass, freezer, "07:55")

    assert (
        state(hass, entry, "detection").attributes["signale"]["laptop_in_use"] is True
    )


async def test_a_monitor_going_dark_is_named_in_the_reasons(
    hass, hass_storage, freezer
):
    entry = await agent_setup(hass, freezer)
    result = await open_step(hass, entry, "detection", "learn_inputs")
    put(hass, monitors=monitors('{"SN-A":"aus","SN-B":"0x05"}', "pc"))
    await submit(hass, result, {})
    await at(hass, freezer, "07:55")

    reasons = state(hass, entry, "detection").attributes["gruende"]
    assert "Monitor SN-A nicht auswertbar" in reasons
