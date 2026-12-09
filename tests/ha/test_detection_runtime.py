"""PR 10: detection wired into HA, end to end with fake sensor states.

IMPLEMENTATION §5.5 (shadow mode), §6 (inputs), §9 PR 10. Berlin is UTC+1 on
Mon 7 Dec 2026, so 08:02 local is 07:02 UTC. Defaults of the integration: away
delay 5 min, auto-stop 60 min, start debounce 2 min, power window 2 min.
"""

from __future__ import annotations

from datetime import datetime

from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_mock_service,
)

from ._detect import (
    LIVE_EVENTS,
    at,
    exactly,
    monitors,
    real_sessions,
    run_to,
    setup_detection,
    shadow_sessions,
    simulate_day,
    span,
    utc,
)
from ._helpers import call, hours, local, state
from ._store_data import KEY

# -- a simulated day in shadow mode -------------------------------------------


async def test_a_detected_day_is_stored_as_shadow_sessions_with_exact_times(
    hass, hass_storage, freezer
):
    await simulate_day(hass, freezer)

    first, second = exactly(shadow_sessions(hass_storage), 2)
    # start = when the conditions first held (08:02, after the 2-min power
    # window), not +2 min debounce; end = when the person left, not the timeout
    assert span(first) == (utc("08:02"), utc("12:00"))
    assert span(second) == (utc("14:00"), utc("16:00"))
    assert first["source"] == "detected"
    assert first["review"] == second["review"] == "pending"
    assert len(first["breaks"]) == 1
    assert (first["breaks"][0]["start"], first["breaks"][0]["end"]) == (
        utc("10:00"),
        utc("10:30"),
    )
    assert second["breaks"] == []


async def test_nothing_is_booked_for_real_in_shadow_mode(hass, hass_storage, freezer):
    entry = await simulate_day(hass, freezer)

    assert real_sessions(hass_storage) == []
    assert hours(hass, entry, "today") == 0.0


async def test_shadow_mode_sends_no_live_notifications(hass, hass_storage, freezer):
    notified = async_mock_service(hass, "persistent_notification", "create")
    live = [async_capture_events(hass, f"arbeitszeit_{name}") for name in LIVE_EVENTS]

    await simulate_day(hass, freezer)

    assert notified == []
    assert [events for events in live if events] == []


async def test_a_review_event_follows_each_detected_session(
    hass, hass_storage, freezer
):
    reviews = async_capture_events(hass, "arbeitszeit_shadow_review")

    await simulate_day(hass, freezer, until="13:10")
    assert len(reviews) == 1  # the second session is still ahead
    # sent when the session ended (the unanswered question timed out at 13:05)
    assert reviews[0].time_fired == local("2026-12-07 13:05")
    data = reviews[0].data
    assert data["session_id"] == shadow_sessions(hass_storage)[0]["id"]
    assert datetime.fromisoformat(data["start"]) == local("2026-12-07 08:02")
    assert datetime.fromisoformat(data["end"]) == local("2026-12-07 12:00")
    assert data["text"].startswith("Erkannt: Mo 08:02–12:00")
    assert "10:00–10:30" in data["text"]
    assert data["text"].endswith("Stimmt das?")

    await at(hass, freezer, "14:00", presence="on")
    await at(hass, freezer, "16:00", presence="off")
    await run_to(hass, freezer, "17:10")
    assert len(reviews) == 2
    assert reviews[1].data["session_id"] == shadow_sessions(hass_storage)[1]["id"]
    assert "Weg" not in reviews[1].data["text"]  # no break in the second one


async def test_the_status_ignores_the_detection_in_shadow_mode(
    hass, hass_storage, freezer
):
    """Decision (PR 10 review, finding 5): in shadow mode nothing is booked, so
    Status comes from the real sessions only; the detection shows on "Erkennung"
    and the shadow calendar."""
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    assert state(hass, entry, "status").state == "inaktiv"
    assert state(hass, entry, "status").attributes["sitzung_beginn"] is None

    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")
    assert state(hass, entry, "status").state == "inaktiv"
    assert state(hass, entry, "status").attributes["weg_seit"] is None
    assert state(hass, entry, "detection").state != "unknown"


async def test_a_manual_session_shows_as_working_whatever_the_detection_says(
    hass, hass_storage, freezer
):
    entry = await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await call(hass, "start", start_time="2026-12-07T08:00:00")
    await at(hass, freezer, "10:00", presence="off")
    await run_to(hass, freezer, "10:06")  # the detection is "away" and asks

    assert state(hass, entry, "status").state == "arbeitet"


async def test_the_detection_log_keeps_changes_not_every_reading(
    hass, hass_storage, freezer
):
    await simulate_day(hass, freezer)

    log = hass_storage[KEY]["data"]["detection_log"]
    verdicts = [e["verdict"] for e in log]
    assert "arbeit" in verdicts
    assert 4 <= len(log) <= 40  # a day of minute ticks would be 600+
    assert {e["mode"] for e in log} == {"shadow"}
    start = next(e for e in log if e["verdict"] == "arbeit")
    assert start["at"] == utc("08:02")
    assert start["signals"]["start_ok"] is True


# -- periodic re-evaluation ----------------------------------------------------


async def test_the_power_window_is_re_evaluated_without_a_new_reading(
    hass, hass_storage, freezer
):
    """Power rises once at 08:00 and never changes again: 2 min later it counts."""
    await setup_detection(hass, freezer, presence="on")
    await at(hass, freezer, "08:00", power="160.0")
    await run_to(hass, freezer, "08:06")

    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert running["start"] == utc("08:02")
    assert running["end"] is None


async def test_the_kvm_wait_is_re_evaluated_without_a_new_reading(
    hass, hass_storage, freezer
):
    """Agent alive (PC asleep): the monitors count as on the laptop after 60 s."""
    await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        pc_online="off",
        monitors=monitors('{"S1": "0x12"}', "pc"),
    )
    await at(hass, freezer, "08:00", monitors=monitors('{"S1": "0x11"}', "laptop"))
    await run_to(hass, freezer, "08:05")

    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert running["start"] == utc("08:01")


async def test_kvm_is_read_from_the_json_state_of_the_monitors_sensor(
    hass, hass_storage, freezer
):
    """The live sensor has no attribute: {serial: input, "kvm": pc|laptop}."""
    await setup_detection(
        hass, freezer, presence="on", pc_agent="on", monitors='{"S1":"0x12","kvm":"pc"}'
    )
    await at(hass, freezer, "08:00", monitors='{"S1":"0x11","kvm":"laptop"}')
    await run_to(hass, freezer, "08:05")

    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert running["start"] == utc("08:01")


async def test_the_kvm_key_is_not_taken_for_a_monitor(hass, hass_storage, freezer):
    entry = await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        monitors='{"S1":"0x12","kvm":"pc"}',
    )
    await run_to(hass, freezer, "07:55")

    reasons = state(hass, entry, "detection").attributes["gruende"]
    assert "Monitor S1" in str(reasons)  # the premise: monitors are judged at all
    assert "kvm" not in str(reasons).lower()


async def test_a_kvm_attribute_still_works_as_a_fallback(hass, hass_storage, freezer):
    await setup_detection(
        hass,
        freezer,
        presence="on",
        pc_agent="on",
        monitors=('{"S1":"0x12"}', {"kvm": "pc"}),
    )
    await at(hass, freezer, "08:00", monitors=('{"S1":"0x11"}', {"kvm": "laptop"}))
    await run_to(hass, freezer, "08:05")

    assert len(shadow_sessions(hass_storage)) == 1


# -- sensor outages never start or stop ----------------------------------------


async def test_unavailable_sensors_never_start_a_session(hass, hass_storage, freezer):
    await setup_detection(hass, freezer, power="unavailable")
    await at(hass, freezer, "08:00", presence="on")
    await run_to(hass, freezer, "08:30")
    assert shadow_sessions(hass_storage) == []

    await at(hass, freezer, "08:30", power="160.0", laptop="unavailable")
    await run_to(hass, freezer, "09:00")
    assert shadow_sessions(hass_storage) == []

    await at(hass, freezer, "09:00", laptop="home", presence="unavailable")
    await run_to(hass, freezer, "09:30")
    assert shadow_sessions(hass_storage) == []


async def test_an_outage_does_not_end_a_running_session(hass, hass_storage, freezer):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "09:00")
    await at(
        hass,
        freezer,
        "09:00",
        presence="unavailable",
        power="unavailable",
        laptop="unavailable",
    )
    await run_to(hass, freezer, "11:00")  # two hours: far beyond away + auto-stop

    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert running["end"] is None
    assert running["breaks"] == []

    await at(hass, freezer, "11:00", presence="on", power="160.0", laptop="home")
    await run_to(hass, freezer, "11:10")
    assert len(shadow_sessions(hass_storage)) == 1  # the same session, no restart
    assert shadow_sessions(hass_storage)[0]["end"] is None


# -- the PC takes over ---------------------------------------------------------


async def test_the_pc_waking_up_closes_the_session_at_that_moment(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "09:00")

    await at(
        hass,
        freezer,
        "09:00",
        pc_agent="on",
        pc_online="on",
        power="336.0",
        monitors=monitors('{"S1": "0x12"}', "pc"),
    )
    await run_to(hass, freezer, "09:02", step=30)

    (closed,) = exactly(shadow_sessions(hass_storage), 1)
    assert span(closed) == (utc("08:02"), utc("09:00"))
    assert closed["cause"] == "pc"
    await run_to(hass, freezer, "09:30")
    assert len(shadow_sessions(hass_storage)) == 1  # the PC is in use: no new start


async def test_the_amplifier_offsets_are_subtracted_from_the_power(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    assert len(shadow_sessions(hass_storage)) == 1
    await at(hass, freezer, "08:05", presence="off")
    await run_to(hass, freezer, "09:15")  # asked 08:10, closed 09:10 at 08:05

    # 160 W with the amp on and music playing is 160 - 40 - 20 = 100 W: only 59 W
    # over the 41 W base, below the 80 W threshold -> the laptop is not in use
    await at(hass, freezer, "09:15", amp="on", amp_music="playing", presence="on")
    await run_to(hass, freezer, "09:30")
    assert len(shadow_sessions(hass_storage)) == 1
