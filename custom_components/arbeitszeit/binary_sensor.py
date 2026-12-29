from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import DetectionEntity, remove_stale

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    remove_stale(hass, entry, "binary_sensor", ("start_ok",))
    if runtime.engine is None:
        remove_stale(hass, entry, "binary_sensor", ("laptop_work",))
        return
    async_add_entities([LaptopWork(runtime)])


class LaptopWork(DetectionEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "laptop_work")

    @property
    def is_on(self) -> bool | None:
        ev = self.runtime.engine.last
        return None if ev is None else ev.signals.laptop_in_use
