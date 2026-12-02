"""Helpers for the black-box tests: set up, call services, read entities.

Entities are looked up by unique id, so the tests do not depend on the entity ids
HA derives from the (translated) names.
"""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from ._store_data import KEY

DOMAIN = "arbeitszeit"
HOLIDAY_URL = "https://feiertage-api.de/api/"
BERLIN = ZoneInfo("Europe/Berlin")


def local(text: str) -> datetime:
    """'2026-12-07 08:00' as Berlin wall time."""
    return datetime.fromisoformat(text).replace(tzinfo=BERLIN)


async def setup(
    hass: HomeAssistant, freezer, now: str = "2026-12-07 08:00", language: str = "en"
) -> MockConfigEntry:
    """Freeze the clock at Berlin local `now`, then set the integration up."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config.language = language
    freezer.move_to(local(now))
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def move_to(hass: HomeAssistant, freezer, now: str) -> None:
    """Advance the frozen clock to Berlin local `now` and let timers fire."""
    moment = local(now)
    freezer.move_to(moment)
    async_fire_time_changed(hass, moment)
    await hass.async_block_till_done()


async def call(hass: HomeAssistant, service: str, **data):
    """Call `arbeitszeit.<service>` and return its response."""
    return await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=True
    )


def entity_id(entry: MockConfigEntry, hass: HomeAssistant, platform: str, key: str):
    return er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )


def state(
    hass: HomeAssistant, entry: MockConfigEntry, key: str, platform: str = "sensor"
) -> State:
    eid = entity_id(entry, hass, platform, key)
    assert eid is not None, f"no {platform} with key {key!r}"
    found = hass.states.get(eid)
    assert found is not None, f"{eid} has no state"
    return found


def hours(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> float:
    return float(state(hass, entry, key).state)


async def finish_flow(hass: HomeAssistant, result: dict) -> dict:
    """Accept the defaults of every remaining form step of a config flow."""
    while result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    return result


def serve_holidays(mock, years: dict[int, dict | list | int | str]) -> None:
    """Replace what the holiday API answers (the HTTP boundary is the only mock).

    A dict/list is served as JSON, an int as that HTTP status, a str as a body
    that is not JSON. Every other year answers 503.
    """
    mock.clear_requests()
    for year, answer in years.items():
        url = f"{HOLIDAY_URL}?jahr={year}&nur_land=BY"
        if isinstance(answer, int):
            mock.get(url, status=answer)
        elif isinstance(answer, str):
            mock.get(url, text=answer)
        else:
            mock.get(url, json=answer)
    mock.get(re.compile(re.escape(HOLIDAY_URL) + ".*"), status=503)


def holiday_requests(mock) -> list[tuple[str, str]]:
    """(year, state) of every request made to the holiday API, in order."""
    return [(c[1].query["jahr"], c[1].query["nur_land"]) for c in mock.mock_calls]


def targets(hass: HomeAssistant, entry: MockConfigEntry) -> list[float]:
    """Target hours Mo..So of the current week, from the week overview."""
    days = state(hass, entry, "week_overview").attributes["tage"]
    return [d["soll_h"] for d in days]


def nothing_stored(hass_storage: dict) -> None:
    """The file holds no user entries (setup itself only stores schedule and start)."""
    data = hass_storage[KEY]["data"]
    for name in ("sessions", "absences", "adjustments", "bookings"):
        assert data[name] == [], name
