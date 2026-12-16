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
    run_to,
    setup_detection,
    span,
    utc,
)
from ._helpers import DOMAIN, call, entity_id, hours, local, state
from ._store_data import stored
from .test_detection_restart import restart
from .test_live_mode import cleared_tags
from .test_notifications import ON, notify_calls, phone_of, v

EINSATZ = {
    "einsatz_alarm": ENTITY["einsatz_alarm"],
    "einsatz_end": ENTITY["einsatz_end"],
}
LIVE = {**ON, **EINSATZ}
TAG = "arbeitszeit_einsatz"
EVENTS = ("einsatz_started", "einsatz_ended", "einsatz_check")


def calls_of(real: list[dict], kind: str) -> list[dict]:
    return [s for s in real if s["kind"] == kind]


async def working(hass, freezer, options=LIVE):
    entry = await setup_detection(hass, freezer, options=options)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")
    return entry


async def leave_for_call(hass, freezer, alarm: str, leaves: str) -> None:
    await at(hass, freezer, alarm, einsatz_alarm="on")
    await at(hass, freezer, leaves, person="not_home", presence="off")


def sent(calls, tag: str = TAG) -> list:
    return [
        c
        for c in calls
        if v(c)["data"].get("tag") == tag and v(c)["message"] != "clear_notification"
    ]


async def test_a_call_that_starts_when_leaving_home_closes_the_work_session(
    hass, hass_storage, freezer
):
    seen = {n: async_capture_events(hass, f"arbeitszeit_{n}") for n in EVENTS}
    entry = await working(hass, freezer)

    await leave_for_call(hass, freezer, "10:00", "10:04")
    await run_to(hass, freezer, "10:30")

    work = exactly(calls_of(stored(hass_storage), "work"), 1)[0]
    einsatz = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert span(work) == (utc("08:02"), utc("10:00"))
    assert einsatz["start"] == utc("10:00")
    assert einsatz["end"] is None
    assert einsatz["confirmed"] is True
    assert len(seen["einsatz_started"]) == 1
    assert seen["einsatz_ended"] == [] and seen["einsatz_check"] == []
    assert state(hass, entry, "status").state == "einsatz"


async def test_deleting_a_call_that_lost_its_alarm_frees_the_desk_for_new_work(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")
    running = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]

    await call(hass, "delete_session", session_id=running["id"])
    await at(hass, freezer, "11:00", person="home", presence="on", power="160.0")
    await run_to(hass, freezer, "11:10")

    assert calls_of(stored(hass_storage), "einsatz") == []
    assert calls_of(stored(hass_storage), "work")[-1]["start"] == utc("11:00")


async def test_deleting_a_running_call_clears_its_notification_without_an_end_message(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await run_to(hass, freezer, "10:30")
    assert [v(c)["message"] for c in sent(phone)] == ["Einsatz erkannt seit 10:00"]
    running = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]

    await call(hass, "delete_session", session_id=running["id"])
    await run_to(hass, freezer, "10:31")

    assert TAG in cleared_tags(phone)
    assert len(sent(phone)) == 1


@pytest.mark.parametrize(
    ("alarm", "off", "worked", "einsatz", "credited"),
    [
        ("14:32", "16:32", 6.5, 2.0, 0.5),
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

    einsatz = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("10:40"))
    ended = [c for c in sent(phone) if "beendet" in v(c)["message"].lower()]
    assert ended, "no message that the call has ended"


async def test_the_tap_beendet_jetzt_on_an_unconfirmed_call_sends_the_end_message(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")
    await run_to(hass, freezer, "10:35")
    (check,) = [c for c in sent(phone) if "läuft noch" in v(c)["message"]]
    assert v(check)["data"]["sticky"] is True

    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "ARBEITSZEIT_EINSATZ_ENDED"}
    )
    await hass.async_block_till_done()

    ended = [c for c in sent(phone) if "beendet" in v(c)["message"].lower()]
    assert ended, "no message that the call has ended"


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


async def test_the_einsatz_sensors_alone_are_enough(hass, hass_storage, freezer):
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

    einsatz = exactly(stored(hass_storage), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("11:00"))
    assert einsatz["confirmed"] is True


async def away_call(hass, freezer, options=LIVE):
    entry = await setup_detection(hass, freezer, options=options, person="not_home")
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")
    return entry


@pytest.mark.parametrize(
    ("alarm_time", "matches"),
    [
        ("2026-12-07 10:01:30", True),
        ("2026-12-07T09:00:00+00:00", True),
        ("2026-12-07 10:03:00", False),
    ],
)
async def test_a_confirmation_within_two_minutes_keeps_the_call_past_24_hours(
    hass, hass_storage, freezer, alarm_time, matches
):
    entry = await away_call(hass, freezer)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)

    if matches:
        await call(hass, "confirm_einsatz", alarm_time=alarm_time)
        assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)
    else:
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "confirm_einsatz", alarm_time=alarm_time)
        assert err.value.translation_key == "einsatz_no_match"
    [einsatz] = calls_of(stored(hass_storage), "einsatz")
    assert span(einsatz) == (utc("10:00"), utc("11:00"))
    assert einsatz["confirmed"] is matches
    await advance(hass, freezer, "2026-12-08 10:55")
    assert len(calls_of(stored(hass_storage), "einsatz")) == 1
    await advance(hass, freezer, "2026-12-08 11:05")

    left = calls_of(stored(hass_storage), "einsatz")
    assert len(left) == (1 if matches else 0)
    log = [e["verdict"] for e in stored(hass_storage, "detection_log")]
    assert log.count("einsatz_unconfirmed") == (0 if matches else 1)


async def test_confirm_einsatz_never_changes_a_work_session(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")
    work_before = calls_of(stored(hass_storage), "work")

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert calls_of(stored(hass_storage), "work") == work_before
    assert work_before[0]["end"] is None
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.0)


async def test_confirm_einsatz_of_a_confirmed_call_is_a_no_op(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")
    before = stored(hass_storage)

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert stored(hass_storage) == before


async def test_confirm_einsatz_without_the_sensors_has_nothing_to_match(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options={})
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")
    assert err.value.translation_key == "einsatz_no_match"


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

    assert await titles(hass, entry, "en") == ["Call-out (unconfirmed)"]

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert await titles(hass, entry, "en") == ["Call-out"]
