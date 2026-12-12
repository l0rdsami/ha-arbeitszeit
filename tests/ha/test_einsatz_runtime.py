"""PR 18: Einsatz in the runtime (IMPLEMENTATION §4, §5.4, §7.2-7.4, row 18).

The fake world is the one of the detection tests plus the two Einsatz sensors
(`einsatz_alarm` = the alarm automation running, `einsatz_end` = the fallback) and
the person. The notify script is the boundary; there is never a `notify.*` call.

The day (all synthetic, Mon 7 Dec 2026, Berlin = UTC+1): the work session starts
at 08:02. Leaving home for a call is the person turning `not_home` within 10
minutes of the alarm; a call that is not confirmed that way waits for the late
confirmation (`arbeitszeit.confirm_einsatz`).
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from ._detect import (
    DAY,
    ENTITY,
    IDLE_WORLD,
    OPTIONS,
    advance,
    at,
    exactly,
    put,
    real_sessions,
    run_to,
    setup_detection,
    shadow_sessions,
    span,
    utc,
)
from ._helpers import DOMAIN, call, entity_id, hours, local, state
from ._store_data import KEY
from .test_detection_restart import restart
from .test_notifications import ON, notify_calls, phone_of, v

EINSATZ = {
    "einsatz_alarm": ENTITY["einsatz_alarm"],
    "einsatz_end": ENTITY["einsatz_end"],
}
LIVE = {**ON, **EINSATZ, "detection_mode": "live"}
SHADOW = {**ON, **EINSATZ}
TAG = "arbeitszeit_einsatz"
EVENTS = ("einsatz_started", "einsatz_ended", "einsatz_check")


def calls_of(real: list[dict], kind: str) -> list[dict]:
    return [s for s in real if s["kind"] == kind]


async def working(hass, freezer, options=LIVE):
    """At the desk from 08:00: the work session has started at 08:02."""
    entry = await setup_detection(hass, freezer, options=options)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    return entry


async def leave_for_call(hass, freezer, alarm: str, leaves: str) -> None:
    """The alarm at `alarm`, the person leaves home (and the desk) at `leaves`."""
    await at(hass, freezer, alarm, einsatz_alarm="on")
    await at(hass, freezer, leaves, person="not_home", presence="off")


def sent(calls, tag: str = TAG) -> list:
    return [
        c
        for c in calls
        if v(c)["data"].get("tag") == tag and v(c)["message"] != "clear_notification"
    ]


# -- the full flow --


async def test_a_call_that_starts_when_leaving_home_closes_the_work_session(
    hass, hass_storage, freezer
):
    seen = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in EVENTS}
    await working(hass, freezer)

    await leave_for_call(hass, freezer, "10:00", "10:04")
    await run_to(hass, freezer, "10:30")

    work = exactly(calls_of(real_sessions(hass_storage), "work"), 1)[0]
    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert span(work) == (utc("08:02"), utc("10:00"))  # closed at the alarm time
    assert einsatz["start"] == utc("10:00")
    assert einsatz["end"] is None  # the call is running
    assert einsatz["confirmed"] is True
    assert len(seen["einsatz_started"]) == 1
    assert seen["einsatz_ended"] == [] and seen["einsatz_check"] == []
    assert state(hass, entry_of(hass), "status").state == "einsatz"


def entry_of(hass):
    return hass.config_entries.async_entries("arbeitszeit")[0]


async def test_the_call_ends_when_the_alarm_sensor_goes_off(
    hass, hass_storage, freezer
):
    seen = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in EVENTS}
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")

    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")

    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("11:30"))
    assert len(seen["einsatz_ended"]) == 1
    assert state(hass, entry_of(hass), "status").state == "inaktiv"


@pytest.mark.parametrize(
    ("alarm", "off", "worked", "einsatz", "credited"),
    [
        # S-L2: 6:30 worked + 2:00 call -> credit 0:30 (target 7:00), 7:00 counted
        ("14:32", "16:32", 6.5, 2.0, 0.5),
        # S-L3: 8:00 worked + 1:00 call -> credit 0 (target already reached)
        ("16:02", "17:02", 8.0, 1.0, 0.0),
    ],
)
async def test_the_credit_of_a_call_follows_the_ledger(
    hass, hass_storage, freezer, alarm, off, worked, einsatz, credited
):
    entry = await working(hass, freezer)
    leave = f"{alarm[:3]}{int(alarm[3:]) + 3:02d}"
    await leave_for_call(hass, freezer, alarm, leave)
    await at(hass, freezer, off, einsatz_alarm="off")
    await run_to(hass, freezer, f"{int(off[:2]) + 0}:{int(off[3:]) + 5:02d}")

    assert hours(hass, entry, "einsatz_today") == pytest.approx(einsatz)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(credited)
    assert hours(hass, entry, "today") == pytest.approx(worked + credited)


async def test_no_work_starts_while_a_confirmed_call_runs(hass, hass_storage, freezer):
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")

    # somebody sits at the desk with the laptop busy during the call
    await at(hass, freezer, "10:30", presence="on", power="160.0")
    await run_to(hass, freezer, "10:45")

    assert len(calls_of(real_sessions(hass_storage), "work")) == 1


async def test_a_call_that_is_not_left_home_for_waits_unconfirmed(
    hass, hass_storage, freezer
):
    seen = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in EVENTS}
    entry = await working(hass, freezer)

    # alarm at the desk, nobody leaves home within 10 minutes
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")

    work = exactly(calls_of(real_sessions(hass_storage), "work"), 1)[0]
    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert work["end"] is None  # the work session is untouched
    assert einsatz["confirmed"] is False
    assert span(einsatz) == (utc("10:00"), utc("11:00"))
    assert seen["einsatz_started"] == []
    # an unconfirmed call earns no credit
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)


# -- restart --


async def test_a_restart_with_the_alarm_off_keeps_the_call_open_and_asks(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seen = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in EVENTS}
    entry = await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")

    # HA restarts at 10:30; the alarm automation's run is lost: the sensor is off
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")

    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert einsatz["end"] is None  # "off" at startup is not an end
    assert len(seen["einsatz_check"]) == 1
    (question,) = exactly(
        [c for c in sent(phone) if "läuft noch" in v(c)["message"]], 1
    )
    assert v(question)["data"]["actions"] == [
        {"action": "ARBEITSZEIT_EINSATZ_ENDED", "title": "Beendet (jetzt)"}
    ]

    # the end sensor (the „Einsatzende“ phone notification) closes it at that time
    await at(hass, freezer, "11:20", einsatz_end="on")
    await run_to(hass, freezer, "11:30")
    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("11:20"))
    assert len(seen["einsatz_ended"]) == 1


async def test_a_restart_with_the_alarm_still_on_asks_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seen = async_capture_events(hass, "arbeitszeit_einsatz_check")
    entry = await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")

    await restart(hass, entry, freezer, "10:30", einsatz_alarm="on")

    assert seen == []
    assert [c for c in sent(phone) if "läuft noch" in v(c)["message"]] == []
    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert einsatz["end"] is None


async def test_the_tap_beendet_jetzt_closes_the_call_at_the_tap(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")

    await run_to(hass, freezer, "10:40")
    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "ARBEITSZEIT_EINSATZ_ENDED"}
    )
    await hass.async_block_till_done()

    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("10:40"))
    ended = [c for c in sent(phone) if "beendet" in v(c)["message"].lower()]
    assert ended, "no message that the call has ended"


async def test_the_tap_beendet_jetzt_works_in_shadow_mode_too(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer, options=SHADOW)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")
    assert [c for c in sent(phone) if "läuft noch" in v(c)["message"]]

    await run_to(hass, freezer, "10:40")
    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "ARBEITSZEIT_EINSATZ_ENDED"}
    )
    await hass.async_block_till_done()

    einsatz = exactly(real_sessions(hass_storage), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("10:40"))
    assert [c for c in phone if v(c)["message"].startswith("Nicht übernommen")] == []


async def test_the_tap_without_a_question_is_refused(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)

    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "ARBEITSZEIT_EINSATZ_ENDED"}
    )
    await hass.async_block_till_done()

    assert [c for c in phone if v(c)["message"].startswith("Nicht übernommen")]


# -- notifications: only through the script --


async def test_started_and_ended_are_sent_through_the_notify_script_only(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    direct = notify_calls(hass)
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")

    messages = [v(c)["message"] for c in sent(phone)]
    assert len(messages) == 2
    assert "Einsatz" in messages[0] and "10:00" in messages[0]
    assert "Einsatz" in messages[1] and "11:30" in messages[1]
    assert all(v(c)["persons"] == [ENTITY["person"]] for c in sent(phone))
    assert direct == []


async def test_an_unconfirmed_call_sends_no_notification(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")

    assert sent(phone) == []


async def test_no_notification_without_a_script(hass, hass_storage, freezer):
    direct = notify_calls(hass)
    await working(hass, freezer, options={**EINSATZ, "detection_mode": "live"})
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")

    assert direct == []


# -- shadow mode: the call is a fact, the detected work is only a proposal --


async def test_in_shadow_mode_the_call_is_real_and_closes_the_detected_session(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    started = async_capture_events(hass, "arbeitszeit_einsatz_started")
    await working(hass, freezer, options=SHADOW)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")

    einsatz = exactly(real_sessions(hass_storage), 1)[0]
    assert einsatz["kind"] == "einsatz"
    assert span(einsatz) == (utc("10:00"), utc("11:30"))
    (detected,) = exactly(shadow_sessions(hass_storage), 1)
    assert detected["end"] == utc("10:00")
    assert len(started) == 1
    assert len(sent(phone)) == 2


# -- only the Einsatz sensors set up --


async def test_the_einsatz_sensors_alone_are_enough(hass, hass_storage, freezer):
    # not `setup_detection`: it always adds every detection source
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config.language = "en"
    freezer.move_to(local(f"{DAY} 07:50"))
    put(hass, **{k: v_ for k, v_ in IDLE_WORLD.items() if k.startswith("einsatz")})
    put(hass, person="home")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Arbeitszeit",
        options={"person": ENTITY["person"], **EINSATZ},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not any(k in entry.options for k in OPTIONS if k != "person")

    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:03", person="not_home")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:05")

    einsatz = exactly(real_sessions(hass_storage), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("11:00"))
    assert einsatz["confirmed"] is True


# -- late confirmation --


async def away_call(hass, freezer, options=LIVE):
    """Alarm at 10:00 while the person is already away (unconfirmed), over 11:00."""
    entry = await setup_detection(hass, freezer, options=options, person="not_home")
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")
    return entry


async def test_confirm_einsatz_confirms_the_matching_call(hass, hass_storage, freezer):
    entry = await away_call(hass, freezer)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)
    before = [s for s in real_sessions(hass_storage) if s["kind"] == "work"]

    # 1 minute 30 off is within ±2 minutes; a naive time is local time
    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:01:30")

    einsatz = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)[0]
    assert einsatz["confirmed"] is True
    assert span(einsatz) == (utc("10:00"), utc("11:00"))
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)
    assert [s for s in real_sessions(hass_storage) if s["kind"] == "work"] == before


async def test_confirm_einsatz_never_changes_a_work_session(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")
    work_before = calls_of(real_sessions(hass_storage), "work")

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert calls_of(real_sessions(hass_storage), "work") == work_before
    assert work_before[0]["end"] is None
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)


async def test_confirm_einsatz_without_a_match_is_an_error_and_changes_nothing(
    hass, hass_storage, freezer
):
    await away_call(hass, freezer)
    before = calls_of(real_sessions(hass_storage), "einsatz")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:03:00")

    assert err.value.translation_key == "einsatz_no_match"
    assert calls_of(real_sessions(hass_storage), "einsatz") == before
    assert before[0]["confirmed"] is False


async def test_confirm_einsatz_of_a_confirmed_call_is_a_no_op(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")
    before = real_sessions(hass_storage)

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert real_sessions(hass_storage) == before


async def test_confirm_einsatz_accepts_a_time_with_offset(hass, hass_storage, freezer):
    await away_call(hass, freezer)

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07T09:00:00+00:00")

    (einsatz,) = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)
    assert einsatz["confirmed"] is True


async def test_confirm_einsatz_without_the_sensors_has_nothing_to_match(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options={})
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")
    assert err.value.translation_key == "einsatz_no_match"


# -- 24 hours --


async def test_a_call_unconfirmed_24_hours_after_its_end_is_discarded_and_logged(
    hass, hass_storage, freezer
):
    await away_call(hass, freezer)  # ended 11:00

    await advance(hass, freezer, "2026-12-08 10:55")
    assert len(calls_of(real_sessions(hass_storage), "einsatz")) == 1

    await advance(hass, freezer, "2026-12-08 11:05")

    assert calls_of(real_sessions(hass_storage), "einsatz") == []
    log = hass_storage[KEY]["data"]["detection_log"]
    assert [e["verdict"] for e in log].count("einsatz_unconfirmed") == 1


async def test_a_call_confirmed_late_survives_the_24_hours(hass, hass_storage, freezer):
    await away_call(hass, freezer)
    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    await advance(hass, freezer, "2026-12-08 11:30")

    (einsatz,) = exactly(calls_of(real_sessions(hass_storage), "einsatz"), 1)
    assert einsatz["confirmed"] is True


# -- calendar --


async def titles(hass, entry, language: str) -> list[str]:
    hass.config.language = language
    eid = entity_id(entry, hass, "calendar", "calendar")
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": eid,
            "start_date_time": local("2026-12-07 00:00").isoformat(),
            "end_date_time": local("2026-12-08 00:00").isoformat(),
        },
        blocking=True,
        return_response=True,
    )
    return [e["summary"] for e in result[eid]["events"]]


async def test_the_calendar_shows_an_unconfirmed_call_as_such(
    hass, hass_storage, freezer
):
    entry = await away_call(hass, freezer)

    assert await titles(hass, entry, "de") == ["Einsatz (unbestätigt)"]
    assert await titles(hass, entry, "en") == ["Call-out (unconfirmed)"]

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert await titles(hass, entry, "de") == ["Einsatz"]
    assert await titles(hass, entry, "en") == ["Call-out"]
