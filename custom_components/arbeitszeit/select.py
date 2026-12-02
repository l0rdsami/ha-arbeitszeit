"""Select: picks a recent session for the edit forms (stub, PR 7)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity

from .entity import ArbeitszeitEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SessionSelect(entry.runtime_data)])


class SessionSelect(ArbeitszeitEntity, SelectEntity):
    def __init__(self, runtime) -> None:
        super().__init__(runtime, "session")

    @property
    def options(self) -> list[str]:
        return []

    @property
    def current_option(self) -> str | None:
        return None

    async def async_select_option(self, option: str) -> None:
        return None
