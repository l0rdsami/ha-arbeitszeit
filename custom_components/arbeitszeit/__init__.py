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
from .entity import remove_stale
from .export import async_register_view
from .notifier import Notifier
from .panel import (
    async_register_cards,
    async_register_panel,
    async_remove_panel,
)
from .reports import Reporter
from .runtime import Runtime, calendar_enabled
from .services import async_register_services
from .store import ArbeitszeitStore, StoreError, async_remove_files
from .websocket import async_register_commands

_LOGGER = logging.getLogger(__name__)

type ArbeitszeitConfigEntry = ConfigEntry[Runtime]


PLATFORMS = ["sensor", "binary_sensor", "switch", "button", "calendar"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_register_services(hass)
    async_register_commands(hass)
    async_register_view(hass)
    await async_register_cards(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ArbeitszeitConfigEntry) -> bool:
    store = ArbeitszeitStore(hass)
    try:
        await store.async_load()
    except StoreError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key=err.reason
        ) from err
    runtime = Runtime(hass, entry, store)
    entry.runtime_data = runtime
    await runtime.async_initialise()
    remove_stale(hass, entry, "select", ("session",))
    notifier = Notifier(hass, entry, runtime)
    notifier.start()
    entry.async_on_unload(notifier.stop)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if runtime.engine is not None:
        await runtime.engine.async_start()
        notifier.resume_live()

    reporter = Reporter(entry, runtime)
    reporter.start()
    entry.async_on_unload(reporter.stop)

    @callback
    def _tick(_now: datetime) -> None:
        runtime.refresh()

    entry.async_on_unload(
        async_track_time_interval(
            hass, _tick, timedelta(seconds=UPDATE_INTERVAL_SECONDS)
        )
    )

    @callback
    def _check_holidays(_now: datetime | None = None) -> None:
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
    runtime = entry.runtime_data
    if runtime.engine is not None:
        await runtime.engine.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry
) -> None:
    await async_remove_files(hass)
