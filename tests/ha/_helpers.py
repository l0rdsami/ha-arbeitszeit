import re
from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.arbeitszeit.diagnostics import (
    async_get_config_entry_diagnostics,
)

from ._store_data import KEY

DOMAIN = "arbeitszeit"
HOLIDAY_URL = "https://feiertage-api.de/api/"
BERLIN = ZoneInfo("Europe/Berlin")


def local(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=BERLIN)


async def setup(
    hass: HomeAssistant,
    freezer,
    now: str = "2026-12-07 08:00",
    language: str = "en",
    options: dict | None = None,
) -> MockConfigEntry:
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config.language = language
    freezer.move_to(local(now))
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit", options=options or {})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def move_to(hass: HomeAssistant, freezer, now: str) -> None:
    moment = local(now)
    freezer.move_to(moment)
    async_fire_time_changed(hass, moment)
    await hass.async_block_till_done()


async def call(hass: HomeAssistant, service: str, **data):
    return await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=True
    )


async def send(client, type_: str, **extra) -> dict:
    await client.send_json_auto_id({"type": type_, **extra})
    return await client.receive_json()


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


def of_today(hass: HomeAssistant, entry: MockConfigEntry, part: str) -> float:
    return state(hass, entry, "today").attributes[part]


async def loads(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    return (await async_get_config_entry_diagnostics(hass, entry))["calibration"]


async def finish_flow(hass: HomeAssistant, result: dict) -> dict:
    while result["type"] is FlowResultType.FORM:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    return result


def serve_holidays(mock, years: dict[int, dict | list | int | str]) -> None:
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
    return [(c[1].query["jahr"], c[1].query["nur_land"]) for c in mock.mock_calls]


def targets(hass: HomeAssistant, entry: MockConfigEntry) -> list[float]:
    view = entry.runtime_data.week_view(dt_util.now().date())
    return [day["target_h"] for day in view["days"]]


def nothing_stored(hass_storage: dict) -> None:
    data = hass_storage[KEY]["data"]
    for name in ("sessions", "absences", "bookings"):
        assert data[name] == [], name
