from typing import TYPE_CHECKING

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.core import ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .core.model import AbsenceKind, SessionKind
from .export import PERIODS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

Opt, Req = vol.Optional, vol.Required
NOTE = {Opt("note", default=""): cv.string}
SESSION_ID = {Req("session_id"): cv.string}
RECEIPT = {Opt("receipt", default=False): cv.boolean}
DATE = {Req("date"): cv.date}


def _choice(enum: type) -> vol.All:
    return vol.All(vol.In([k.value for k in enum]), enum)


SERVICES: dict[str, dict] = {
    "start": {Opt("start_time"): cv.datetime},
    "stop": {Opt("end_time"): cv.datetime},
    "discard_current": {},
    "add_session": {
        **DATE,
        Req("start"): cv.time,
        Req("end"): cv.time,
        Opt("end_date"): cv.date,
        Opt("kind", default=SessionKind.WORK.value): _choice(SessionKind),
        **NOTE,
    },
    "edit_session": {
        **SESSION_ID,
        Opt("start"): cv.datetime,
        Opt("end"): cv.datetime,
        Opt("note"): cv.string,
        **RECEIPT,
    },
    "delete_session": {**SESSION_ID, **RECEIPT},
    "add_absence": {
        Req("start_date"): cv.date,
        Req("end_date"): cv.date,
        Req("kind"): _choice(AbsenceKind),
        Opt("force", default=False): cv.boolean,
        **NOTE,
        **RECEIPT,
    },
    "import_absence_mail": {
        Req("calendar"): cv.string,
        Opt("content_transfer_encoding", default=""): cv.string,
    },
    "delete_absence": {**DATE, Opt("whole_range", default=False): cv.boolean},
    "delete_adjustment": {Req("id"): cv.string},
    "adjust_balance": {
        Req("hours"): cv.string,
        Req("reason"): cv.string,
        Opt("date"): cv.date,
    },
    "set_booking": {**DATE, Req("hours"): cv.string, **NOTE},
    "delete_booking": DATE,
    "set_office_hours": {
        **DATE,
        Req("hours"): cv.string,
        Opt("force", default=False): cv.boolean,
        Opt("replaces"): _choice(AbsenceKind),
    },
    "delete_office_hours": DATE,
    "export": {
        Req("period"): vol.In(PERIODS),
        Opt("from"): cv.date,
        Opt("to"): cv.date,
    },
    "confirm_einsatz": {Req("alarm_time"): cv.datetime},
    "edit_einsatz": {
        **SESSION_ID,
        Opt("no_credit"): cv.boolean,
        Opt("employer_credit_hours"): cv.string,
        Opt("credit_next_day"): cv.boolean,
        Opt("clear_employer_credit", default=False): cv.boolean,
        **RECEIPT,
    },
}


async def _handle(call: ServiceCall):
    entries = call.hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return await getattr(entries[0].runtime_data, call.service)(**call.data)


def async_register_services(hass: HomeAssistant) -> None:
    for name, fields in SERVICES.items():
        hass.services.async_register(
            DOMAIN,
            name,
            _handle,
            schema=vol.Schema(fields),
            supports_response=SupportsResponse.OPTIONAL,
        )
