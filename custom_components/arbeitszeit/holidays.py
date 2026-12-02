"""Public holidays from feiertage-api.de, cached per year in the store.

Only the year and the state are sent, nothing about the user. A failed or
unusable answer never raises: the cached payload of that year stays in use.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING, Any

from aiohttp import ClientError, ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import HOLIDAY_API_URL, HOLIDAY_STATE

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT = ClientTimeout(total=10)

type Payload = dict[str, dict[str, str]]


def parse_payload(raw: Any) -> Payload | None:
    """The API's `{name: {datum, hinweis}}` object, or None if unusable or empty."""
    if not isinstance(raw, dict) or not raw:
        return None
    payload: Payload = {}
    for name, entry in raw.items():
        if not isinstance(entry, dict):
            return None
        try:
            date.fromisoformat(entry["datum"])
        except KeyError, TypeError, ValueError:
            return None
        hint = entry.get("hinweis")
        payload[str(name)] = {
            "datum": entry["datum"],
            "hinweis": hint if isinstance(hint, str) else "",
        }
    return payload


async def async_fetch_year(hass: HomeAssistant, year: int) -> Payload | None:
    """The holidays of `year` in the configured state, or None on any failure."""
    try:
        async with async_get_clientsession(hass).get(
            HOLIDAY_API_URL,
            params={"jahr": str(year), "nur_land": HOLIDAY_STATE},
            timeout=REQUEST_TIMEOUT,
        ) as response:
            response.raise_for_status()
            raw = await response.json(content_type=None)
    except (ClientError, TimeoutError, ValueError) as err:
        _LOGGER.warning("Could not fetch the holidays of %s: %s", year, err)
        return None
    payload = parse_payload(raw)
    if payload is None:
        _LOGGER.warning("The holiday answer for %s is not usable", year)
    return payload
