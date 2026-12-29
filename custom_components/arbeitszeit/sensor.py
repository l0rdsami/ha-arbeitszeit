from dataclasses import dataclass
from datetime import UTC
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfTime

from .engine import signal_values
from .entity import ArbeitszeitEntity, DetectionEntity, remove_stale
from .runtime import hours as h
from .runtime import open_weeks

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry
    from .core.ledger import PeriodFigures
    from .runtime import Summary

STATUS_OPTIONS = ["inaktiv", "arbeitet", "weg", "nachfrage", "einsatz"]
VERDICTS = ["arbeit", "pc_aktiv", "unbekannt", "keine_arbeit"]
REMOVED = (
    "balance",
    "balance_incl_today",
    "target_today",
    "einsatz_today",
    "einsatz_credited_today",
    "week_overview",
    "booked_diff_week",
    "booked_diff_total",
    "base_load",
    "sleep_delta",
)


def period(p: PeriodFigures) -> dict[str, float]:
    keys = ("worked", "credit", "estimated", "target")
    return {k: h(getattr(p, k)) for k in keys}


def _month(s: Summary) -> dict[str, Any]:
    return {
        "worked": h(s.month.worked),
        "credit": h(s.month.credit),
        "estimated": h(s.month.estimated),
        "abwesenheiten": s.month_absences,
        "offene_wochen": open_weeks(s.month_open),
    }


def iso(moment) -> str | None:
    return moment.astimezone(UTC).isoformat() if moment else None


@dataclass(frozen=True, kw_only=True)
class ArbeitszeitSensorDescription(SensorEntityDescription):
    value: Callable[[Summary], Any]
    attributes: Callable[[Summary], dict[str, Any]] | None = None


def _hours_description(key, value, attributes=None):
    return ArbeitszeitSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=2,
        value=value,
        attributes=attributes,
    )


DESCRIPTIONS = [
    ArbeitszeitSensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
        value=lambda s: s.status,
        attributes=lambda s: {
            "sitzung_beginn": iso(s.open_session and s.open_session.start),
            "weg_seit": iso(s.away_since),
        },
    ),
    _hours_description(
        "today", lambda s: h(s.today.credited), lambda s: period(s.today)
    ),
    _hours_description("week", lambda s: h(s.week.credited), lambda s: period(s.week)),
    _hours_description("month", lambda s: h(s.month.worked), _month),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    remove_stale(hass, entry, "sensor", REMOVED)
    async_add_entities(ArbeitszeitSensor(runtime, d) for d in DESCRIPTIONS)
    engine = runtime.engine
    if engine is None:
        remove_stale(hass, entry, "sensor", ("detection",))
        return
    async_add_entities(
        [
            DetectionSensor(runtime),
        ]
    )


class ArbeitszeitSensor(ArbeitszeitEntity, SensorEntity):
    entity_description: ArbeitszeitSensorDescription

    def __init__(self, runtime, description: ArbeitszeitSensorDescription) -> None:
        super().__init__(runtime, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value(self.runtime.summary)

    @property
    def extra_state_attributes(self):
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.runtime.summary)


class DetectionSensor(DetectionEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = VERDICTS
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "detection")

    @property
    def native_value(self):
        return self.runtime.engine.verdict or "unbekannt"

    @property
    def extra_state_attributes(self):
        engine = self.runtime.engine
        ev = engine.last
        if ev is None:
            return {"gruende": engine.reasons(), "signale": {}}
        return {
            "gruende": engine.reasons(),
            "signale": signal_values(ev.signals),
            "leistung_w": ev.adjusted_w,
            "grundlast_w": ev.baseline_w,
        }
