"""PR 10: restore after an HA restart (IMPLEMENTATION §5.6).

Unloading the entry stands for the restart: the snapshot and the timers are
written, the clock runs on while nothing is loaded, then the entry is set up
again with the sensors as they are by then.
"""

from __future__ import annotations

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
from ._helpers import DOMAIN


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
