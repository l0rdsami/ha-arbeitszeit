"""Diagnostic binary sensors of the detection: laptop in use, start condition."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import DetectionEntity, remove_stale

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry

KEYS = ("laptop_work", "start_ok")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    if runtime.engine is None:
        remove_stale(hass, entry, "binary_sensor", KEYS)
        return
    async_add_entities(
        [
            DetectionBinary(runtime, "laptop_work", "laptop_in_use"),
            DetectionBinary(runtime, "start_ok", "start_ok"),
        ]
    )


class DetectionBinary(DetectionEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime, key: str, signal: str) -> None:
        super().__init__(runtime, key)
        self._signal = signal

    @property
    def is_on(self) -> bool | None:
        ev = self.runtime.engine.last
        return None if ev is None else getattr(ev.signals, self._signal)
