"""Persistent storage (stub; implemented in the next commit)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .core.model import StoreData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

STORAGE_KEY = "arbeitszeit.data"
STORAGE_VERSION = 1
STORAGE_MINOR_VERSION = 1


class StoreVersionError(Exception):
    """The stored data is newer than this version of the integration."""


class ArbeitszeitStore:
    def __init__(self, hass: HomeAssistant) -> None:
        self.data = StoreData()

    async def async_load(self) -> None:
        return None

    async def async_save(self) -> None:
        return None

    def schedule_save(self) -> None:
        return None

    async def async_flush(self) -> None:
        return None


async def async_has_data(hass: HomeAssistant) -> bool:
    return False


async def async_archive(hass: HomeAssistant) -> str:
    """Move the stored data to a dated backup key and return that key."""
    return ""
