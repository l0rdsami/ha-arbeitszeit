import functools
from datetime import date
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.script import blueprint_in_script
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, SIGNAL_UPDATED
from .engine import signal_values
from .export import PERIODS, SIGNED_FOR, URL
from .sensor import h, iso, period, status_of
from .texts import refusal

if TYPE_CHECKING:
    from .runtime import Runtime

FORM_BLUEPRINTS = frozenset(
    {
        "abwesenheit_eintragen",
        "sitzung_nachtragen",
        "sitzung_korrigieren",
        "saldo_korrektur",
        "gebuchte_stunden",
        "einsatz_bearbeiten",
    }
)


def _runtime(hass: HomeAssistant) -> Runtime | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


def form_scripts(hass: HomeAssistant) -> dict[str, str]:
    found: dict[str, str] = {}
    for entity_id in sorted(hass.states.async_entity_ids("script")):
        path = blueprint_in_script(hass, entity_id)
        if path and (stem := PurePosixPath(path).stem) in FORM_BLUEPRINTS:
            found.setdefault(stem, entity_id)
    return found


def _command(schema: dict):
    def wrap(handler):
        @websocket_api.websocket_command(schema)
        @websocket_api.async_response
        @functools.wraps(handler)
        async def command(
            hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
        ) -> None:
            runtime = _runtime(hass)
            if runtime is None:
                connection.send_error(
                    msg["id"], "not_loaded", "Arbeitszeit ist nicht geladen."
                )
                return
            result = await handler(hass, runtime, msg)
            if isinstance(result, tuple):
                connection.send_error(msg["id"], *result)
            else:
                connection.send_result(msg["id"], result)

        return command

    return wrap


@_command(
    {vol.Required("type"): "arbeitszeit/week", vol.Optional("week_start"): cv.date}
)
async def ws_week(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    day: date = msg.get("week_start") or runtime.today
    return {**runtime.week_view(day), "forms": form_scripts(hass)}


@_command(
    {
        vol.Required("type"): "arbeitszeit/answer_break",
        vol.Required("break_id"): cv.string,
        vol.Required("deduct"): cv.boolean,
    }
)
async def ws_answer_break(hass: HomeAssistant, runtime: Runtime, msg: dict) -> Any:
    if runtime.engine is None:
        return ("not_found", "Diese Frage ist nicht mehr offen.")
    try:
        answered = await runtime.run_action(
            lambda e: e.answer_break(msg["break_id"], msg["deduct"])
        )
    except HomeAssistantError:
        return ("save_failed", "Die Antwort konnte nicht gespeichert werden.")
    if not answered:
        return ("not_found", "Diese Frage ist nicht mehr offen.")
    return {}


@_command(
    {
        vol.Required("type"): "arbeitszeit/export",
        vol.Required("period"): vol.In(PERIODS),
        vol.Optional("from"): cv.date,
        vol.Optional("to"): cv.date,
    }
)
async def ws_export(hass: HomeAssistant, runtime: Runtime, msg: dict) -> Any:
    bounds = {k: msg[k] for k in ("from", "to") if k in msg}
    try:
        result = await runtime.export(msg["period"], **bounds)
    except HomeAssistantError as err:
        return ("export_failed", await refusal(hass, err) or "Export fehlgeschlagen.")
    name = Path(result["path"]).name
    return {"name": name, "url": async_sign_path(hass, f"{URL}/{name}", SIGNED_FOR)}


@websocket_api.websocket_command({vol.Required("type"): "arbeitszeit/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    @callback
    def changed() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {}))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_UPDATED, changed
    )
    connection.send_result(msg["id"])


def _figures(p: Any) -> dict[str, float]:
    return {f"{k}_h": v for k, v in period(p).items()}


@_command({vol.Required("type"): "arbeitszeit/summary"})
async def ws_summary(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    s = runtime.summary
    session = s.open_session
    return {
        "status": status_of(s),
        "running_since": iso(session and session.start),
        "today": _figures(s.today),
        "week": _figures(s.week),
        "balance_h": h(s.balance),
        "balance_incl_today_h": h(s.balance_incl_today),
    }


@_command({vol.Required("type"): "arbeitszeit/detection"})
async def ws_detection(hass: HomeAssistant, runtime: Runtime, msg: dict) -> Any:
    engine = runtime.engine
    if engine is None:
        return ("not_available", "Erkennung ist nicht eingerichtet.")
    ev = engine.last
    return {
        "verdict": engine.verdict or "unbekannt",
        "reasons": engine.reasons(),
        "signals": signal_values(ev.signals) if ev else {},
        "power_w": ev.adjusted_w if ev else None,
        "baseline_w": ev.baseline_w if ev else None,
    }


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    for command in (
        ws_week,
        ws_answer_break,
        ws_subscribe,
        ws_summary,
        ws_detection,
        ws_export,
    ):
        websocket_api.async_register_command(hass, command)
