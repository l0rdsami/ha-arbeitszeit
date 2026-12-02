"""Switch: on while a work session is open; toggling starts or stops one."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity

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
    async_add_entities([TrackingSwitch(entry.runtime_data)])


class TrackingSwitch(ArbeitszeitEntity, SwitchEntity):
    def __init__(self, runtime) -> None:
        super().__init__(runtime, "tracking")

    @property
    def is_on(self) -> bool:
        return self.runtime.summary.open_session is not None

    async def async_turn_on(self, **kwargs: Any) -> None:
        if not self.is_on:
            await self.runtime.start()

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.is_on:
            await self.runtime.stop()
