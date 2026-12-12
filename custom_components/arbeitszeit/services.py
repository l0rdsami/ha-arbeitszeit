"""Service handlers of `arbeitszeit.*`: schema first, then the runtime does the work."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.core import ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .core.model import AbsenceKind, SessionKind

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .runtime import Runtime

NOTE = {vol.Optional("note", default=""): cv.string}
# without an id the form acts on the session picked in the select entity
SESSION_ID = {vol.Optional("session_id"): cv.string}


def _runtime(hass: HomeAssistant) -> Runtime:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return entries[0].runtime_data


async def _start(call: ServiceCall) -> dict[str, Any]:
    session_id = await _runtime(call.hass).start(call.data.get("start_time"))
    return {"session_id": session_id}


async def _stop(call: ServiceCall) -> dict[str, Any]:
    await _runtime(call.hass).stop(call.data.get("end_time"))
    return {}


async def _discard_current(call: ServiceCall) -> dict[str, Any]:
    await _runtime(call.hass).discard_current()
    return {}


async def _add_session(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    session_id = await _runtime(call.hass).add_session(
        d["date"],
        d["start"],
        d["end"],
        SessionKind(d["kind"]),
        d["note"],
        d.get("end_date"),
    )
    return {"session_id": session_id}


async def _edit_session(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    label = await _runtime(call.hass).edit_session(
        d.get("session_id"), d.get("start"), d.get("end"), d.get("note")
    )
    return {"session": label}


async def _delete_session(call: ServiceCall) -> dict[str, Any]:
    label = await _runtime(call.hass).delete_session(call.data.get("session_id"))
    return {"session": label}


async def _add_absence(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    return await _runtime(call.hass).add_absence(
        d["start_date"], d["end_date"], AbsenceKind(d["kind"]), d["note"], d["force"]
    )


async def _import_absence_mail(call: ServiceCall) -> dict[str, Any]:
    return await _runtime(call.hass).import_absence_mail(call.data["calendar"])


async def _delete_absence(call: ServiceCall) -> dict[str, Any]:
    await _runtime(call.hass).delete_absence(call.data["date"])
    return {}


async def _adjust_balance(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    await _runtime(call.hass).adjust_balance(d["hours"], d["reason"], d.get("date"))
    return {}


async def _set_booking(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    await _runtime(call.hass).set_booking(d["date"], d["hours"], d["note"])
    return {}


async def _delete_booking(call: ServiceCall) -> dict[str, Any]:
    await _runtime(call.hass).delete_booking(call.data["date"])
    return {}


async def _edit_einsatz(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    label = await _runtime(call.hass).edit_einsatz(
        d.get("session_id"),
        d.get("no_credit"),
        d.get("employer_credit_hours"),
        d.get("credit_next_day"),
        d["clear_employer_credit"],
    )
    return {"session": label}


async def _confirm_einsatz(call: ServiceCall) -> dict[str, Any]:
    await _runtime(call.hass).confirm_einsatz(call.data["alarm_time"])
    return {}


async def _review_shadow(call: ServiceCall) -> dict[str, Any]:
    d = call.data
    return await _runtime(call.hass).review_shadow(
        d["session_id"], d["decision"], d.get("start"), d.get("end")
    )


async def _shadow_report(call: ServiceCall) -> dict[str, Any]:
    return _runtime(call.hass).shadow_report(call.data["from"], call.data["to"])


def _schema(fields: dict) -> vol.Schema:
    return vol.Schema(fields)


# name -> (handler, schema)
SERVICES = {
    "start": (_start, _schema({vol.Optional("start_time"): cv.datetime})),
    "stop": (_stop, _schema({vol.Optional("end_time"): cv.datetime})),
    "discard_current": (_discard_current, _schema({})),
    "add_session": (
        _add_session,
        _schema(
            {
                vol.Required("date"): cv.date,
                vol.Required("start"): cv.time,
                vol.Required("end"): cv.time,
                vol.Optional("end_date"): cv.date,
                vol.Optional("kind", default=SessionKind.WORK.value): vol.In(
                    [k.value for k in SessionKind]
                ),
                **NOTE,
            }
        ),
    ),
    "edit_session": (
        _edit_session,
        _schema(
            {
                **SESSION_ID,
                vol.Optional("start"): cv.datetime,
                vol.Optional("end"): cv.datetime,
                vol.Optional("note"): cv.string,
            }
        ),
    ),
    "delete_session": (_delete_session, _schema(SESSION_ID)),
    "add_absence": (
        _add_absence,
        _schema(
            {
                vol.Required("start_date"): cv.date,
                vol.Required("end_date"): cv.date,
                vol.Required("kind"): vol.In([k.value for k in AbsenceKind]),
                vol.Optional("force", default=False): cv.boolean,
                **NOTE,
            }
        ),
    ),
    "import_absence_mail": (
        _import_absence_mail,
        _schema({vol.Required("calendar"): cv.string}),
    ),
    "delete_absence": (_delete_absence, _schema({vol.Required("date"): cv.date})),
    "adjust_balance": (
        _adjust_balance,
        _schema(
            {
                vol.Required("hours"): cv.string,
                vol.Required("reason"): cv.string,
                vol.Optional("date"): cv.date,
            }
        ),
    ),
    "set_booking": (
        _set_booking,
        _schema(
            {
                vol.Required("date"): cv.date,
                vol.Required("hours"): cv.string,
                **NOTE,
            }
        ),
    ),
    "delete_booking": (_delete_booking, _schema({vol.Required("date"): cv.date})),
    "review_shadow": (
        _review_shadow,
        _schema(
            {
                vol.Required("session_id"): cv.string,
                vol.Required("decision"): vol.In(["confirm", "correct", "reject"]),
                vol.Optional("start"): cv.datetime,
                vol.Optional("end"): cv.datetime,
            }
        ),
    ),
    "shadow_report": (
        _shadow_report,
        _schema({vol.Required("from"): cv.date, vol.Required("to"): cv.date}),
    ),
    "confirm_einsatz": (
        _confirm_einsatz,
        _schema({vol.Required("alarm_time"): cv.datetime}),
    ),
    "edit_einsatz": (
        _edit_einsatz,
        _schema(
            {
                **SESSION_ID,
                vol.Optional("no_credit"): cv.boolean,
                vol.Optional("employer_credit_hours"): cv.string,
                vol.Optional("credit_next_day"): cv.boolean,
                vol.Optional("clear_employer_credit", default=False): cv.boolean,
            }
        ),
    ),
}


def async_register_services(hass: HomeAssistant) -> None:
    """Register the domain's services once (not per config entry)."""
    for name, (handler, schema) in SERVICES.items():
        hass.services.async_register(
            DOMAIN,
            name,
            handler,
            schema=schema,
            supports_response=SupportsResponse.OPTIONAL,
        )
