from __future__ import annotations

from ._detect import (
    at,
    exactly,
    put,
    real_sessions,
    run_to,
    setup_detection,
    span,
    utc,
)
from ._helpers import DOMAIN
from ._store_data import KEY, file_of, populated


async def restart(hass, entry, freezer, when: str, **states) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, when)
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
    assert entry.runtime_data.engine.snapshot.state.value == "working"

    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")
    (done,) = exactly(real_sessions(hass_storage), 1)
    assert span(done) == (utc("08:02"), utc("12:00"))


async def test_the_open_session_survives_in_the_store(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "09:00")
    assert await hass.config_entries.async_unload(entry.entry_id)

    (running,) = exactly(real_sessions(hass_storage), 1)
    assert (running["start"], running["end"]) == (utc("08:02"), None)
    assert hass.config_entries.async_get_entry(entry.entry_id).domain == DOMAIN


async def test_a_detected_session_open_at_the_upgrade_becomes_a_real_one(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "09:00")
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass_storage[KEY]["data"]["sessions"] = []

    await restart(hass, entry, freezer, "09:10")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")

    (done,) = exactly(real_sessions(hass_storage), 1)
    assert span(done) == (utc("08:02"), utc("12:00"))
    assert done["source"] == "detected"


async def test_a_manual_session_open_before_the_detection_is_adopted(
    hass, hass_storage, freezer
):
    data = populated()
    data["sessions"] = [{**data["sessions"][0], "end": None, "source": "manual"}]
    data["sessions"][0].update(id="m1", start=utc("07:30"), breaks=[])
    del data["snapshot"]
    hass_storage[KEY] = file_of(data)
    entry = await setup_detection(hass, freezer)

    assert entry.runtime_data.engine.snapshot.open_session_id == "m1"
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")
    (done,) = exactly(real_sessions(hass_storage), 1)
    assert span(done) == (utc("07:30"), utc("12:00"))
