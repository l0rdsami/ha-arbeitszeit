"""Arbeitszeit: work-time tracking for Home Assistant."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN,
    HOLIDAY_CHECK_INTERVAL_HOURS,
    UPDATE_INTERVAL_SECONDS,
)
from .engine import detection_signature
from .notifier import Notifier
from .panel import (
    async_register_cards,
    async_register_panel,
    async_remove_panel,
)
from .runtime import Runtime, calendar_enabled
from .services import async_register_services
from .store import ArbeitszeitStore, StoreNewerError, StoreUnreadableError
from .websocket import async_register_commands

_LOGGER = logging.getLogger(__name__)

type ArbeitszeitConfigEntry = ConfigEntry[Runtime]


PLATFORMS = ["sensor", "binary_sensor", "switch", "button", "select", "calendar"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services once, independent of config entries."""
    async_register_services(hass)
    async_register_commands(hass)
    await async_register_cards(hass)
    return True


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
    runtime = Runtime(hass, entry, store)
    entry.runtime_data = runtime
    await runtime.async_initialise()
    # before the engine: its restore may close a session, and that question must
    # not be missed (what is open now was asked before)
    notifier = Notifier(hass, entry, runtime)
    notifier.start()
    entry.async_on_unload(notifier.stop)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if runtime.engine is not None:
        await runtime.engine.async_start()
        notifier.resume_live()

    # Today's and a running session's figures move with the clock.
    @callback
    def _tick(_now: datetime) -> None:
        runtime.refresh()

    entry.async_on_unload(
        async_track_time_interval(
            hass, _tick, timedelta(seconds=UPDATE_INTERVAL_SECONDS)
        )
    )

    # Holidays: fetch now (without holding up the setup), then check daily; the
    # cache itself is only refreshed once a week.
    @callback
    def _check_holidays(_now: datetime | None = None) -> None:
        # tied to the entry: unloading cancels a fetch that is still running
        entry.async_create_background_task(
            hass, runtime.async_refresh_holidays(), "arbeitszeit holiday refresh"
        )

    _check_holidays()
    entry.async_on_unload(
        async_track_time_interval(
            hass, _check_holidays, timedelta(hours=HOLIDAY_CHECK_INTERVAL_HOURS)
        )
    )
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    await async_register_panel(hass)
    entry.async_on_unload(lambda: async_remove_panel(hass))
    return True


async def _options_updated(hass: HomeAssistant, entry: ArbeitszeitConfigEntry) -> None:
    """Options (crediting, holiday switches) change the figures at once.

    Switching the calendar view, the sensors or the shadow / live mode adds or
    removes entities and rebuilds the detection, which needs a reload (the stored
    data is untouched by it).
    """
    runtime = entry.runtime_data
    if (
        calendar_enabled(entry) != runtime.calendar_view
        or detection_signature(entry.options) != runtime.detection_signature
    ):
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    runtime.refresh()


async def async_unload_entry(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry
) -> bool:
    """Unload a config entry; pending writes are flushed first."""
    runtime = entry.runtime_data
    if runtime.engine is not None:
        await runtime.engine.async_stop()
    await runtime.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
