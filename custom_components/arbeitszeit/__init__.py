"""Arbeitszeit: work-time tracking for Home Assistant."""

from __future__ import annotations

from datetime import datetime, timedelta

import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, UPDATE_INTERVAL_SECONDS
from .runtime import Runtime
from .services import async_register_services
from .store import ArbeitszeitStore, StoreNewerError, StoreUnreadableError

type ArbeitszeitConfigEntry = ConfigEntry[Runtime]

PLATFORMS = ["sensor", "switch", "button"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services once, independent of config entries."""
    async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ArbeitszeitConfigEntry) -> bool:
    """Set up Arbeitszeit from a config entry."""
    store = ArbeitszeitStore(hass)
    try:
        await store.async_load()
    except StoreNewerError as err:
        # Never overwrite data written by a newer version.
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="newer_data"
        ) from err
    except StoreUnreadableError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="unreadable_data"
        ) from err
    runtime = Runtime(hass, entry, store)
    entry.runtime_data = runtime
    await runtime.async_initialise()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Today's and a running session's figures move with the clock.
    @callback
    def _tick(_now: datetime) -> None:
        runtime.refresh()

    entry.async_on_unload(
        async_track_time_interval(
            hass, _tick, timedelta(seconds=UPDATE_INTERVAL_SECONDS)
        )
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry
) -> bool:
    """Unload a config entry; pending writes are flushed first."""
    await entry.runtime_data.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
