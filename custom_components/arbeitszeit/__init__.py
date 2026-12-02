"""Arbeitszeit: work-time tracking for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import DOMAIN
from .services import async_register_services
from .store import ArbeitszeitStore, StoreNewerError, StoreUnreadableError

type ArbeitszeitConfigEntry = ConfigEntry[ArbeitszeitStore]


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
    entry.runtime_data = store
    async_register_services(hass)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry
) -> bool:
    """Unload a config entry; pending writes are flushed first."""
    await entry.runtime_data.async_flush()
    return True
