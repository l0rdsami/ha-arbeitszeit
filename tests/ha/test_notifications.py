from __future__ import annotations

from homeassistant.core import ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import async_mock_service

from ._detect import (
    ENTITY,
    exactly,
    real_sessions,
    run_to,
    setup_detection,
    simulate_day,
)
from .test_options_flow import open_step, submit

SCRIPT = "script.test_notify_people"
PERSON = ENTITY["person"]
OTHER_PERSON = "person.test_partner"
ON = {"notify_script": SCRIPT, "notify_persons": [PERSON]}


def phone_of(hass) -> list:
    return async_mock_service(hass, "script", "test_notify_people")


def v(call) -> dict:
    assert (call.domain, call.service) == ("script", "test_notify_people")
    return call.data


def notify_calls(hass) -> list:
    seen: list = []
    hass.bus.async_listen(
        "call_service",
        lambda e: seen.append(e.data) if e.data["domain"] == "notify" else None,
    )
    return seen


async def test_there_is_never_a_notify_call(hass, hass_storage, freezer):
    phone = phone_of(hass)
    seen = notify_calls(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert phone
    assert seen == []


async def test_without_a_script_nothing_is_pushed_anywhere(hass, hass_storage, freezer):
    phone = phone_of(hass)
    seen = notify_calls(hass)
    await simulate_day(hass, freezer, until="13:10")

    assert phone == []
    assert seen == []
    assert real_sessions(hass_storage)


async def test_the_switch_turns_the_notifications_off(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(
        hass, freezer, until="13:10", options={**ON, "notifications": False}
    )

    assert phone == []


async def test_a_script_that_fails_does_not_break_the_detection(
    hass, hass_storage, freezer, caplog
):
    async def broken(call: ServiceCall) -> None:
        raise HomeAssistantError("script is gone")

    hass.services.async_register("script", "test_notify_people", broken)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    assert real_sessions(hass_storage)
    assert "script is gone" in caplog.text


async def test_the_notifications_are_set_in_the_options(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="10:00")
    result = await open_step(hass, entry, "notifications")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "notifications"

    result = await submit(
        hass,
        result,
        {
            "notify_script": SCRIPT,
            "notify_persons": [PERSON, OTHER_PERSON],
            "notifications": True,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["notify_script"] == SCRIPT
    assert entry.options["notify_persons"] == [PERSON, OTHER_PERSON]
    assert entry.options["notifications"] is True
    await run_to(hass, freezer, "13:10")
    assert phone


async def test_the_script_choice_is_a_script_entity_and_persons_are_multiple(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    schema = result["data_schema"].schema
    (script_key,) = [k for k in schema if k == "notify_script"]
    assert schema[script_key].config["domain"] == ["script"]
    (persons_key,) = [k for k in schema if k == "notify_persons"]
    assert schema[persons_key].config["multiple"] is True
    assert schema[persons_key].config["domain"] == ["person"]


async def test_the_persons_default_to_the_configured_person(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (persons_key,) = [k for k in result["data_schema"].schema if k == "notify_persons"]
    assert persons_key.description["suggested_value"] == [PERSON]


async def test_the_script_defaults_to_notify_people_if_it_exists(
    hass, hass_storage, freezer
):
    hass.states.async_set("script.notify_people", "off")
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (script_key,) = [k for k in result["data_schema"].schema if k == "notify_script"]
    assert script_key.description["suggested_value"] == "script.notify_people"


async def test_without_notify_people_there_is_no_default_script(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (script_key,) = [k for k in result["data_schema"].schema if k == "notify_script"]
    assert not script_key.description


QUIET = {"presence": "off", "laptop": "not_home", "person": "home", "power": "61.0"}


async def test_a_calibration_notice_goes_through_the_script(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    toasts = async_mock_service(hass, "persistent_notification", "create")
    await setup_detection(hass, freezer, "2026-12-07 07:00", options=ON, **QUIET)
    await run_to(hass, freezer, "11:00")

    (notice,) = exactly(phone, 1)
    assert v(notice)["persons"] == [PERSON]
    assert v(notice)["title"] == "Arbeitszeit: Erkennung"
    assert "Grundlast geändert: 41 → 61 W" in v(notice)["message"]
    assert toasts == []


async def test_without_a_script_the_calibration_notice_is_persistent(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    toasts = async_mock_service(hass, "persistent_notification", "create")
    await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "11:00")

    (toast,) = exactly(toasts, 1)
    assert "Grundlast geändert: 41 → 61 W" in toast.data["message"]
    assert phone == []
