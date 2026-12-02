"""Service handlers. STUB (tests-first commit): registers the services as no-ops."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import ServiceCall, SupportsResponse

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

SERVICES = (
    "start",
    "stop",
    "discard_current",
    "add_session",
    "edit_session",
    "delete_session",
    "add_absence",
    "delete_absence",
    "adjust_balance",
    "set_booking",
    "delete_booking",
    "edit_einsatz",
)


async def _noop(call: ServiceCall) -> dict:
    return {}


def async_register_services(hass: HomeAssistant) -> None:
    for name in SERVICES:
        hass.services.async_register(
            DOMAIN, name, _noop, supports_response=SupportsResponse.OPTIONAL
        )
