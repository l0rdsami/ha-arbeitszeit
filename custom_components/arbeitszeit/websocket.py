"""Websocket commands of the sidebar panel.

Reading and answering is open to every user (the panel is too); everything that
changes bookings goes through the `arbeitszeit.*` services, which do the
validation.
"""

from __future__ import annotations

from datetime import UTC, date
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any

import homeassistant.helpers.config_validation as cv
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.script import blueprint_in_script
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, SIGNAL_UPDATED
from .engine import signal_values
from .sensor import TRACKER_STATUS, h

if TYPE_CHECKING:
    from .runtime import Runtime

# the form blueprints of the repository (file names without `.yaml`)
FORM_BLUEPRINTS = frozenset(
    {
        "abwesenheit_eintragen",
        "sitzung_nachtragen",
        "sitzung_korrigieren",
        "saldo_korrektur",
        "gebuchte_stunden",
        "einsatz_bearbeiten",
        "erkennung_korrigieren",
    }
)


def _runtime(hass: HomeAssistant) -> Runtime | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


def form_scripts(hass: HomeAssistant) -> dict[str, str]:
    """Blueprint name -> entity id of the script made from it (the user names it)."""
    found: dict[str, str] = {}
    for entity_id in sorted(hass.states.async_entity_ids("script")):
        path = blueprint_in_script(hass, entity_id)
        if path and (stem := PurePosixPath(path).stem) in FORM_BLUEPRINTS:
            found.setdefault(stem, entity_id)
    return found


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_week)
    websocket_api.async_register_command(hass, ws_answer_break)
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_summary)
    websocket_api.async_register_command(hass, ws_detection)


@websocket_api.websocket_command(
    {vol.Required("type"): "arbeitszeit/week", vol.Optional("week_start"): cv.date}
)
@callback
def ws_week(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """The week containing `week_start` (default: today) with the open questions."""
    runtime = _runtime(hass)
    if runtime is None:
        connection.send_error(msg["id"], "not_loaded", "Arbeitszeit ist nicht geladen.")
        return
    day: date = msg.get("week_start") or runtime.today
    connection.send_result(
        msg["id"], {**runtime.week_view(day), "forms": form_scripts(hass)}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "arbeitszeit/answer_break",
        vol.Required("break_id"): cv.string,
        vol.Required("deduct"): cv.boolean,
    }
)
@callback
def ws_answer_break(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    runtime = _runtime(hass)
    if runtime is None:
        connection.send_error(msg["id"], "not_loaded", "Arbeitszeit ist nicht geladen.")
        return
    if runtime.engine is None or not runtime.engine.answer_break(
        msg["break_id"], msg["deduct"]
    ):
        connection.send_error(
            msg["id"], "not_found", "Diese Frage ist nicht mehr offen."
        )
        return
    connection.send_result(msg["id"], {})


@websocket_api.websocket_command({vol.Required("type"): "arbeitszeit/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """An (empty) event whenever the data changed (figures, reviews, break questions),
    so the panel reloads at once instead of waiting for its timer."""

    @callback
    def changed() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {}))

    # SIGNAL_UPDATED covers every change of the data; the detection signal fires on
    # every sensor reading and would make the panel reload all the time.
    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_UPDATED, changed
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "arbeitszeit/summary"})
@callback
def ws_summary(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Today, week and balance for the summary card (the sensors' numbers)."""
    runtime = _runtime(hass)
    if runtime is None:
        connection.send_error(msg["id"], "not_loaded", "Arbeitszeit ist nicht geladen.")
        return
    s = runtime.summary
    session = s.open_session
    connection.send_result(
        msg["id"],
        {
            "status": TRACKER_STATUS.get(
                s.tracker_state, "arbeitet" if session else "inaktiv"
            ),
            "running_since": session.start.astimezone(UTC).isoformat()
            if session
            else None,
            "today": _figures(s.today),
            "week": _figures(s.week),
            "balance_h": h(s.balance),
            "balance_incl_today_h": h(s.balance_incl_today),
        },
    )


def _figures(p: Any) -> dict[str, float]:
    return {
        "worked_h": h(p.worked),
        "credit_h": h(p.credit),
        "target_h": h(p.target),
        "delta_h": h(p.delta),
    }


@websocket_api.websocket_command({vol.Required("type"): "arbeitszeit/detection"})
@callback
def ws_detection(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Verdict, reasons and signals for the detection card."""
    runtime = _runtime(hass)
    if runtime is None:
        connection.send_error(msg["id"], "not_loaded", "Arbeitszeit ist nicht geladen.")
        return
    engine = runtime.engine
    if engine is None:
        connection.send_error(
            msg["id"], "not_available", "Erkennung ist nicht eingerichtet."
        )
        return
    ev = engine.last
    connection.send_result(
        msg["id"],
        {
            "verdict": engine.verdict or "unbekannt",
            "mode": engine.mode.value,
            "reasons": list(ev.reasons) if ev else [],
            "signals": signal_values(ev.signals) if ev else {},
            "power_w": ev.adjusted_w if ev else None,
            "baseline_w": ev.baseline_w if ev else None,
        },
    )
