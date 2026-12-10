"""PR 12: the sidebar panel „Arbeitszeit“ and its websocket data.

The panel is registered by the integration (once, removed on unload) and visible
to everybody; the week data comes from `arbeitszeit/week`, which must show the
same numbers as the sensors. Editing goes through the existing services, so this
file only tests what is new: the registration, the data and the break answers.
"""

from __future__ import annotations

import pytest
from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.arbeitszeit import engine

from ._detect import (
    at,
    exactly,
    run_to,
    setup_detection,
    shadow_sessions,
    simulate_day,
)
from ._helpers import call, local, setup, state
from ._store_data import KEY

CLIENT_ID = "https://example.com/app"
PANEL = "arbeitszeit"
NOW = "2026-12-11 16:00"  # Friday; the week is Mon 7 - Sun 13 Dec 2026


async def week(client, **extra) -> dict:
    await client.send_json_auto_id({"type": "arbeitszeit/week", **extra})
    return await client.receive_json()


async def ok_week(client, **extra) -> dict:
    msg = await week(client, **extra)
    assert msg["success"], msg
    return msg["result"]


async def admin_client(hass: HomeAssistant, hass_ws_client):
    """Connects after the test froze the clock in 2026 (the fixture's token would
    have expired by then)."""
    user = await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
    refresh = await hass.auth.async_create_refresh_token(user, CLIENT_ID)
    return await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))


async def non_admin_client(hass: HomeAssistant, hass_ws_client):
    user = await hass.auth.async_create_user("Tester", group_ids=["system-users"])
    assert not user.is_admin
    refresh = await hass.auth.async_create_refresh_token(user, CLIENT_ID)
    return await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))


async def scripted_week(hass: HomeAssistant, freezer):
    """Synthetic data: sessions Mon-Thu, a call-out, a vacation day, one booking."""
    entry = await setup(hass, freezer, NOW)
    await call(hass, "add_session", date="2026-12-01", start="09:00", end="10:00")
    await call(hass, "add_session", date="2026-12-07", start="08:00", end="12:00")
    await call(
        hass, "add_session", date="2026-12-07", start="13:00", end="16:30", note="Plan"
    )
    await call(hass, "add_session", date="2026-12-08", start="08:30", end="12:00")
    await call(
        hass,
        "add_session",
        date="2026-12-08",
        start="19:00",
        end="19:40",
        kind="einsatz",
    )
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="urlaub",
    )
    await call(hass, "add_session", date="2026-12-10", start="07:00", end="15:00")
    await call(hass, "set_booking", date="2026-12-07", hours="7:15")
    return entry


# -- registration -------------------------------------------------------------


async def test_the_panel_is_registered_for_everybody_with_title_and_icon(hass, freezer):
    await setup(hass, freezer, NOW)

    panel = hass.data.get(frontend.DATA_PANELS, {}).get(PANEL)
    assert panel is not None, "the panel is not registered"
    assert panel.sidebar_title == "Arbeitszeit"
    assert panel.sidebar_icon
    assert panel.require_admin is False
    assert panel.component_name == "custom"


async def test_the_panel_is_removed_when_the_entry_is_unloaded(hass, freezer):
    entry = await setup(hass, freezer, NOW)
    assert PANEL in hass.data.get(frontend.DATA_PANELS, {})

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert PANEL not in hass.data[frontend.DATA_PANELS]


async def test_the_panel_is_back_after_a_reload(hass, freezer):
    entry = await setup(hass, freezer, NOW)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert PANEL in hass.data[frontend.DATA_PANELS]


async def test_the_bundle_of_the_panel_is_served(hass, hass_client, freezer):
    await async_setup_component(hass, "http", {})
    await setup(hass, freezer, NOW)
    panel = hass.data.get(frontend.DATA_PANELS, {}).get(PANEL)
    assert panel is not None, "the panel is not registered"
    module_url = panel.config["_panel_custom"]["module_url"]

    response = await (await hass_client()).get(module_url)

    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    assert "arbeitszeit-panel" in await response.text()


# -- week data ----------------------------------------------------------------


async def test_the_week_equals_the_sensors(hass, hass_ws_client, freezer):
    entry = await scripted_week(hass, freezer)
    client = await admin_client(hass, hass_ws_client)

    result = await ok_week(client)

    overview = state(hass, entry, "week_overview")
    assert result["week_start"] == "2026-12-07"
    assert result["week_end"] == "2026-12-13"
    assert result["today"] == "2026-12-11"
    assert len(result["days"]) == 7
    for day, expected in zip(result["days"], overview.attributes["tage"], strict=True):
        assert day["date"] == expected["datum"]
        assert day["worked_h"] == expected["gearbeitet_h"]
        assert day["einsatz_credit_h"] == expected["einsatz_angerechnet_h"]
        assert day["target_h"] == expected["soll_h"]
        assert day["booked_h"] == expected["gebucht_h"]
        assert day["diff_h"] == expected["abweichung_h"]
    week_sensor = state(hass, entry, "week")
    assert result["totals"] == {
        "worked_h": week_sensor.attributes["worked"],
        "credit_h": week_sensor.attributes["credit"],
        "target_h": week_sensor.attributes["target"],
        "delta_h": week_sensor.attributes["delta"],
    }
    assert result["totals"]["worked_h"] == pytest.approx(7.5 + 3.5 + 8)


async def test_days_list_their_sessions_with_exact_local_times(
    hass, hass_ws_client, hass_storage, freezer
):
    await scripted_week(hass, freezer)
    client = await admin_client(hass, hass_ws_client)

    result = await ok_week(client)

    monday, tuesday, wednesday = result["days"][:3]
    assert [(s["start_time"], s["end_time"]) for s in monday["sessions"]] == [
        ("08:00", "12:00"),
        ("13:00", "16:30"),
    ]
    assert [s["note"] for s in monday["sessions"]] == ["", "Plan"]
    assert [s["kind"] for s in tuesday["sessions"]] == ["work", "einsatz"]
    stored = {s["id"] for s in hass_storage[KEY]["data"]["sessions"]}
    assert {s["id"] for d in result["days"] for s in d["sessions"]} <= stored
    assert monday["sessions"][0]["running"] is False
    assert monday["sessions"][0]["date"] == "2026-12-07"
    assert wednesday["sessions"] == []
    assert wednesday["absence"] == "urlaub"
    assert monday["absence"] is None


async def test_a_running_session_has_no_end_and_is_flagged(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-11 14:30:00")
    client = await admin_client(hass, hass_ws_client)

    result = await ok_week(client)

    (running,) = exactly(result["days"][4]["sessions"], 1)
    assert running["start_time"] == "14:30"
    assert running["end_time"] is None
    assert running["running"] is True


async def test_other_weeks_can_be_navigated_to_by_any_date_in_them(
    hass, hass_ws_client, freezer
):
    await scripted_week(hass, freezer)
    client = await admin_client(hass, hass_ws_client)

    previous = await ok_week(client, week_start="2026-12-03")  # a Thursday
    later = await ok_week(client, week_start="2026-12-21")

    assert previous["week_start"] == "2026-11-30"
    assert previous["week_end"] == "2026-12-06"
    assert previous["today"] == "2026-12-11"
    tuesday = previous["days"][1]
    assert [(s["start_time"], s["end_time"]) for s in tuesday["sessions"]] == [
        ("09:00", "10:00")
    ]
    assert later["week_start"] == "2026-12-21"
    assert all(d["sessions"] == [] for d in later["days"])
    # the target of a future week is the schedule's, not zero
    assert later["days"][0]["target_h"] == 7


async def test_a_bad_date_is_rejected(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)

    msg = await week(client, week_start="next week")

    assert msg["success"] is False
    assert msg["error"]["code"] == "invalid_format"


async def test_non_admin_users_can_read_the_week(hass, hass_ws_client, freezer):
    await scripted_week(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)

    result = await ok_week(client)

    assert result["days"][0]["sessions"]


async def test_without_a_loaded_entry_the_command_says_so(
    hass, hass_ws_client, freezer
):
    entry = await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    msg = await week(client)

    assert msg["success"] is False
    assert msg["error"]["code"] == "not_loaded"


# -- open reviews and break questions -----------------------------------------


async def test_open_shadow_reviews_are_listed_and_leave_when_answered(
    hass, hass_ws_client, hass_storage, freezer
):
    await simulate_day(hass, freezer)
    client = await admin_client(hass, hass_ws_client)
    first, second = (s["id"] for s in shadow_sessions(hass_storage))

    result = await ok_week(client)

    assert result["detection_mode"] == "shadow"
    assert [r["id"] for r in result["open_reviews"]] == [first, second]
    assert all(r["text"] for r in result["open_reviews"])
    assert result["pending_breaks"] == []

    await call(hass, "review_shadow", session_id=first, decision="confirm")
    again = await ok_week(client)

    assert [r["id"] for r in again["open_reviews"]] == [second]


async def test_without_detection_the_mode_is_none(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)

    result = await ok_week(client)

    assert result["detection_mode"] is None
    assert result["open_reviews"] == []


async def live_break_question(hass, freezer, monkeypatch):
    """Live detection: away 10:00-10:30, back at 10:30 → a pending break.

    Live mode is not offered yet (`LIVE_AVAILABLE`), so the flag is switched on.
    """
    monkeypatch.setattr(engine, "LIVE_AVAILABLE", True)
    entry = await setup_detection(hass, freezer, options={"detection_mode": "live"})
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "10:00", presence="off")
    await at(hass, freezer, "10:30", presence="on")
    await run_to(hass, freezer, "10:35")
    return entry


async def test_a_pending_break_question_is_listed(
    hass, hass_ws_client, freezer, monkeypatch
):
    await live_break_question(hass, freezer, monkeypatch)
    client = await admin_client(hass, hass_ws_client)

    result = await ok_week(client, week_start="2026-12-07")

    assert result["detection_mode"] == "live"
    (brk,) = exactly(result["pending_breaks"], 1)
    assert (brk["start_time"], brk["end_time"]) == ("10:00", "10:30")
    assert brk["date"] == "2026-12-07"
    assert brk["session_id"]


@pytest.mark.parametrize(("deduct", "status"), [(True, "deducted"), (False, "kept")])
async def test_a_break_question_can_be_answered_in_the_panel(
    hass, hass_ws_client, hass_storage, freezer, monkeypatch, deduct, status
):
    await live_break_question(hass, freezer, monkeypatch)
    client = await non_admin_client(hass, hass_ws_client)
    (brk,) = (await ok_week(client, week_start="2026-12-07"))["pending_breaks"]

    await client.send_json_auto_id(
        {"type": "arbeitszeit/answer_break", "break_id": brk["id"], "deduct": deduct}
    )
    msg = await client.receive_json()

    assert msg["success"], msg
    (session,) = hass_storage[KEY]["data"]["sessions"]
    assert [b["status"] for b in session["breaks"]] == [status]
    assert (await ok_week(client, week_start="2026-12-07"))["pending_breaks"] == []


async def test_answering_an_unknown_break_is_an_error(
    hass, hass_ws_client, freezer, monkeypatch
):
    await live_break_question(hass, freezer, monkeypatch)
    client = await admin_client(hass, hass_ws_client)

    await client.send_json_auto_id(
        {"type": "arbeitszeit/answer_break", "break_id": "nope", "deduct": True}
    )
    msg = await client.receive_json()

    assert msg["success"] is False
    assert msg["error"]["code"] == "not_found"


# -- the doubled calendar entity id -------------------------------------------


async def german_detection_entry(hass: HomeAssistant, freezer, before=None):
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from ._detect import IDLE_WORLD, OPTIONS, put

    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config.language = "de"
    freezer.move_to(local("2026-12-07 07:50"))
    put(hass, **IDLE_WORLD)
    entry = MockConfigEntry(domain="arbeitszeit", title="Arbeitszeit", options=OPTIONS)
    entry.add_to_hass(hass)
    if before:
        before(entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_a_new_install_gets_calendar_arbeitszeit_erkennung(hass, freezer):
    from ._helpers import entity_id

    entry = await german_detection_entry(hass, freezer)

    assert (
        entity_id(entry, hass, "calendar", "shadow_calendar")
        == "calendar.arbeitszeit_erkennung"
    )


OLD_ID = "calendar.arbeitszeit_arbeitszeit_erkennung"


def preregister(hass: HomeAssistant, entity_id: str):
    from homeassistant.helpers import entity_registry as er

    def make(entry):
        er.async_get(hass).async_get_or_create(
            "calendar",
            "arbeitszeit",
            f"{entry.entry_id}_shadow_calendar",
            config_entry=entry,
            suggested_object_id=entity_id.split(".", 1)[1],
        )

    return make


async def test_an_untouched_old_id_is_renamed_on_setup(hass, freezer):
    from ._helpers import entity_id

    entry = await german_detection_entry(hass, freezer, preregister(hass, OLD_ID))

    assert (
        entity_id(entry, hass, "calendar", "shadow_calendar")
        == "calendar.arbeitszeit_erkennung"
    )


async def test_an_id_the_user_changed_is_left_alone(hass, freezer):
    from ._helpers import entity_id

    custom = "calendar.my_own_detection"
    entry = await german_detection_entry(hass, freezer, preregister(hass, custom))

    assert entity_id(entry, hass, "calendar", "shadow_calendar") == custom


async def test_the_old_id_stays_if_the_new_one_is_taken(hass, freezer):
    from homeassistant.helpers import entity_registry as er

    from ._helpers import entity_id

    er.async_get(hass).async_get_or_create(
        "calendar", "other", "x", suggested_object_id="arbeitszeit_erkennung"
    )
    entry = await german_detection_entry(hass, freezer, preregister(hass, OLD_ID))

    assert entity_id(entry, hass, "calendar", "shadow_calendar") == OLD_ID


# -- the form scripts the panel can open --------------------------------------


async def test_forms_lists_the_scripts_made_from_the_blueprints(
    hass, hass_ws_client, freezer
):
    import shutil
    from pathlib import Path

    await setup(hass, freezer, NOW)
    client = await admin_client(hass, hass_ws_client)
    assert (await ok_week(client))["forms"] == {}
    source = Path(__file__).parents[2] / "blueprints" / "script"
    target = Path(hass.config.path("blueprints/script/arbeitszeit"))
    await hass.async_add_executor_job(target.mkdir, 0o755, True, True)
    for name in ("sitzung_nachtragen", "saldo_korrektur"):
        await hass.async_add_executor_job(
            shutil.copy, source / f"{name}.yaml", target / f"{name}.yaml"
        )
    scripts = {
        script_id: {"use_blueprint": {"path": f"arbeitszeit/{name}.yaml", "input": {}}}
        for script_id, name in (
            ("my_late_entry", "sitzung_nachtragen"),
            ("my_balance", "saldo_korrektur"),
        )
    }
    assert await async_setup_component(hass, "script", {"script": scripts})
    await hass.async_block_till_done()

    result = await ok_week(client)

    assert result["forms"] == {
        "sitzung_nachtragen": "script.my_late_entry",
        "saldo_korrektur": "script.my_balance",
    }


# -- review fixes: overnight sessions, inline correction, live updates --------


async def test_sessions_carry_the_date_their_end_falls_on(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    await call(
        hass,
        "add_session",
        date="2026-12-08",
        start="23:30",
        end="00:40",
        end_date="2026-12-09",
        kind="einsatz",
    )
    await call(hass, "add_session", date="2026-12-10", start="08:00", end="12:00")
    await call(hass, "start", start_time="2026-12-11 14:30:00")
    client = await admin_client(hass, hass_ws_client)

    days = (await ok_week(client))["days"]

    (overnight,) = exactly(days[1]["sessions"], 1)
    assert (overnight["date"], overnight["end_date"]) == ("2026-12-08", "2026-12-09")
    assert (overnight["start_time"], overnight["end_time"]) == ("23:30", "00:40")
    assert days[3]["sessions"][0]["end_date"] == "2026-12-10"
    assert days[4]["sessions"][0]["end_date"] is None


async def test_open_reviews_carry_local_date_and_times_for_the_correction(
    hass, hass_ws_client, freezer
):
    await simulate_day(hass, freezer)
    client = await admin_client(hass, hass_ws_client)

    reviews = (await ok_week(client))["open_reviews"]

    assert [
        (r["date"], r["start_time"], r["end_date"], r["end_time"]) for r in reviews
    ] == [
        ("2026-12-07", "08:02", "2026-12-07", "12:00"),
        ("2026-12-07", "14:00", "2026-12-07", "16:00"),
    ]


async def next_event(client) -> dict:
    msg = await client.receive_json()
    assert msg["type"] == "event", msg
    return msg


async def test_a_subscriber_hears_about_changes_from_anywhere(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": "arbeitszeit/subscribe"})
    assert (await client.receive_json())["success"]

    await call(hass, "add_session", date="2026-12-10", start="08:00", end="12:00")

    await next_event(client)


async def test_a_subscriber_hears_when_a_review_is_answered_elsewhere(
    hass, hass_ws_client, hass_storage, freezer
):
    await simulate_day(hass, freezer)
    client = await admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": "arbeitszeit/subscribe"})
    assert (await client.receive_json())["success"]
    first = shadow_sessions(hass_storage)[0]["id"]

    await call(hass, "review_shadow", session_id=first, decision="confirm")

    await next_event(client)


async def test_a_sensor_reading_that_changes_no_data_sends_no_event(
    hass, hass_ws_client, freezer
):
    from ._detect import put

    await setup_detection(hass, freezer)
    client = await admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": "arbeitszeit/subscribe"})
    assert (await client.receive_json())["success"]

    put(hass, power="42.0")  # a reading, nothing is booked
    await hass.async_block_till_done()
    await client.send_json_auto_id({"type": "ping"})

    assert (await client.receive_json())["type"] == "pong"


# -- the panel and the built-in review notification (PR 11) ---------------------


async def answer_in_panel(client, session_id: str, decision: str, **times) -> dict:
    """What the panel does: the `review_shadow` service over the websocket."""
    await client.send_json_auto_id(
        {
            "type": "call_service",
            "domain": "arbeitszeit",
            "service": "review_shadow",
            "service_data": {"session_id": session_id, "decision": decision, **times},
        }
    )
    return await client.receive_json()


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
async def test_a_review_answered_in_the_panel_clears_the_question_on_the_phone(
    hass, hass_ws_client, hass_storage, freezer, decision, times, review
):
    from pytest_homeassistant_custom_component.common import async_mock_service

    phone = async_mock_service(hass, "script", "turn_on")
    await simulate_day(
        hass,
        freezer,
        until="13:10",
        options={"notify_script": "script.test_notify_people"},
    )
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await answer_in_panel(client, session["id"], decision, **times)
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
