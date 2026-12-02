"""Button „Jetzt stoppen“: closes the open work session now."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity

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
    async_add_entities([StopNowButton(entry.runtime_data)])


class StopNowButton(ArbeitszeitEntity, ButtonEntity):
    def __init__(self, runtime) -> None:
        super().__init__(runtime, "stop_now")

    async def async_press(self) -> None:
        if self.runtime.summary.open_session is not None:
            await self.runtime.stop()
