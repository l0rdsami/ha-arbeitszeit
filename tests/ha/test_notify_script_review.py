"""PR 15 review: a real script of mode `single`, the person options, the clock.

`script.<id>` with `blocking=True` returns when the run has ended, but a script of
mode `single` drops a second run that starts meanwhile. The tests use the real
script integration with a script that waits at a gate (a state the test opens), so
two sends that overlap in time can be told from two that follow each other.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
    async_mock_service,
)
from voluptuous import UNDEFINED

from custom_components.arbeitszeit.notifier import async_send

from ._detect import (
    ENTITY,
    at,
    exactly,
    run_to,
    setup_detection,
    shadow_sessions,
    simulate_day,
)
from ._helpers import local, state
from .test_options_flow import open_step, submit

SCRIPT = "script.test_notify_people"
GATE = "sensor.test_gate"
ON = {"notify_script": SCRIPT}


async def real_script(hass) -> list:
    """The user's script: `single`, and it does something you can see (an event)."""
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
    """Wait for the sends; a run that never ends is a failure, not a hang."""
    await asyncio.wait_for(hass.async_block_till_done(), 5)


async def let_the_script_run(hass) -> None:
    for _ in range(5):
        await hass.async_block_till_done(sends=False)
        await asyncio.sleep(0)


# A regression of the serialisation hangs on the closed gate, and the frozen clock
# of `freezer` keeps asyncio's own timeouts from ever firing: the test limit is
# pytest-timeout's, which runs on the real clock.
@pytest.mark.timeout(30)
async def test_two_clears_in_one_update_both_reach_a_single_mode_script(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    await simulate_day(hass, freezer, options=ON)
    first, second = exactly(shadow_sessions(hass_storage), 2)
    seen.clear()
    hass.states.async_set(GATE, "closed")  # the first run is still going on

    await asyncio.gather(
        *(
            hass.services.async_call(
                "arbeitszeit",
                "review_shadow",
                {"session_id": s["id"], "decision": "confirm"},
                blocking=True,
            )
            for s in (first, second)
        )
    )
    await let_the_script_run(hass)
    hass.states.async_set(GATE, "open")
    await settle(hass)

    tags = sorted(
        e.data["tag"] for e in seen if e.data["message"] == "clear_notification"
    )
    assert tags == sorted(f"arbeitszeit_review_{s['id']}" for s in (first, second))


@pytest.mark.timeout(30)
async def test_a_question_and_a_notice_in_the_same_tick_are_both_delivered(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    entry = await setup_detection(hass, freezer, options=ON)
    hass.states.async_set(GATE, "closed")

    hass.bus.async_fire(
        "arbeitszeit_shadow_review",
        {"session_id": "s1", "text": "Erkannt: Mo 08:02–12:00. Stimmt das?"},
    )
    entry.async_create_background_task(
        hass,
        async_send(
            hass, entry, "Arbeitszeit: Erkennung", "Grundlast geändert: 41 → 61 W"
        ),
        "test notice",
    )
    await let_the_script_run(hass)
    hass.states.async_set(GATE, "open")
    await settle(hass)

    messages = sorted(e.data["message"] for e in seen)
    assert messages == [
        "Erkannt: Mo 08:02–12:00. Stimmt das?",
        "Grundlast geändert: 41 → 61 W",
    ]


async def test_the_script_gets_the_persons_and_the_texts_as_its_variables(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    (question,) = exactly(seen, 1)
    assert question.data["title"] == "Arbeitszeit"
    assert ENTITY["person"] in question.data["persons"]  # the configured person


# -- the notification options --------------------------------------------------------


async def test_the_default_script_is_only_a_suggestion_so_the_field_can_be_cleared(
    hass, hass_storage, freezer
):
    hass.states.async_set("script.notify_people", "off")
    entry = await setup_detection(hass, freezer)

    result = await open_step(hass, entry, "notifications")
    (key,) = [k for k in result["data_schema"].schema if k == "notify_script"]
    assert key.description["suggested_value"] == "script.notify_people"
    assert key.default is UNDEFINED

    result = await submit(hass, result, {"notifications": True})  # field cleared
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


# -- the options of older versions: the script is not loaded yet at startup ----------


async def test_old_targets_find_the_script_in_the_entity_registry(
    hass, hass_storage, freezer
):
    """HA starts the integrations in no fixed order: the script has no state yet."""
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "script", "script", "notify_people", suggested_object_id="notify_people"
    )
    assert hass.states.get("script.notify_people") is None

    entry = await setup_detection(
        hass, freezer, options={"notify_targets": ["mobile_app_test_phone"]}
    )

    assert entry.options["notify_script"] == "script.notify_people"
    assert "notify_persons" not in entry.options
    assert "notify_targets" not in entry.options


# -- a person that stays unknown -----------------------------------------------------

UNKNOWN = "Person unbekannt – Grundlast lernt nicht"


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
    from custom_components.arbeitszeit.diagnostics import (
        async_get_config_entry_diagnostics,
    )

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


# -- a coarse clock ------------------------------------------------------------------


async def test_a_clock_that_jumps_over_the_auto_stop_records_the_deadline_times(
    hass, hass_storage, freezer
):
    """One step of three hours over the 13:05 auto-stop: the session still ends at
    the moment the person left, not at the time the clock got there."""
    reviews = async_capture_events(hass, "arbeitszeit_shadow_review")
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")

    await run_to(hass, freezer, "15:00", step=3 * 3600)

    (done,) = exactly(shadow_sessions(hass_storage), 1)
    assert datetime.fromisoformat(done["start"]) == local("2026-12-07 08:02")
    assert datetime.fromisoformat(done["end"]) == local("2026-12-07 12:00")
    (review,) = exactly(reviews, 1)
    assert datetime.fromisoformat(review.data["end"]) == local("2026-12-07 12:00")


async def test_a_timer_that_fires_a_moment_early_is_stamped_with_its_deadline(
    hass, hass_storage, freezer
):
    """The question is asked at 12:05:00 even if the callback comes at 12:04:59.5.

    Without the clamp the tracker sees an early callback, ignores it and the
    question is never asked. What the timer stamps is `asked_at`.
    """
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "12:04")
    engine = entry.runtime_data.engine
    assert engine.snapshot.state.value == "away"

    freezer.move_to(local("2026-12-07 12:04:59.500"))
    async_fire_time_changed(hass, local("2026-12-07 12:05:00"))
    await hass.async_block_till_done()

    assert engine.snapshot.state.value == "asking"
    assert engine.snapshot.asked_at == local("2026-12-07 12:05:00")


# -- the script service is named after the script's config key ----------------------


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


# -- a clear belongs to the entry: unloading waits for it --------------------------


@pytest.mark.timeout(30)
async def test_a_clear_that_is_still_running_is_awaited_by_the_unload(
    hass, hass_storage, freezer
):
    seen = await real_script(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    (done,) = exactly(shadow_sessions(hass_storage), 1)
    seen.clear()
    hass.states.async_set(GATE, "closed")
    await hass.services.async_call(
        "arbeitszeit",
        "review_shadow",
        {"session_id": done["id"], "decision": "confirm"},
        blocking=True,
    )
    await let_the_script_run(hass)  # the clear is on its way, stuck at the gate

    unloading = hass.async_create_task(hass.config_entries.async_unload(entry.entry_id))
    await let_the_script_run(hass)
    assert not unloading.done()  # it waits for the clear instead of cancelling it
    hass.states.async_set(GATE, "open")
    assert await unloading

    assert [e.data["message"] for e in seen] == ["clear_notification"]
