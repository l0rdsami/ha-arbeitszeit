from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.arbeitszeit.core.model import (
    Session,
    SessionKind,
    SessionSource,
)

from ._detect import advance, at, exactly, run_to, setup_detection, span, utc
from ._helpers import call, local
from ._store_data import stored
from .test_detection_restart import restart
from .test_einsatz_runtime import EINSATZ, calls_of
from .test_panel import admin_client
from .test_week_edits import send

SAT = "2026-12-12"
SUN = "2026-12-13"
FRI = "2026-12-11"
WED = "2026-12-09"
THU = "2026-12-10"


def when(day: str, clock: str) -> str:
    return f"{day} {clock}"


async def working(hass, freezer, day: str):
    entry = await setup_detection(
        hass, freezer, now=when(day, "07:50"), options=EINSATZ
    )
    await at(hass, freezer, when(day, "08:00"), presence="on", power="160.0")
    await run_to(hass, freezer, when(day, "08:05"))
    return entry


def stamp(day: str, text: str) -> str:
    return text if len(text) > 5 else when(day, text)


async def confirmed_call(hass, freezer, day, alarm, leaves, ends):
    await at(hass, freezer, when(day, alarm), einsatz_alarm="on")
    await at(hass, freezer, when(day, leaves), person="not_home", presence="off")
    await at(hass, freezer, stamp(day, ends), einsatz_alarm="off")
    await run_to(hass, freezer, local(stamp(day, ends)) + timedelta(minutes=10))


async def kept(hass, hass_storage) -> int:
    return len(calls_of(stored(hass_storage), "einsatz"))


async def test_a_saturday_call_is_visible_while_running_and_gone_after_it(
    hass, hass_storage, freezer
):
    ended = async_capture_events(hass, "arbeitszeit_einsatz_ended")
    await working(hass, freezer, SAT)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "10:04"), person="not_home", presence="off")
    await run_to(hass, freezer, when(SAT, "10:30"))

    running = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert running["end"] is None and running["confirmed"] is True

    await at(hass, freezer, when(SAT, "11:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:40"))

    work = exactly(calls_of(stored(hass_storage), "work"), 1)[0]
    assert work["end"] == utc(when(SAT, "10:00"))
    assert calls_of(stored(hass_storage), "einsatz") == []
    assert len(ended) == 1


async def test_an_unconfirmed_call_on_a_saturday_is_removed_when_it_ends(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await run_to(hass, freezer, when(SAT, "10:15"))
    assert await kept(hass, hass_storage) == 1

    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    assert await kept(hass, hass_storage) == 0


@pytest.mark.parametrize(
    ("day", "alarm", "leaves", "ends"),
    [
        (FRI, "18:00", "18:04", "19:00"),
        (SUN, "20:00", "20:04", "21:00"),
    ],
)
async def test_a_call_before_a_working_day_is_kept(
    hass, hass_storage, freezer, day, alarm, leaves, ends
):
    await working(hass, freezer, day)
    await confirmed_call(hass, freezer, day, alarm, leaves, ends)

    einsatz = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc(when(day, alarm)), utc(stamp(day, ends)))


async def test_an_unconfirmed_call_on_a_working_friday_is_kept(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(FRI, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(FRI, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(FRI, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(FRI, "11:10"))

    assert await kept(hass, hass_storage) == 1


async def test_urlaub_on_both_days_frees_the_call_but_a_working_next_day_keeps_it(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(WED, "07:50"), options=EINSATZ)
    await call(hass, "add_absence", start_date=WED, end_date=THU, kind="urlaub")
    await at(hass, freezer, when(WED, "20:00"), einsatz_alarm="on")
    await at(hass, freezer, when(WED, "20:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(WED, "20:40"))
    assert await kept(hass, hass_storage) == 0

    await call(hass, "delete_absence", date=WED)
    await call(hass, "delete_absence", date=THU)
    await call(hass, "add_absence", start_date=THU, end_date=THU, kind="urlaub")
    await at(hass, freezer, when(THU, "20:00"), einsatz_alarm="on")
    await at(hass, freezer, when(THU, "20:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(THU, "20:40"))
    assert await kept(hass, hass_storage) == 1


@pytest.mark.parametrize(
    ("kind", "marked"),
    [("buerotag", SAT), ("buerotag", SUN)],
)
async def test_a_buerotag_on_the_alarm_day_or_the_next_keeps_a_saturday_call(
    hass, hass_storage, freezer, kind, marked
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await call(hass, "add_absence", start_date=marked, end_date=marked, kind=kind)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    assert await kept(hass, hass_storage) == 1


async def test_a_gleittag_keeps_a_weekday_call(hass, hass_storage, freezer):
    await setup_detection(hass, freezer, now=when(WED, "07:50"), options=EINSATZ)
    await call(hass, "add_absence", start_date=WED, end_date=THU, kind="gleittag")
    await at(hass, freezer, when(WED, "20:00"), einsatz_alarm="on")
    await at(hass, freezer, when(WED, "20:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(WED, "20:40"))

    assert await kept(hass, hass_storage) == 1


@pytest.mark.parametrize(
    ("alarm", "ends"),
    [("21:30", "2026-12-12 22:30"), ("23:30", "2026-12-13 00:30")],
)
async def test_a_saturday_call_past_22_or_past_midnight_is_removed(
    hass, hass_storage, freezer, alarm, ends
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, alarm), einsatz_alarm="on")
    await at(hass, freezer, ends, einsatz_alarm="off")
    await run_to(hass, freezer, local(ends) + timedelta(minutes=10))

    assert await kept(hass, hass_storage) == 0


async def test_a_late_confirmation_of_a_removed_call_succeeds_and_brings_nothing_back(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))
    assert await kept(hass, hass_storage) == 0

    await call(hass, "confirm_einsatz", alarm_time=when(SAT, "10:01:00"))
    await run_to(hass, freezer, when(SAT, "12:00"))

    assert await kept(hass, hass_storage) == 0


async def test_the_removed_call_leaves_the_snapshot_until_it_expires(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    assert len(stored(hass_storage, "snapshot")["calls"]) == 1

    await call(hass, "confirm_einsatz", alarm_time=when(SAT, "10:00:00"))
    assert await kept(hass, hass_storage) == 0
    await at(hass, freezer, when(SUN, "11:05"))
    assert stored(hass_storage, "snapshot")["calls"] == []


async def test_absences_added_later_do_not_bring_a_removed_call_back(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    await call(hass, "add_absence", start_date=SAT, end_date=SAT, kind="buerotag")

    assert await kept(hass, hass_storage) == 0


async def test_a_call_with_a_note_is_kept_on_a_free_day(hass, hass_storage, freezer):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await run_to(hass, freezer, when(SAT, "10:15"))
    (running,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=running["id"], note="Brandwache")

    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    kept_one = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert kept_one["note"] == "Brandwache"
    assert kept_one["end"] == utc(when(SAT, "11:00"))


async def test_a_call_with_employer_hours_is_kept_on_a_free_day(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, now=when(SAT, "07:50"), options=EINSATZ)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await run_to(hass, freezer, when(SAT, "10:15"))
    (running,) = calls_of(stored(hass_storage), "einsatz")
    await call(
        hass, "edit_einsatz", session_id=running["id"], employer_credit_hours="0:30"
    )

    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    kept_one = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert kept_one["employer_credit_minutes"] == 30


async def test_stored_calls_of_free_days_are_not_touched_by_a_restart(
    hass, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, now=when(SAT, "12:00"), options=EINSATZ
    )
    entry.runtime_data.data.sessions = [
        Session(
            "old",
            SessionKind.EINSATZ,
            local(when(SAT, "10:00")),
            local(when(SAT, "11:00")),
            source=SessionSource.DETECTED,
            confirmed=True,
        )
    ]
    await restart(hass, entry, freezer, when(SAT, "12:30"))

    assert [s["id"] for s in calls_of(stored(hass_storage), "einsatz")] == ["old"]


async def test_a_restart_in_the_middle_of_a_saturday_call_decides_at_its_end(
    hass, hass_storage, freezer
):
    ended = async_capture_events(hass, "arbeitszeit_einsatz_ended")
    entry = await working(hass, freezer, SAT)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "10:04"), person="not_home", presence="off")
    await restart(hass, entry, freezer, when(SAT, "10:30"), einsatz_alarm="on")
    await run_to(hass, freezer, when(SAT, "10:40"))
    assert await kept(hass, hass_storage) == 1

    await at(hass, freezer, when(SAT, "11:00"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "11:10"))

    assert await kept(hass, hass_storage) == 0
    assert len(ended) == 1


async def test_the_end_sensor_after_a_restart_removes_a_saturday_call(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer, SAT)
    await at(hass, freezer, when(SAT, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(SAT, "10:04"), person="not_home", presence="off")
    await restart(hass, entry, freezer, when(SAT, "10:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(SAT, "10:35"))
    assert await kept(hass, hass_storage) == 1

    await at(hass, freezer, when(SAT, "10:40"), einsatz_end="on")
    await run_to(hass, freezer, when(SAT, "10:45"))

    assert await kept(hass, hass_storage) == 0


async def after_restart(hass, freezer, day: str):
    entry = await working(hass, freezer, day)
    await at(hass, freezer, when(day, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(day, "10:04"), person="not_home", presence="off")
    await restart(hass, entry, freezer, when(day, "10:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(day, "10:40"))
    return entry


async def test_the_panel_ends_an_unanswered_call_at_the_entered_end(
    hass, hass_ws_client, hass_storage, freezer
):
    ended = async_capture_events(hass, "arbeitszeit_einsatz_ended")
    await after_restart(hass, freezer, "2026-12-07")
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")

    msg = await send(
        client, "save_session", session_id=running["id"], end="2026-12-07 10:20:00"
    )

    assert msg["success"], msg
    einsatz = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert span(einsatz) == (utc("2026-12-07 10:00"), utc("2026-12-07 10:20"))
    assert [e.data["end"] for e in ended] == [utc("2026-12-07 10:20")]
    snapshot = stored(hass_storage, "snapshot")
    assert snapshot["einsatz"]["check_pending"] is False
    assert snapshot["calls"][0]["ended_at"] == utc("2026-12-07 10:20")
    assert snapshot["timers"]


async def test_the_panel_end_with_a_note_keeps_the_note(
    hass, hass_ws_client, hass_storage, freezer
):
    await after_restart(hass, freezer, SAT)
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")

    msg = await send(
        client,
        "save_session",
        session_id=running["id"],
        end="2026-12-12 10:20:00",
        note="Übung",
    )

    assert msg["success"], msg
    einsatz = exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]
    assert einsatz["note"] == "Übung"
    assert einsatz["end"] == utc("2026-12-12 10:20")


async def test_the_panel_end_of_an_unanswered_saturday_call_removes_it(
    hass, hass_ws_client, hass_storage, freezer
):
    await after_restart(hass, freezer, SAT)
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")

    msg = await send(
        client, "save_session", session_id=running["id"], end="2026-12-12 10:20:00"
    )

    assert msg["success"], msg
    assert await kept(hass, hass_storage) == 0


@pytest.mark.parametrize(
    ("end", "key"),
    [
        ("2026-12-07 09:30:00", "end_before_start"),
        ("2026-12-07 10:00:00", "end_before_start"),
        ("2026-12-07 11:00:00", "in_future"),
    ],
)
async def test_an_invalid_panel_end_changes_nothing(
    hass, hass_ws_client, hass_storage, freezer, end, key
):
    ended = async_capture_events(hass, "arbeitszeit_einsatz_ended")
    await after_restart(hass, freezer, "2026-12-07")
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")

    msg = await send(client, "save_session", session_id=running["id"], end=end)

    assert msg["error"]["translation_key"] == key
    assert calls_of(stored(hass_storage), "einsatz") == [running]
    assert ended == []


async def test_a_running_alarm_still_refuses_an_end_from_the_panel(
    hass, hass_ws_client, hass_storage, freezer
):
    await working(hass, freezer, "2026-12-07")
    await at(hass, freezer, "2026-12-07 10:00", einsatz_alarm="on")
    await at(hass, freezer, "2026-12-07 10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "2026-12-07 10:30")
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")

    msg = await send(
        client, "save_session", session_id=running["id"], end="2026-12-07 10:20:00"
    )

    assert msg["error"]["translation_key"] == "ends_with_alarm"
    assert calls_of(stored(hass_storage), "einsatz") == [running]


async def test_an_end_entered_days_later_does_not_expire_the_call_at_once(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await setup_detection(
        hass, freezer, now="2026-12-07 07:50", options=EINSATZ, person="not_home"
    )
    await at(hass, freezer, "2026-12-07 18:00", einsatz_alarm="on")
    await restart(hass, entry, freezer, "2026-12-07 18:30", einsatz_alarm="off")
    await run_to(hass, freezer, "2026-12-07 18:40")
    await advance(hass, freezer, "2026-12-09 08:00")
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")

    msg = await send(
        client,
        "save_session",
        session_id=running["id"],
        end="2026-12-07 19:00:00",
        note="Brand",
    )
    await advance(hass, freezer, "2026-12-09 08:30")

    assert msg["success"], msg
    (kept_one,) = calls_of(stored(hass_storage), "einsatz")
    assert kept_one["note"] == "Brand"
    assert kept_one["end"] == utc("2026-12-07 19:00")
    await advance(hass, freezer, "2026-12-10 08:30")
    assert calls_of(stored(hass_storage), "einsatz") == []


async def test_a_failed_save_of_an_end_with_a_note_changes_nothing(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await after_restart(hass, freezer, SAT)
    client = await admin_client(hass, hass_ws_client)
    (running,) = calls_of(stored(hass_storage), "einsatz")
    before = entry.runtime_data.engine.snapshot

    with patch.object(Store, "async_save", side_effect=OSError("disk full")):
        msg = await send(
            client,
            "save_session",
            session_id=running["id"],
            end=f"{SAT} 10:20:00",
            note="Brand",
        )

    assert msg["success"] is False
    assert entry.runtime_data.engine.snapshot == before
    (now,) = [s for s in entry.runtime_data.data.sessions if s.kind.value == "einsatz"]
    assert (now.end, now.note, now.source.value) == (None, "", "detected")
    assert entry.runtime_data.engine.snapshot.einsatz.check_pending is True

    msg = await send(
        client, "save_session", session_id=running["id"], end=f"{SAT} 10:20:00"
    )

    assert msg["success"], msg
    assert await kept(hass, hass_storage) == 0


async def test_edit_session_closes_an_unanswered_call_at_the_end(
    hass, hass_storage, freezer
):
    ended = async_capture_events(hass, "arbeitszeit_einsatz_ended")
    await after_restart(hass, freezer, "2026-12-07")
    (running,) = calls_of(stored(hass_storage), "einsatz")

    await call(
        hass, "edit_session", session_id=running["id"], end="2026-12-07 10:20:00"
    )
    await at(hass, freezer, "2026-12-07 15:00", einsatz_alarm="on")
    await run_to(hass, freezer, "2026-12-07 15:10")

    first, second = exactly(calls_of(stored(hass_storage), "einsatz"), 2)
    assert span(first) == (utc("2026-12-07 10:00"), utc("2026-12-07 10:20"))
    assert second["end"] is None
    assert [e.data["end"] for e in ended] == [utc("2026-12-07 10:20")]


async def test_edit_session_refuses_an_end_while_the_alarm_is_on(
    hass, hass_storage, freezer
):
    await working(hass, freezer, "2026-12-07")
    await at(hass, freezer, "2026-12-07 10:00", einsatz_alarm="on")
    await at(hass, freezer, "2026-12-07 10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "2026-12-07 10:30")
    (running,) = calls_of(stored(hass_storage), "einsatz")

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass, "edit_session", session_id=running["id"], end="2026-12-07 10:20:00"
        )

    assert err.value.translation_key == "ends_with_alarm"
    assert calls_of(stored(hass_storage), "einsatz") == [running]
