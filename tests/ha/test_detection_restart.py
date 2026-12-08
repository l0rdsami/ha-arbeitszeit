"""PR 10: restore after an HA restart (IMPLEMENTATION §5.6).

Unloading the entry stands for the restart: the snapshot and the timers are
written, the clock runs on while nothing is loaded, then the entry is set up
again with the sensors as they are by then.
"""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import async_capture_events

from ._detect import (
    at,
    exactly,
    put,
    run_to,
    setup_detection,
    shadow_sessions,
    span,
    utc,
)
from ._helpers import DOMAIN, state


async def restart(hass, entry, freezer, when: str, **states) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, when)  # downtime: nothing is listening
    put(hass, **states)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_a_running_session_continues_across_a_restart(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "09:00")

    await restart(hass, entry, freezer, "09:10")
    # the detection itself is "unbekannt" while the power window refills
    assert entry.runtime_data.engine.snapshot.state.value == "working"

    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")
    # one session from the first start, not a second one from the restart
    (done,) = exactly(shadow_sessions(hass_storage), 1)
    assert span(done) == (utc("08:02"), utc("12:00"))


async def test_an_auto_stop_that_fell_into_the_downtime_closes_at_the_departure(
    hass, hass_storage, freezer
):
    reviews = async_capture_events(hass, "arbeitszeit_shadow_review")
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "12:20")  # asked since 12:05, auto-stop due 13:05
    assert reviews == []

    await restart(hass, entry, freezer, "13:30")

    (done,) = exactly(shadow_sessions(hass_storage), 1)
    # at the original away time, not at the boot time 13:30
    assert span(done) == (utc("08:02"), utc("12:00"))
    assert state(hass, entry, "status").state == "inaktiv"
    assert len(reviews) == 1


async def test_a_start_debounce_that_fell_into_the_downtime_does_not_open_blindly(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:03")  # in use since 08:02, debounce due 08:04
    assert shadow_sessions(hass_storage) == []

    # the person left while HA was down: the old debounce must not open a session
    await restart(hass, entry, freezer, "08:30", presence="off")
    await run_to(hass, freezer, "09:00")

    assert shadow_sessions(hass_storage) == []
    assert state(hass, entry, "status").state == "inaktiv"


async def test_a_start_debounce_that_fell_into_the_downtime_is_not_back_dated(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:03")

    # still at the desk after the restart: the power window is empty again, so
    # "in use" is unknown for 2 minutes and the stale debounce is dropped
    await restart(hass, entry, freezer, "08:30")
    await run_to(hass, freezer, "08:40")

    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert running["start"] == utc("08:32")  # a fresh start, 2-min window later


async def test_the_open_shadow_session_survives_in_the_store(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "09:00")
    assert await hass.config_entries.async_unload(entry.entry_id)

    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert (running["start"], running["end"]) == (utc("08:02"), None)
    assert hass.config_entries.async_get_entry(entry.entry_id).domain == DOMAIN
