"""Helpers for the detection tests: fake sensors over a simulated day.

Everything is synthetic: made-up entity ids, made-up wattages. The world starts
"nobody at the desk, PC fully off, laptop at home, amp off, 41 W". With the
defaults of the integration (no learned values yet) the laptop counts as in use
when the 2-minute minimum power is more than 80 W above the 41 W base, and the
PC as active from 275 W.
"""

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
DAY = "2026-12-07"  # a Monday; Berlin is UTC+1 in December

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
    """Set fake sensors; a (state, attributes) tuple sets attributes too."""
    for key, value in states.items():
        attributes: dict[str, Any] = {}
        if isinstance(value, tuple):
            value, attributes = value
        hass.states.async_set(ENTITY[key], value, attributes)


def monitors(inputs: str, kvm: str) -> str:
    """The monitor sensor's state: JSON of serial -> input plus a "kvm" key."""
    return json.dumps({**json.loads(inputs), "kvm": kvm})


async def setup_detection(
    hass: HomeAssistant,
    freezer,
    now: str = f"{DAY} 07:50",
    options: dict[str, Any] | None = None,
    **states: Any,
) -> MockConfigEntry:
    """Fake sensors in their idle state (plus `states`), then set up at `now`."""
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
    """Advance the clock to `when` ('HH:MM' on DAY, or a full date and time).

    It moves in steps (default one minute) and lets every timer fire in between,
    the way a running HA would.
    """
    target = _moment(when)
    while (now := dt_util.utcnow()) < target:
        moment = min(now + timedelta(seconds=step), target)
        freezer.move_to(moment)
        async_fire_time_changed(hass, moment)
        await hass.async_block_till_done()


# Ten minutes either side of an event are run minute by minute (the 2-minute power
# window, the debounces and the question timers all work there); the quiet stretch
# between two events in steps of 10 minutes: a timer due in between fires at the
# next step instead of 10 times as many ticks that change nothing.
FINE = timedelta(minutes=10)
COARSE_STEP = 600


async def advance(hass: HomeAssistant, freezer, when: str | datetime) -> None:
    """`run_to`, but quick through long stretches in which nothing happens."""
    target = _moment(when)
    now = dt_util.utcnow()
    if target - now > 2 * FINE + timedelta(minutes=10):
        await run_to(hass, freezer, now + FINE)
        await run_to(hass, freezer, target - FINE, step=COARSE_STEP)
    await run_to(hass, freezer, target)


async def at(hass: HomeAssistant, freezer, when: str, **states: Any) -> None:
    """Run to `when`, then change the fake sensors at that very moment."""
    await advance(hass, freezer, when)
    put(hass, **states)
    await hass.async_block_till_done()


async def simulate_day(
    hass: HomeAssistant, freezer, until: str = "17:10", options: dict | None = None
):
    """Mon 7 Dec: two detected sessions, the first with a break.

    08:00 arrive (laptop draws 160 W)        -> in use from 08:02 (2-min minimum)
    10:00 leave, 10:30 back                  -> a break 10:00-10:30
    12:00 leave for good                     -> asked 12:05, closed 13:05 at 12:00
    14:00 back                               -> second session from 14:00
    16:00 leave                              -> asked 16:05, closed 17:05 at 16:00
    """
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
    """Local Berlin time on DAY as the stored UTC string."""
    return _moment(when).astimezone(dt_util.UTC).isoformat()


def span(item: dict) -> tuple[str, str | None]:
    return item["start"], item["end"]


def exactly(items, count):
    """The items, after asserting how many there are (a clear failure, no unpack)."""
    assert len(items) == count, f"expected {count}, got {len(items)}: {items!r}"
    return items
