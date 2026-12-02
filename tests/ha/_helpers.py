"""Helpers for the black-box tests: set up, call services, read entities.

Entities are looked up by unique id, so the tests do not depend on the entity ids
HA derives from the (translated) names.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

DOMAIN = "arbeitszeit"
BERLIN = ZoneInfo("Europe/Berlin")


def local(text: str) -> datetime:
    """'2026-12-07 08:00' as Berlin wall time."""
    return datetime.fromisoformat(text).replace(tzinfo=BERLIN)


async def setup(
    hass: HomeAssistant, freezer, now: str = "2026-12-07 08:00", language: str = "en"
) -> MockConfigEntry:
    """Freeze the clock at Berlin local `now`, then set the integration up."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config.language = language
    freezer.move_to(local(now))
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def move_to(hass: HomeAssistant, freezer, now: str) -> None:
    """Advance the frozen clock to Berlin local `now` and let timers fire."""
    moment = local(now)
    freezer.move_to(moment)
    async_fire_time_changed(hass, moment)
    await hass.async_block_till_done()


async def call(hass: HomeAssistant, service: str, **data):
    """Call `arbeitszeit.<service>` and return its response."""
    return await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=True
    )


def entity_id(entry: MockConfigEntry, hass: HomeAssistant, platform: str, key: str):
    return er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )


def state(
    hass: HomeAssistant, entry: MockConfigEntry, key: str, platform: str = "sensor"
) -> State:
    eid = entity_id(entry, hass, platform, key)
    assert eid is not None, f"no {platform} with key {key!r}"
    found = hass.states.get(eid)
    assert found is not None, f"{eid} has no state"
    return found


def hours(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> float:
    return float(state(hass, entry, key).state)
