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
from .test_live_mode import cleared_tags, of_tag, press
from .test_notifications import ON, notify_calls, phone_of, v
from .test_panel import admin_client

EINSATZ = {
    "einsatz_alarm": ENTITY["einsatz_alarm"],
    "einsatz_end": ENTITY["einsatz_end"],
}
LIVE = {**ON, **EINSATZ}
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


TAG = "arbeitszeit_einsatz"
CHECK = "Einsatz läuft noch?"


def pushes(phone) -> list[str]:
    return [v(c)["message"] for c in of_tag(phone, TAG)]


async def asked_after_restart(hass, freezer, day: str = DAY, **after):
    entry = await setup_detection(hass, freezer, now=f"{day} 07:50", options=LIVE)
    await at(hass, freezer, f"{day} 08:00", presence="on", power="160.0")
    await run_to(hass, freezer, f"{day} 08:05")
    await leave_for_call(hass, freezer, f"{day} 10:00", f"{day} 10:04")
    await restart(hass, entry, freezer, f"{day} 10:30", einsatz_alarm="off", **after)
    await run_to(hass, freezer, f"{day} 10:40")
    return entry


async def send(client, command: str, **extra) -> dict:
    await client.send_json_auto_id({"type": f"arbeitszeit/{command}", **extra})
    return await client.receive_json()


async def test_the_question_is_sent_once_and_the_button_ends_the_call_at_the_tap(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer)

    (check,) = of_tag(phone, TAG)
    assert v(check)["message"] == CHECK
    assert v(check)["data"]["sticky"] is True
    assert [a["title"] for a in v(check)["data"]["actions"]] == ["Beendet (jetzt)"]

    await press(hass, "EINSATZ_ENDED")

    einsatz = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc("10:00"), utc("10:40"))
    assert pushes(phone) == [CHECK]
    assert cleared_tags(phone).count(TAG) == 1


async def test_the_button_on_an_unconfirmed_call_ends_it_and_clears_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await restart(hass, entry, freezer, "10:30", einsatz_alarm="off")
    await run_to(hass, freezer, "10:35")
    assert pushes(phone) == [CHECK]

    await press(hass, "EINSATZ_ENDED")

    assert exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]["end"]
    assert TAG in cleared_tags(phone)


async def test_the_question_is_asked_on_a_free_day_too(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer, "2026-12-12")

    assert pushes(phone) == [CHECK]
    assert len(calls_of(stored(hass_storage), "einsatz")) == 1


async def test_the_end_sensor_clears_the_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer)
    assert TAG not in cleared_tags(phone)

    await at(hass, freezer, "10:50", einsatz_end="on")
    await run_to(hass, freezer, "10:55")

    assert cleared_tags(phone).count(TAG) == 1
    assert pushes(phone) == [CHECK]


async def test_deleting_the_call_clears_the_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer)
    running = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]

    await call(hass, "delete_session", session_id=running["id"])
    await run_to(hass, freezer, "10:45")

    assert cleared_tags(phone).count(TAG) == 1


async def test_a_new_alarm_clears_the_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer)

    await at(hass, freezer, "11:00", einsatz_alarm="on")
    await run_to(hass, freezer, "11:05")

    assert cleared_tags(phone).count(TAG) == 1
    assert pushes(phone) == [CHECK]


async def test_ending_in_the_panel_clears_the_question(
    hass, hass_ws_client, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer)
    running = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    client = await admin_client(hass, hass_ws_client)

    msg = await send(
        client, "save_session", session_id=running["id"], end=f"{DAY} 10:20:00"
    )

    assert msg["success"], msg
    assert cleared_tags(phone).count(TAG) == 1


async def test_a_restart_that_finds_the_question_settled_clears_it(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await asked_after_restart(hass, freezer)
    assert pushes(phone) == [CHECK]
    before = cleared_tags(phone).count(TAG)

    await restart(hass, entry, freezer, "10:50", einsatz_alarm="on")
    await run_to(hass, freezer, "10:55")

    assert cleared_tags(phone).count(TAG) > before
    assert pushes(phone) == [CHECK]


async def test_no_einsatz_push_is_sent_without_a_restart(hass, hass_storage, freezer):
    phone = phone_of(hass)
    direct = notify_calls(hass)
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await at(hass, freezer, "11:30", einsatz_alarm="off")
    await run_to(hass, freezer, "11:40")
    await at(hass, freezer, "13:00", einsatz_alarm="on")
    await run_to(hass, freezer, "13:15")
    await at(hass, freezer, "13:20", einsatz_alarm="off")
    await run_to(hass, freezer, "13:30")

    assert pushes(phone) == []
    assert [v(c)["message"] for c in phone if "insatz" in v(c)["message"]] == []
    assert direct == []
    assert len(calls_of(stored(hass_storage), "einsatz")) == 2


async def test_an_unconfirmed_call_sends_no_notification(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")

    assert pushes(phone) == []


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


async def test_edit_session_that_ends_a_free_day_call_reports_it_without_an_error(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked_after_restart(hass, freezer, "2026-12-12")
    (running,) = calls_of(stored(hass_storage), "einsatz")
    before = len(phone)

    result = await call(
        hass,
        "edit_session",
        session_id=running["id"],
        end="2026-12-12 10:20:00",
    )
    await hass.async_block_till_done()

    assert result == {"session": "Sa 12.12. 10:00\u201310:20 (Einsatz)"}
    assert calls_of(stored(hass_storage), "einsatz") == []
    assert of_tag(phone[before:], "arbeitszeit_beleg") == []


async def test_a_late_confirmed_call_is_open_like_any_other(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")

    def open_calls():
        attributes = state(hass, entry, "einsatz_credited_today").attributes
        return len(attributes["gutschrift_offen"])

    assert open_calls() == 0

    await call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")

    assert open_calls() == 1
