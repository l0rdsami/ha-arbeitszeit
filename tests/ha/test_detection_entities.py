"""PR 10: diagnostics (sensor, binary sensors, download), the shadow calendar and
the shadow / live setting (IMPLEMENTATION §5.5, §7.1).
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.arbeitszeit.diagnostics import (
    async_get_config_entry_diagnostics,
)

from ._detect import (
    ENTITY,
    LIVE_EVENTS,
    OPTIONS,
    at,
    exactly,
    real_sessions,
    run_to,
    setup_detection,
    shadow_sessions,
    simulate_day,
    span,
    utc,
)
from ._helpers import (
    call,
    entity_id,
    local,
    setup,
    state,
)

# -- „Erkennung“ and the diagnostic binary sensors -----------------------------


async def test_the_detection_sensor_says_what_it_sees_and_why(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    # right after the start the 2-minute power window is not full yet
    unknown = state(hass, entry, "detection")
    assert unknown.state == "unbekannt"
    assert "Leistung unbekannt" in unknown.attributes["gruende"]

    await at(hass, freezer, "08:00", presence="on")
    await run_to(hass, freezer, "08:01")
    idle = state(hass, entry, "detection")
    assert idle.state == "keine_arbeit"
    assert "Leistung 41 W < Schwelle 121 W" in idle.attributes["gruende"]
    assert idle.attributes["signale"]["at_desk"] is True
    assert idle.attributes["signale"]["laptop_in_use"] is False
    assert idle.attributes["signale"]["start_ok"] is False

    await at(hass, freezer, "08:01", power="160.0")
    await run_to(hass, freezer, "08:03")
    working = state(hass, entry, "detection")
    assert working.state == "arbeit"
    assert working.attributes["signale"]["start_ok"] is True


async def test_the_pc_in_use_is_its_own_verdict(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer, presence="on")
    await at(hass, freezer, "08:00", power="336.0")
    await run_to(hass, freezer, "08:03")

    sensor = state(hass, entry, "detection")
    assert sensor.state == "pc_aktiv"
    assert "PC aktiv" in sensor.attributes["gruende"]


async def test_the_binary_sensors_follow_laptop_use_and_start_ok(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    assert state(hass, entry, "laptop_work", "binary_sensor").state == "unknown"

    await at(hass, freezer, "08:00", power="160.0")  # at the laptop, nobody at the desk
    await run_to(hass, freezer, "08:03")
    assert state(hass, entry, "laptop_work", "binary_sensor").state == "on"
    assert state(hass, entry, "start_ok", "binary_sensor").state == "off"

    await at(hass, freezer, "08:03", presence="on")
    assert state(hass, entry, "start_ok", "binary_sensor").state == "on"

    registry = er.async_get(hass)
    for key in ("laptop_work", "start_ok"):
        eid = entity_id(entry, hass, "binary_sensor", key)
        assert registry.async_get(eid).entity_category is er.EntityCategory.DIAGNOSTIC


async def test_the_learned_base_values_are_diagnostic_sensors(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)

    assert float(state(hass, entry, "base_load").state) == 41.0
    assert float(state(hass, entry, "sleep_delta").state) == 93.0
    registry = er.async_get(hass)
    for key in ("detection", "base_load", "sleep_delta"):
        eid = entity_id(entry, hass, "sensor", key)
        assert registry.async_get(eid).entity_category is er.EntityCategory.DIAGNOSTIC


async def test_without_sensors_there_is_no_detection(hass, hass_storage, freezer):
    entry = await setup(hass, freezer)

    for platform, key in (
        ("sensor", "detection"),
        ("binary_sensor", "start_ok"),
        ("calendar", "shadow_calendar"),
        ("sensor", "shadow_open_reviews"),
    ):
        assert entity_id(entry, hass, platform, key) is None, key
    assert state(hass, entry, "status").state == "inaktiv"


async def test_adding_sensors_later_starts_the_detection(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 07:50")
    assert entity_id(entry, hass, "sensor", "detection") is None

    hass.config_entries.async_update_entry(entry, options=dict(OPTIONS))
    await hass.async_block_till_done()

    assert entity_id(entry, hass, "sensor", "detection") is not None


# -- diagnostics download --------------------------------------------------------


async def test_the_diagnostics_download_is_complete_and_redacted(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="09:00")

    data = await async_get_config_entry_diagnostics(hass, entry)

    text = json.dumps(data, default=str)
    for entity in ENTITY.values():
        assert entity not in text  # the install's entity ids stay out
    assert data["tracker"]["state"] == "working"
    assert data["calibration"]["base_w"] == 41.0
    assert data["shadow"]["sessions"] == 1
    assert data["detection"]["signals"]["start_ok"] is True
    assert data["detection_log"]


# -- shadow calendar ---------------------------------------------------------------


async def test_the_shadow_calendar_shows_the_detected_sessions(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    eid = entity_id(entry, hass, "calendar", "shadow_calendar")
    assert eid is not None

    found = await _events(hass, eid, "2026-12-07 00:00", "2026-12-08 00:00")

    assert [(e["start"], e["end"]) for e in found] == [
        (local("2026-12-07 08:02"), local("2026-12-07 12:00")),
        (local("2026-12-07 14:00"), local("2026-12-07 16:00")),
    ]
    assert {e["summary"] for e in found} == {"Detected"}
    assert {e["description"] for e in found} == {"Pending review"}
    # a view only: nothing can be created, moved or deleted in it
    assert hass.states.get(eid).attributes["supported_features"] == 0


async def test_the_shadow_calendar_shows_the_review_result(hass, hass_storage, freezer):
    entry = await simulate_day(hass, freezer)
    eid = entity_id(entry, hass, "calendar", "shadow_calendar")
    first, second = (s["id"] for s in exactly(shadow_sessions(hass_storage), 2))
    await call(hass, "review_shadow", session_id=first, decision="confirm")
    await call(hass, "review_shadow", session_id=second, decision="reject")

    found = await _events(hass, eid, "2026-12-07 00:00", "2026-12-08 00:00")

    assert [e["description"] for e in found] == ["Confirmed", "Rejected"]


async def test_the_work_calendar_does_not_show_shadow_sessions(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    eid = entity_id(entry, hass, "calendar", "calendar")

    assert await _events(hass, eid, "2026-12-07 00:00", "2026-12-08 00:00") == []


async def _events(hass, eid, first, last):
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": eid,
            "start_date_time": local(first).isoformat(),
            "end_date_time": local(last).isoformat(),
        },
        blocking=True,
        return_response=True,
    )
    return [
        {
            "start": datetime.fromisoformat(e["start"]),
            "end": datetime.fromisoformat(e["end"]),
            "summary": e["summary"],
            "description": e.get("description", ""),
        }
        for e in result[eid]["events"]
    ]


# -- shadow / live ----------------------------------------------------------------


async def test_shadow_mode_is_the_default(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer)

    assert entity_id(entry, hass, "calendar", "shadow_calendar") is not None
    assert entry.options.get("detection_mode", "shadow") == "shadow"


async def test_live_mode_runs_as_shadow_until_pr_12(
    hass, hass_storage, freezer, caplog
):
    """PR 10 review, finding 3: the manual services bypass the tracker, so a live
    booking could be overwritten later. Until PR 12 `live` runs as shadow."""
    captured = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in LIVE_EVENTS}
    entry = await setup_detection(
        hass, freezer, options={**OPTIONS, "detection_mode": "live"}
    )
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "12:00", presence="off")
    await run_to(hass, freezer, "13:10")

    assert real_sessions(hass_storage) == []
    (detected,) = exactly(shadow_sessions(hass_storage), 1)
    assert span(detected) == (utc("08:02"), utc("12:00"))
    assert [n for n, events in captured.items() if events] == []
    assert entity_id(entry, hass, "calendar", "shadow_calendar") is not None
    assert "live" in caplog.text.lower()
    assert "shadow" in caplog.text.lower()


async def test_switching_to_live_keeps_the_shadow_entities(hass, hass_storage, freezer):
    entry = await setup_detection(hass, freezer)
    assert entity_id(entry, hass, "calendar", "shadow_calendar") is not None

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "detection_mode": "live"}
    )
    await hass.async_block_till_done()

    assert entity_id(entry, hass, "calendar", "shadow_calendar") is not None


async def test_the_diagnostics_reasons_do_not_name_the_monitor_serials(
    hass, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, presence="on", pc_agent="on", monitors='{"ZX99SERIAL":"0x11"}'
    )
    await run_to(hass, freezer, "07:55")
    sensor = state(hass, entry, "detection")
    assert "ZX99SERIAL" in str(sensor.attributes["gruende"])  # the premise

    data = await async_get_config_entry_diagnostics(hass, entry)

    assert "ZX99SERIAL" not in json.dumps(data, default=str)
    assert data["detection"]["reasons"]  # the reasons themselves stay


async def test_the_diagnostics_hide_serials_that_are_missing_from_the_latest_poll(
    hass, hass_storage, freezer
):
    """PR 10 recheck R1: the detection keeps a serial for one poll after it
    vanished from the JSON, and its reasons still name it. Serials of the learned
    calibration (laptop inputs, unusable monitors) are hidden the same way."""
    entry = await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        monitors='{"SN-GONE":"0x11","SN-STAYS":"0x12"}',
    )
    await run_to(hass, freezer, "07:55")
    engine = entry.runtime_data.engine
    engine.calib = replace(
        engine.calib,
        laptop_inputs={"SN-LEARNED": "0x0f"},
        unusable_monitors=frozenset({"SN-GONE", "SN-DARK"}),
    )
    at_poll = '{"SN-STAYS":"0x12","SN-DARK":"0x05"}'
    await at(hass, freezer, "07:56", monitors=at_poll)  # SN-GONE missed once
    reasons = state(hass, entry, "detection").attributes["gruende"]
    assert "SN-GONE" in str(reasons)  # the premise: the reasons name a vanished one

    data = await async_get_config_entry_diagnostics(hass, entry)

    text = json.dumps(data, default=str)
    for serial in ("SN-GONE", "SN-STAYS", "SN-LEARNED", "SN-DARK"):
        assert serial not in text, serial
    assert data["detection"]["reasons"]
