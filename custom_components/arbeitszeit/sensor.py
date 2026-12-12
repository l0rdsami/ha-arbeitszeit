"""Sensors: today / week / month, balance, bookings difference, status."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfPower, UnitOfTime

from .core.model import DetectionMode, TrackerState
from .engine import signal_values
from .entity import ArbeitszeitEntity, DetectionEntity, remove_stale

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry
    from .core.ledger import PeriodFigures
    from .core.model import Session
    from .runtime import Summary

STATUS_OPTIONS = ["inaktiv", "arbeitet", "weg", "nachfrage", "einsatz"]
VERDICTS = ["arbeit", "pc_aktiv", "unbekannt", "keine_arbeit"]
DETECTION_KEYS = ("detection", "base_load", "sleep_delta", "shadow_open_reviews")
TRACKER_STATUS = {
    TrackerState.WORKING: "arbeitet",
    TrackerState.AWAY: "weg",
    TrackerState.ASKING: "nachfrage",
}


def h(value: timedelta) -> float:
    """Hours, rounded to 4 decimals (0.36 s) for display."""
    return round(value.total_seconds() / 3600, 4)


def _period(p: PeriodFigures) -> dict[str, float]:
    return {
        "worked": h(p.worked),
        "credit": h(p.credit),
        "target": h(p.target),
        "delta": h(p.delta),
    }


def _day(s: Summary) -> dict[str, float]:
    t = s.today
    return {
        "worked": h(t.worked),
        "credit": h(t.credit),
        "target": h(t.target),
        "delta": h(t.delta),
    }


def _calls(sessions: list[Session]) -> list[dict[str, Any]]:
    return [
        {
            "id": c.id,
            "start": c.start.astimezone(UTC).isoformat(),
            "end": c.end.astimezone(UTC).isoformat() if c.end else None,
        }
        for c in sessions
    ]


def _week_days(s: Summary) -> list[dict[str, Any]]:
    def opt(value: timedelta | None) -> float | None:
        return None if value is None else h(value)

    return [
        {
            "datum": d.day.isoformat(),
            "gearbeitet_h": h(d.worked),
            "einsatz_angerechnet_h": h(d.credit),
            "soll_h": h(d.target),
            "gebucht_h": opt(d.booked),
            "abweichung_h": opt(d.diff),
        }
        for d in s.week_days
    ]


@dataclass(frozen=True, kw_only=True)
class ArbeitszeitSensorDescription(SensorEntityDescription):
    value: Callable[[Summary], Any]
    attributes: Callable[[Summary], dict[str, Any]] | None = None


def _hours_description(key, value, attributes=None, **kw):
    return ArbeitszeitSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=2,
        value=value,
        attributes=attributes,
        **kw,
    )


DESCRIPTIONS = [
    ArbeitszeitSensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
        value=lambda s: (
            "einsatz"
            if s.einsatz_running
            else TRACKER_STATUS.get(
                s.tracker_state, "arbeitet" if s.open_session else "inaktiv"
            )
        ),
        attributes=lambda s: {
            "sitzung_beginn": s.open_session.start.astimezone(UTC).isoformat()
            if s.open_session
            else None,
            "weg_seit": s.away_since.astimezone(UTC).isoformat()
            if s.away_since
            else None,
        },
    ),
    _hours_description("today", lambda s: h(s.today.credited), _day),
    _hours_description("week", lambda s: h(s.week.credited), lambda s: _period(s.week)),
    _hours_description(
        "month", lambda s: h(s.month.credited), lambda s: _period(s.month)
    ),
    _hours_description("target_today", lambda s: h(s.today.target)),
    _hours_description("einsatz_today", lambda s: h(s.today.einsatz)),
    _hours_description(
        "einsatz_credited_today",
        lambda s: h(s.today.credit),
        lambda s: {
            "anrechnungstag_fehlt": _calls(s.needs_credit_day),
            "manuell_zu_behandeln": _calls(s.needs_manual),
        },
    ),
    _hours_description("balance", lambda s: h(s.balance)),
    _hours_description("balance_incl_today", lambda s: h(s.balance_incl_today)),
    _hours_description(
        "week_overview",
        lambda s: h(s.week.credited),
        lambda s: {"tage": _week_days(s)},
    ),
    _hours_description(
        "booked_diff_week",
        lambda s: h(s.booked_diff_week),
        lambda s: {"tage_ohne_buchung": s.days_without_booking},
    ),
    _hours_description("booked_diff_total", lambda s: h(s.booked_diff_total)),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    async_add_entities(ArbeitszeitSensor(runtime, d) for d in DESCRIPTIONS)
    engine = runtime.engine
    if engine is None:
        remove_stale(hass, entry, "sensor", DETECTION_KEYS)
        return
    entities: list[ArbeitszeitEntity] = [
        DetectionSensor(runtime),
        CalibrationSensor(runtime, "base_load", lambda c: c.base_w),
        CalibrationSensor(runtime, "sleep_delta", lambda c: c.sleep_delta_w),
    ]
    if engine.mode is DetectionMode.SHADOW:
        entities.append(OpenReviewsSensor(runtime))
    else:
        remove_stale(hass, entry, "sensor", ("shadow_open_reviews",))
    async_add_entities(entities)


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
    """What the detection sees right now, and why (diagnostic)."""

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
            return {"gruende": list(engine.extra_reasons), "signale": {}}
        return {
            "gruende": [*ev.reasons, *engine.extra_reasons],
            "signale": signal_values(ev.signals),
            "leistung_w": ev.adjusted_w,
            "grundlast_w": ev.baseline_w,
            "modus": engine.mode.value,
        }


class CalibrationSensor(DetectionEntity, SensorEntity):
    """A learned power value (diagnostic)."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 1

    def __init__(self, runtime, key: str, value) -> None:
        super().__init__(runtime, key)
        self._value = value

    @property
    def native_value(self):
        return self._value(self.runtime.engine.calib)


class OpenReviewsSensor(DetectionEntity, SensorEntity):
    """Detected sessions waiting for „Stimmt“ / „Stimmt nicht“."""

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "shadow_open_reviews")

    @property
    def native_value(self):
        return len(self.runtime.open_reviews())

    @property
    def extra_state_attributes(self):
        return {"sitzungen": self.runtime.open_reviews()}
