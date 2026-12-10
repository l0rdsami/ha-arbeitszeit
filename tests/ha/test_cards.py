"""PR 14: the Lovelace cards of the integration.

The cards are one bundle (shared with the sidebar panel). What the integration
owes them: loading the bundle in every frontend session without manual resource
setup, and two read commands (`arbeitszeit/summary`, `arbeitszeit/detection`)
whose numbers equal the sensors. Reviews and edits use the panel's paths.
"""

from __future__ import annotations

import pytest
from homeassistant.components import frontend
from homeassistant.core import HomeAssistant

from ._detect import at, setup_detection
from ._helpers import call, setup, state
from .test_panel import NOW, admin_client, non_admin_client, scripted_week


async def send(client, type_: str, **extra) -> dict:
    await client.send_json_auto_id({"type": type_, **extra})
    return await client.receive_json()


async def ok(client, type_: str, **extra) -> dict:
    msg = await send(client, type_, **extra)
    assert msg["success"], msg
    return msg["result"]


def module_urls(hass: HomeAssistant) -> set[str]:
    return set(hass.data[frontend.DATA_EXTRA_MODULE_URL].urls)


async def with_frontend(hass: HomeAssistant) -> None:
    """The frontend integration itself needs the `hass_frontend` package, which the
    tests do not install; what it provides to integrations is this manager."""
    hass.data[frontend.DATA_EXTRA_MODULE_URL] = frontend.UrlManager(lambda *_: None, [])


# -- resource registration ----------------------------------------------------


async def test_the_bundle_is_loaded_in_every_frontend_session(hass, freezer):
    await with_frontend(hass)
    await setup(hass, freezer, NOW)

    urls = [u for u in module_urls(hass) if "arbeitszeit" in u]
    assert len(urls) == 1, urls
    assert urls[0].startswith("/arbeitszeit_static/arbeitszeit.js?v=")


async def test_the_resource_is_the_url_the_panel_uses(hass, freezer):
    await with_frontend(hass)
    await setup(hass, freezer, NOW)
    panel = hass.data[frontend.DATA_PANELS]["arbeitszeit"]

    assert panel.config["_panel_custom"]["module_url"] in module_urls(hass)


def ours(hass: HomeAssistant) -> list[str]:
    return [u for u in module_urls(hass) if "arbeitszeit" in u]


async def test_the_resource_stays_after_unload_and_is_not_added_twice(hass, freezer):
    """Registered once with the integration (not per entry), so a disabled or
    unloaded entry still lets the cards show their own message instead of HA's
    "Custom element doesn't exist"."""
    await with_frontend(hass)
    entry = await setup(hass, freezer, NOW)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(ours(hass)) == 1

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(ours(hass)) == 1


async def test_a_failed_setup_still_loads_the_cards_and_they_say_not_loaded(
    hass, hass_ws_client, hass_storage
):
    from homeassistant.config_entries import ConfigEntryState
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.arbeitszeit.const import DOMAIN

    from ._store_data import KEY, file_of

    await with_frontend(hass)
    hass_storage[KEY] = file_of({"future": "format"}, version=2)
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    client = await non_admin_client(hass, hass_ws_client)

    msg = await send(client, "arbeitszeit/summary")

    assert len(ours(hass)) == 1
    assert msg["error"]["code"] == "not_loaded"


async def test_setup_works_when_the_frontend_is_not_loaded(hass, freezer):
    entry = await setup(hass, freezer, NOW)

    assert entry.state.value == "loaded"


# -- summary ------------------------------------------------------------------


async def test_the_summary_equals_the_sensors(hass, hass_ws_client, freezer):
    entry = await scripted_week(hass, freezer)
    await call(hass, "start", start_time="2026-12-11 14:30:00")
    client = await non_admin_client(hass, hass_ws_client)

    result = await ok(client, "arbeitszeit/summary")

    today, week = state(hass, entry, "today"), state(hass, entry, "week")
    assert result["today"] == {
        "worked_h": today.attributes["worked"],
        "credit_h": today.attributes["credit"],
        "target_h": today.attributes["target"],
        "delta_h": today.attributes["delta"],
    }
    assert result["week"] == {
        "worked_h": week.attributes["worked"],
        "credit_h": week.attributes["credit"],
        "target_h": week.attributes["target"],
        "delta_h": week.attributes["delta"],
    }
    assert result["balance_h"] == float(state(hass, entry, "balance").state)
    assert result["balance_incl_today_h"] == float(
        state(hass, entry, "balance_incl_today").state
    )
    assert result["status"] == state(hass, entry, "status").state == "arbeitet"
    # Mon 7.5, Tue 3.5, Thu 8 and the running session since 14:30 (1.5 h at 16:00)
    assert result["week"]["worked_h"] == pytest.approx(7.5 + 3.5 + 8 + 1.5)


async def test_the_summary_says_when_the_running_session_started(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)
    assert (await ok(client, "arbeitszeit/summary"))["running_since"] is None

    await call(hass, "start", start_time="2026-12-11 14:30:00")

    assert (await ok(client, "arbeitszeit/summary"))["running_since"] == (
        "2026-12-11T13:30:00+00:00"
    )


async def test_the_summary_without_a_loaded_entry_says_so(
    hass, hass_ws_client, freezer
):
    entry = await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    msg = await send(client, "arbeitszeit/summary")

    assert msg["success"] is False
    assert msg["error"]["code"] == "not_loaded"


# -- detection ----------------------------------------------------------------


async def test_the_detection_equals_the_diagnostic_sensor(
    hass, hass_ws_client, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    client = await non_admin_client(hass, hass_ws_client)

    result = await ok(client, "arbeitszeit/detection")

    sensor = state(hass, entry, "detection")
    assert result["verdict"] == sensor.state
    assert result["reasons"] == sensor.attributes["gruende"]
    assert result["signals"] == sensor.attributes["signale"]
    assert result["power_w"] == sensor.attributes["leistung_w"]
    assert result["baseline_w"] == sensor.attributes["grundlast_w"]
    assert result["mode"] == sensor.attributes["modus"] == "shadow"
    assert result["reasons"], "a scripted state has reasons"


async def test_without_detection_the_command_says_so(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)

    msg = await send(client, "arbeitszeit/detection")

    assert msg["success"] is False
    assert msg["error"]["code"] == "not_available"


# -- a review answered on a card clears the phone question (PR 11) --------------


@pytest.mark.parametrize(
    ("decision", "times", "review"),
    [
        ("confirm", {}, "confirmed"),
        ("reject", {}, "rejected"),
        (
            "correct",
            {"start": "2026-12-07 08:05:00", "end": "2026-12-07 12:10:00"},
            "corrected",
        ),
    ],
)
async def test_a_review_answered_on_a_card_clears_the_question_on_the_phone(
    hass, hass_ws_client, hass_storage, freezer, decision, times, review
):
    """The reviews card calls `review_shadow` over the websocket like a user
    without admin rights; the notifier must clear the question."""
    from pytest_homeassistant_custom_component.common import async_mock_service

    from ._detect import exactly, shadow_sessions, simulate_day

    phone = async_mock_service(hass, "script", "turn_on")
    await simulate_day(
        hass,
        freezer,
        until="13:10",
        options={"notify_script": "script.test_notify_people"},
    )
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    client = await non_admin_client(hass, hass_ws_client)

    await client.send_json_auto_id(
        {
            "type": "call_service",
            "domain": "arbeitszeit",
            "service": "review_shadow",
            "service_data": {
                "session_id": session["id"],
                "decision": decision,
                **times,
            },
        }
    )
    msg = await client.receive_json()
    await hass.async_block_till_done()

    assert msg["success"], msg
    assert shadow_sessions(hass_storage)[0]["review"] == review
    (gone,) = exactly(
        [
            c
            for c in phone
            if c.data["variables"].get("message") == "clear_notification"
        ],
        1,
    )
    assert (
        gone.data["variables"]["data"]["tag"] == f"arbeitszeit_review_{session['id']}"
    )
