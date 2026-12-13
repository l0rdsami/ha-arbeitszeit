from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from ._helpers import DOMAIN, local
from ._store_data import KEY

LEARNER_KEY = "arbeitszeit.learner"
DAY = "2026-12-07"

ENTITY = {
    "presence": "binary_sensor.test_desk_presence",
    "pc_online": "binary_sensor.test_pc_online",
    "pc_agent": "binary_sensor.test_pc_agent",
    "power": "sensor.test_desk_power",
    "laptop": "device_tracker.test_laptop",
    "person": "person.test_user",
    "monitors": "sensor.test_monitors",
    "amp": "media_player.test_amp",
    "amp_music": "media_player.test_amp_music",
    "einsatz_alarm": "binary_sensor.test_einsatz_aktiv",
    "einsatz_end": "binary_sensor.test_einsatzende",
}
OPTIONS = {
    "presence": ENTITY["presence"],
    "pc_online": ENTITY["pc_online"],
    "pc_agent": ENTITY["pc_agent"],
    "power": ENTITY["power"],
    "laptop_tracker": ENTITY["laptop"],
    "person": ENTITY["person"],
    "monitors": ENTITY["monitors"],
    "amp": ENTITY["amp"],
    "amp_music": ENTITY["amp_music"],
}
LIVE_EVENTS = (
    "started",
    "left_desk",
    "resumed",
    "break_question",
    "break_answered",
    "stopped",
    "discarded",
)

IDLE_WORLD: dict[str, Any] = {
    "presence": "off",
    "pc_online": "off",
    "pc_agent": "off",
    "power": "41.0",
    "laptop": "home",
    "person": "home",
    "amp": "off",
    "amp_music": "idle",
    "einsatz_alarm": "off",
    "einsatz_end": "off",
}


def put(hass: HomeAssistant, **states: Any) -> None:
    for key, value in states.items():
        attributes: dict[str, Any] = {}
        if isinstance(value, tuple):
            value, attributes = value
        hass.states.async_set(ENTITY[key], value, attributes)


def monitors(inputs: str, kvm: str) -> str:
    return json.dumps({**json.loads(inputs), "kvm": kvm})


async def setup_detection(
    hass: HomeAssistant,
    freezer,
    now: str = f"{DAY} 07:50",
    options: dict[str, Any] | None = None,
    **states: Any,
) -> MockConfigEntry:
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config.language = "en"
    freezer.move_to(local(now))
    put(hass, **{**IDLE_WORLD, **states})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Arbeitszeit", options={**OPTIONS, **(options or {})}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _moment(when: str | datetime):
    if isinstance(when, datetime):
        return when
    return local(when if len(when) > 5 else f"{DAY} {when}")


async def run_to(hass: HomeAssistant, freezer, when: str, step: int = 60) -> None:
    target = _moment(when)
    while (now := dt_util.utcnow()) < target:
        moment = min(now + timedelta(seconds=step), target)
        freezer.move_to(moment)
        async_fire_time_changed(hass, moment)
        await hass.async_block_till_done()


FINE = timedelta(minutes=10)
COARSE_STEP = 600


async def advance(hass: HomeAssistant, freezer, when: str | datetime) -> None:
    target = _moment(when)
    now = dt_util.utcnow()
    if target - now > 2 * FINE + timedelta(minutes=10):
        await run_to(hass, freezer, now + FINE)
        await run_to(hass, freezer, target - FINE, step=COARSE_STEP)
    await run_to(hass, freezer, target)


async def at(hass: HomeAssistant, freezer, when: str, **states: Any) -> None:
    await advance(hass, freezer, when)
    put(hass, **states)
    await hass.async_block_till_done()


async def simulate_day(
    hass: HomeAssistant, freezer, until: str = "17:10", options: dict | None = None
):
    entry = await setup_detection(hass, freezer, options=options)
    for when, states in (
        ("08:00", {"presence": "on", "power": "160.0"}),
        ("10:00", {"presence": "off"}),
        ("10:30", {"presence": "on"}),
        ("12:00", {"presence": "off"}),
        ("14:00", {"presence": "on"}),
        ("16:00", {"presence": "off"}),
    ):
        if _moment(when) > _moment(until):
            break
        await at(hass, freezer, when, **states)
    await advance(hass, freezer, until)
    return entry


def shadow_sessions(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"].get("shadow_sessions", [])


def real_sessions(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["sessions"]


def utc(when: str) -> str:
    return _moment(when).astimezone(dt_util.UTC).isoformat()


def span(item: dict) -> tuple[str, str | None]:
    return item["start"], item["end"]


def exactly(items, count):
    assert len(items) == count, f"expected {count}, got {len(items)}: {items!r}"
    return items
