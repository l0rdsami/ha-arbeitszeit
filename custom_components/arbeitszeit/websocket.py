import functools
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, SIGNAL_UPDATED
from .core.model import BreakStatus, SessionKind
from .core.tracker import ANSWERS, ActionKind
from .engine import signal_values
from .export import PERIODS, SIGNED_FOR, URL
from .sensor import iso, period
from .texts import refusal

if TYPE_CHECKING:
    from .runtime import Runtime


def _runtime(hass: HomeAssistant) -> Runtime | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


def _whole(value: Any) -> int:
    if type(value) is not int:
        raise vol.Invalid("expected a whole number")
    return value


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


def _state(runtime: Runtime) -> dict[str, Any]:
    return {
        "status": runtime.status(),
        "running": runtime.running(),
        "token": runtime.token(),
        "away_since": runtime.away_clock(),
        "paused": runtime.paused(),
        "today_figures": runtime.today_figures(),
    }


@_command(
    {
        vol.Required("type"): "arbeitszeit/week",
        vol.Exclusive("week_start", "week"): vol.All(
            cv.date, vol.Range(min=date(1900, 1, 1), max=date(2999, 12, 31))
        ),
        vol.Exclusive("week_offset", "week"): vol.All(
            _whole, vol.Range(min=-5200, max=5200)
        ),
    }
)
async def ws_week(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    day: date = msg.get("week_start") or runtime.today
    day += timedelta(weeks=msg.get("week_offset", 0))
    return {**runtime.week_view(day), **_state(runtime)}


@_command({vol.Required("type"): "arbeitszeit/overview"})
async def ws_overview(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    return runtime.overview()


@_command(
    {
        vol.Required("type"): "arbeitszeit/overlaps",
        vol.Exclusive("kind", "entry"): vol.Coerce(SessionKind),
        vol.Exclusive("session_id", "entry"): cv.string,
        vol.Optional("start"): cv.datetime,
        vol.Optional("end"): cv.datetime,
        vol.Optional("confirm"): cv.boolean,
    }
)
async def ws_overlaps(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    fields = {k: v for k, v in msg.items() if k not in ("id", "type")}
    if not {"start", "session_id"} & fields.keys():
        return ("invalid_format", "start oder session_id fehlt.")
    return runtime.overlaps(**fields)


@_command(
    {
        vol.Required("type"): "arbeitszeit/start_stop",
        vol.Required("action"): vol.In(["start", "stop"]),
        vol.Required("shown"): cv.string,
    }
)
async def ws_start_stop(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    await runtime.start_stop(msg["action"], msg["shown"])
    return {}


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
        vol.Required("type"): "arbeitszeit/answer_question",
        vol.Required("answer"): vol.In([kind.value for kind in ANSWERS]),
        vol.Required("session_id"): cv.string,
        vol.Required("asked"): _whole,
    }
)
async def ws_answer_question(hass: HomeAssistant, runtime: Runtime, msg: dict) -> Any:
    if runtime.engine is None:
        return ("not_found", "Diese Frage ist nicht mehr offen.")
    kind = ActionKind(msg["answer"])
    try:
        answered = await runtime.run_action(
            lambda e: e.user_action(kind, None, msg["session_id"], msg["asked"])
        )
    except HomeAssistantError:
        return ("save_failed", "Die Antwort konnte nicht gespeichert werden.")
    if not answered:
        return ("not_found", "Diese Frage ist nicht mehr offen.")
    return {}


@_command(
    {
        vol.Required("type"): "arbeitszeit/answer_gap",
        vol.Required("session_id"): cv.string,
        vol.Required("previous_id"): vol.Any(None, cv.string),
        vol.Required("work"): cv.boolean,
    }
)
async def ws_answer_gap(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    await runtime.answer_gap(msg["previous_id"], msg["session_id"], msg["work"])
    return {}


@_command(
    {
        vol.Required("type"): "arbeitszeit/set_break",
        vol.Required("break_id"): cv.string,
        vol.Required("deduct"): cv.boolean,
        vol.Required("shown"): vol.In([status.value for status in BreakStatus]),
    }
)
async def ws_set_break(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    await runtime.set_break(msg["break_id"], msg["deduct"], msg["shown"])
    return {}


@_command(
    {
        vol.Required("type"): "arbeitszeit/save_session",
        vol.Required("session_id"): cv.string,
        vol.Optional("start"): cv.datetime,
        vol.Optional("end"): cv.datetime,
        vol.Optional("note"): cv.string,
        vol.Optional("no_credit"): cv.boolean,
        vol.Optional("employer_credit_hours"): cv.string,
        vol.Optional("clear_employer_credit"): cv.boolean,
        vol.Optional("form_handed_in"): cv.date,
        vol.Optional("clear_form_handed_in"): cv.boolean,
        vol.Optional("shown"): {
            vol.Optional("start"): str,
            vol.Optional("end"): str,
            vol.Optional("note"): str,
            vol.Optional("no_credit"): bool,
            vol.Optional("employer_minutes"): vol.Any(None, _whole),
            vol.Optional("form_handed_in"): vol.Any(None, str),
        },
    }
)
async def ws_save_session(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    fields = {k: v for k, v in msg.items() if k not in ("id", "type")}
    conflicts = await runtime.save_session(**fields)
    return {"conflicts": conflicts} if conflicts else {}


@_command(
    {
        vol.Required("type"): "arbeitszeit/save_weeks",
        vol.Required("weeks"): vol.All(
            [
                {
                    vol.Required("date"): cv.date,
                    vol.Required("hours"): cv.string,
                    vol.Required("shown"): vol.Any(None, _whole),
                }
            ],
            vol.Length(max=2),
        ),
    }
)
async def ws_save_weeks(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    conflicts = await runtime.save_weeks(msg["weeks"])
    return {"conflicts": conflicts} if conflicts else {}


@_command(
    {
        vol.Required("type"): "arbeitszeit/confirm_session",
        vol.Required("session_id"): cv.string,
    }
)
async def ws_confirm_session(hass: HomeAssistant, runtime: Runtime, msg: dict) -> dict:
    await runtime.confirm_session(msg["session_id"])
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
        **_state(runtime),
        "running_since": iso(session and session.start),
        "today": _figures(s.today),
        "week": _figures(s.week),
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
        "paused": runtime.paused(),
    }


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    for command in (
        ws_week,
        ws_overview,
        ws_overlaps,
        ws_start_stop,
        ws_answer_break,
        ws_answer_question,
        ws_answer_gap,
        ws_set_break,
        ws_save_session,
        ws_save_weeks,
        ws_confirm_session,
        ws_subscribe,
        ws_summary,
        ws_detection,
        ws_export,
    ):
        websocket_api.async_register_command(hass, command)
