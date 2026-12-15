import asyncio
from datetime import datetime

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_mock_service,
)
from voluptuous import UNDEFINED

from custom_components.arbeitszeit.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.arbeitszeit.engine import PERSON_UNKNOWN_REASON
from custom_components.arbeitszeit.notifier import SEND_TIMEOUT, async_send

from ._detect import (
    ENTITY,
    at,
    exactly,
    run_to,
    setup_detection,
    simulate_day,
)
from ._helpers import local, setup, state
from ._store_data import stored
from .test_options_flow import open_step, submit

SCRIPT = "script.test_notify_people"
GATE = "sensor.test_gate"
ON = {"notify_script": SCRIPT}


async def real_script(hass) -> list:
    hass.states.async_set(GATE, "open")
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "test_notify_people": {
                    "mode": "single",
                    "sequence": [
                        {"wait_template": f"{{{{ is_state('{GATE}', 'open') }}}}"},
                        {
                            "event": "test_notified",
                            "event_data_template": {
                                "message": "{{ message }}",
                                "title": "{{ title }}",
                                "persons": "{{ persons }}",
                                "tag": "{{ data.tag | default('') }}",
                            },
                        },
                    ],
                }
            }
        },
    )
    await hass.async_block_till_done()
    return async_capture_events(hass, "test_notified")


async def settle(hass) -> None:
    await asyncio.wait_for(hass.async_block_till_done(), 5)


async def let_the_script_run(hass) -> None:
    for _ in range(100):
        await asyncio.sleep(0)


@pytest.mark.timeout(30)
async def test_sends_in_the_same_tick_all_reach_a_single_mode_script(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    entry = await setup_detection(hass, freezer, options=ON)
    hass.states.async_set(GATE, "closed")

    for message, tag in (
        ("clear_notification", "a"),
        ("clear_notification", "b"),
        ("Grundlast geändert: 41 → 61 W", ""),
    ):
        hass.async_create_task(
            async_send(hass, entry, "Arbeitszeit", message, {"tag": tag})
        )
    await let_the_script_run(hass)
    hass.states.async_set(GATE, "open")
    await settle(hass)

    assert sorted((e.data["message"], e.data["tag"]) for e in seen) == [
        ("Grundlast geändert: 41 → 61 W", ""),
        ("clear_notification", "a"),
        ("clear_notification", "b"),
    ]


async def test_the_script_gets_the_persons_and_the_texts_as_its_variables(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    await simulate_day(hass, freezer, until="09:00", options=ON)

    (question,) = exactly(seen, 1)
    assert question.data["title"] == "Arbeitszeit"
    assert ENTITY["person"] in question.data["persons"]
    assert question.data["tag"] == "arbeitszeit_session"


async def test_the_default_script_is_only_a_suggestion_so_the_field_can_be_cleared(
    hass, hass_storage, freezer
):
    hass.states.async_set("script.notify_people", "off")
    entry = await setup_detection(hass, freezer)

    result = await open_step(hass, entry, "notifications")
    (key,) = [k for k in result["data_schema"].schema if k == "notify_script"]
    assert key.description["suggested_value"] == "script.notify_people"
    assert key.default is UNDEFINED

    result = await submit(hass, result, {"notifications": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "notify_script" not in entry.options


async def test_persons_equal_to_the_configured_person_are_not_stored(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    result = await open_step(hass, entry, "notifications")

    await submit(
        hass, result, {"notify_script": SCRIPT, "notify_persons": [ENTITY["person"]]}
    )

    assert entry.options["notify_script"] == SCRIPT
    assert "notify_persons" not in entry.options


async def test_other_persons_are_stored_and_the_default_follows_the_person(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    result = await open_step(hass, entry, "notifications")
    other = "person.test_partner"
    await submit(hass, result, {"notify_script": SCRIPT, "notify_persons": [other]})
    assert entry.options["notify_persons"] == [other]

    result = await open_step(hass, entry, "notifications")
    await submit(hass, result, {"notify_script": SCRIPT, "notify_persons": []})
    assert "notify_persons" not in entry.options


async def test_without_a_person_the_default_form_saves(hass, hass_storage, freezer):
    entry = await setup(hass, freezer)
    result = await open_step(hass, entry, "notifications")

    result = await submit(hass, result, {"notifications": True})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "notify_persons" not in entry.options


UNKNOWN = PERSON_UNKNOWN_REASON


async def test_a_person_unknown_for_a_long_time_shows_in_the_reasons(
    hass, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", person="unavailable"
    )
    await run_to(hass, freezer, "07:05")
    assert UNKNOWN not in state(hass, entry, "detection").attributes["gruende"]

    await run_to(hass, freezer, "07:15")
    assert UNKNOWN in state(hass, entry, "detection").attributes["gruende"]

    hass.states.async_set(ENTITY["person"], "home")
    await run_to(hass, freezer, "07:16")
    assert UNKNOWN not in state(hass, entry, "detection").attributes["gruende"]


async def test_a_person_entity_that_does_not_exist_is_unknown_too(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer, "2026-12-07 07:00")
    hass.states.async_remove(ENTITY["person"])
    await run_to(hass, freezer, "07:15")

    assert UNKNOWN in state(hass, entry, "detection").attributes["gruende"]


async def test_the_unknown_person_is_in_the_diagnostics_too(
    hass, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", person="unavailable"
    )
    await run_to(hass, freezer, "07:15")

    data = await async_get_config_entry_diagnostics(hass, entry)

    assert UNKNOWN in data["detection"]["reasons"]


async def test_no_configured_person_means_no_such_reason(hass, hass_storage, freezer):
    entry = await setup_detection(
        hass, freezer, "2026-12-07 07:00", options={"person": ""}
    )
    await run_to(hass, freezer, "07:30")

    assert UNKNOWN not in state(hass, entry, "detection").attributes["gruende"]


async def test_a_clock_that_jumps_over_the_auto_stop_records_the_deadline_times(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")

    await run_to(hass, freezer, "15:00", step=3 * 3600)
    await run_to(hass, freezer, "15:03")

    (done,) = exactly(stored(hass_storage), 1)
    assert datetime.fromisoformat(done["start"]) == local("2026-12-07 08:02")
    assert datetime.fromisoformat(done["end"]) == local("2026-12-07 12:00")


async def test_a_timer_that_fires_a_moment_early_still_asks_at_its_deadline(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "12:04")
    engine = entry.runtime_data.engine
    assert engine.snapshot.state.value == "away"
    deadline = local("2026-12-07 12:05:00")

    freezer.move_to(local("2026-12-07 12:04:59.500"))
    engine._timers["away"]()
    engine._on_timer("away", deadline)

    assert engine.snapshot.state.value == "asking"
    assert engine.snapshot.asked_at == deadline
    log = entry.runtime_data.data.detection_log
    assert "ignored_timer" not in [e.verdict for e in log]


async def test_a_renamed_script_entity_is_still_called_by_its_config_key(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    er.async_get(hass).async_update_entity(
        SCRIPT, new_entity_id="script.renamed_notify"
    )
    entry = await setup_detection(
        hass, freezer, options={"notify_script": "script.renamed_notify"}
    )

    assert await async_send(hass, entry, "Titel", "Hallo", {"tag": "x"})
    await settle(hass)

    assert [e.data["message"] for e in seen] == ["Hallo"]


async def test_a_script_that_is_not_in_the_registry_falls_back_to_its_object_id(
    hass, hass_storage, freezer
):
    calls = async_mock_service(hass, "script", "plain_one")
    entry = await setup_detection(
        hass, freezer, options={"notify_script": "script.plain_one"}
    )

    assert await async_send(hass, entry, "Titel", "Hallo")

    assert [c.data["message"] for c in calls] == ["Hallo"]


@pytest.mark.timeout(30)
async def test_a_clear_that_is_still_running_is_awaited_by_the_unload(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    entry = await setup_detection(hass, freezer, options=ON)
    await hass.services.async_call("arbeitszeit", "start", {}, blocking=True)
    await run_to(hass, freezer, "08:30")
    seen.clear()
    hass.states.async_set(GATE, "closed")
    await hass.services.async_call("arbeitszeit", "stop", {}, blocking=True)
    await let_the_script_run(hass)

    unloading = hass.async_create_task(hass.config_entries.async_unload(entry.entry_id))
    await let_the_script_run(hass)
    assert not unloading.done()
    hass.states.async_set(GATE, "open")
    assert await unloading

    assert seen
    assert {e.data["message"] for e in seen} == {"clear_notification"}


@pytest.mark.timeout(30)
async def test_a_script_that_hangs_does_not_block_the_sends_after_it(
    hass, hass_storage, freezer
):
    seen = []

    async def script(call):
        seen.append(call.data["message"])
        if len(seen) == 1:
            freezer.tick(SEND_TIMEOUT + 1)
            await asyncio.sleep(3600)

    hass.services.async_register("script", "test_notify_people", script)
    entry = await setup_detection(hass, freezer, options=ON)

    results = await asyncio.gather(
        async_send(hass, entry, "Arbeitszeit", "first"),
        async_send(hass, entry, "Arbeitszeit", "second"),
    )

    assert results == [False, True]
    assert seen == ["first", "second"]
