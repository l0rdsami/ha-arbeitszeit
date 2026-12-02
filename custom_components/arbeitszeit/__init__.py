"""Arbeitszeit: work-time tracking for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .store import ArbeitszeitStore


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Arbeitszeit from a config entry."""
    entry.runtime_data = ArbeitszeitStore(hass)
    await entry.runtime_data.async_load()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return True
