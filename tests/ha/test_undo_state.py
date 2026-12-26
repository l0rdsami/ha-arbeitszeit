from unittest.mock import patch

import pytest
from homeassistant.helpers.storage import Store

from ._detect import advance, at, exactly, run_to, setup_detection, span, utc
from ._helpers import call
from ._store_data import KEY, stored
from .test_detection_restart import restart
from .test_discard_undo import DISCARD_TAG, undo_messages
from .test_einsatz_runtime import LIVE, working
from .test_live_mode import (
    QUESTION_TAG,
    SESSION_TAG,
    asked,
    break_asked,
    cleared_tags,
    of_tag,
    press,
    status,
)
from .test_notifications import ON, phone_of, v
from .test_panel import non_admin_client


def messages(phone, tag):
    return [v(c)["message"] for c in of_tag(phone, tag)]


async def test_an_undo_brings_back_the_absence_and_the_question(
    hass, hass_storage, freezer
):
    phone_of(hass)
    entry = await asked(hass, freezer)
    await run_to(hass, freezer, "09:40")
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "09:41")

    await press(hass, "UNDO")

    assert status(hass, entry) == "nachfrage"
    assert entry.runtime_data.away_clock() == "09:00"
    assert entry.runtime_data.open_question()["since"] == "09:00"
    await run_to(hass, freezer, "13:00")
    (done,) = stored(hass_storage)
    assert done["end"] == utc("09:00")


async def test_an_undo_of_a_sofa_session_keeps_the_two_hour_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, options=ON)
    await advance(hass, freezer, "18:00")
    await call(hass, "start")
    await run_to(hass, freezer, "19:00")
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "19:01")

    await press(hass, "UNDO")

    await run_to(hass, freezer, "19:30")
    assert of_tag(phone, QUESTION_TAG) == []
    await run_to(hass, freezer, "20:01")
    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    assert v(question)["message"] == "Arbeitszeit läuft seit 18:00. Noch dabei?"


async def test_an_undo_with_the_two_hour_question_open_ends_it_at_the_question(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await setup_detection(hass, freezer, options=ON)
    await advance(hass, freezer, "18:00")
    await call(hass, "start")
    await run_to(hass, freezer, "20:05")
    await press(hass, "DISCARD")

    await press(hass, "UNDO")

    await run_to(hass, freezer, "22:00")
    (done,) = stored(hass_storage)
    assert done["end"] == utc("20:00")


async def test_an_undo_after_an_alarm_comes_back_closed_at_the_alarm(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "09:00", einsatz_alarm="on")
    await at(hass, freezer, "09:02", einsatz_alarm="on")
    await press(hass, "DISCARD")
    await at(hass, freezer, "09:03", person="not_home", presence="off")
    await run_to(hass, freezer, "09:04")

    await press(hass, "UNDO")

    works = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert [span(s) for s in works] == [(utc("08:02"), utc("09:00"))]
    (einsatz,) = [s for s in stored(hass_storage) if s["kind"] == "einsatz"]
    assert einsatz["confirmed"]


async def test_an_undo_long_after_an_alarm_comes_back_closed_at_the_alarm(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "09:00", einsatz_alarm="on")
    await at(hass, freezer, "09:02", einsatz_alarm="on")
    await press(hass, "DISCARD")
    await at(hass, freezer, "09:03", person="not_home", presence="off")
    await run_to(hass, freezer, "09:30")

    await press(hass, "UNDO")

    works = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert [span(s) for s in works] == [(utc("08:02"), utc("09:00"))]


async def test_an_undo_beside_an_unconfirmed_einsatz_runs_on_and_is_cut_by_leaving(
    hass, hass_storage, freezer
):
    phone_of(hass)
    entry = await working(hass, freezer)
    await at(hass, freezer, "09:00", einsatz_alarm="on")
    await at(hass, freezer, "09:02", einsatz_alarm="on")
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "09:03")

    await press(hass, "UNDO")

    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert work["end"] is None
    assert status(hass, entry) in ("arbeitet", "einsatz")
    await at(hass, freezer, "09:05", person="not_home", presence="off")
    await run_to(hass, freezer, "09:20")
    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert span(work) == (utc("08:02"), utc("09:00"))


async def test_an_undo_after_a_reload_shows_the_running_notification_again(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer, ON)
    await press(hass, "DISCARD")
    await restart(hass, entry, freezer, "08:07")
    before = len(of_tag(phone, SESSION_TAG))

    await press(hass, "UNDO")

    assert len(of_tag(phone, SESSION_TAG)) > before
    assert "08:02" in messages(phone, SESSION_TAG)[-1]
    assert SESSION_TAG not in cleared_tags(phone)[-1:]


@pytest.mark.parametrize("late", [False, True])
async def test_an_undo_brings_back_an_open_break_question(
    hass, hass_storage, freezer, late
):
    phone = phone_of(hass)
    entry = await break_asked(hass, freezer)
    (brk,) = stored(hass_storage)[0]["breaks"]
    await press(hass, "DISCARD")
    questions = len(of_tag(phone, QUESTION_TAG))
    await run_to(hass, freezer, "09:50" if late else "09:32")

    await press(hass, "UNDO")

    assert entry.runtime_data.engine.snapshot.pending_breaks == (brk["id"],)
    assert len(of_tag(phone, QUESTION_TAG)) == questions + 1
    assert "09:00–09:20" in messages(phone, QUESTION_TAG)[-1]
    assert [b.id for _, b in entry.runtime_data.waiting_breaks()] == [brk["id"]]


async def test_a_failed_save_of_an_undo_keeps_the_record(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)
    await press(hass, "DISCARD")
    before = stored(hass_storage)

    with patch.object(Store, "async_save", side_effect=OSError("disk full")):
        await press(hass, "UNDO")

    await hass.async_block_till_done()
    assert stored(hass_storage) == before
    assert hass_storage[KEY]["data"]["last_discard"] is not None
    assert DISCARD_TAG not in cleared_tags(phone)
    await press(hass, "UNDO")
    assert stored(hass_storage)[0]["end"] is None
    assert undo_messages(phone) == []


async def test_the_away_time_leaves_the_notification_on_return(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:06")
    assert "Weg seit 09:00" in messages(phone, SESSION_TAG)[-1]

    await at(hass, freezer, "09:10", presence="on")
    await run_to(hass, freezer, "09:15")

    assert "Weg seit" not in messages(phone, SESSION_TAG)[-1]


async def test_the_away_time_leaves_the_notification_after_midnight(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "23:00", presence="on", power="160.0")
    await run_to(hass, freezer, "23:05")
    await at(hass, freezer, "23:50", presence="off")
    await run_to(hass, freezer, "2026-12-07 23:57")
    await run_to(hass, freezer, "2026-12-08 00:00")
    assert "Weg seit 23:50" in messages(phone, SESSION_TAG)[-1]

    await at(hass, freezer, "2026-12-08 00:01", presence="on")
    await run_to(hass, freezer, "2026-12-08 00:05")

    assert "Weg seit" not in messages(phone, SESSION_TAG)[-1]


async def test_an_einsatz_entered_before_the_discard_does_not_cut_a_late_undo(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await working(hass, freezer)
    await run_to(hass, freezer, "14:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="10:00:00",
        end="10:30:00",
        kind="einsatz",
    )
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "14:10")

    await press(hass, "UNDO")

    works = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert [span(s) for s in works] == [(utc("08:02"), utc("14:00"))]


async def test_an_einsatz_confirmed_in_the_panel_does_not_cut_a_late_undo(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:50", einsatz_alarm="off")
    (einsatz,) = [s for s in stored(hass_storage) if s["kind"] == "einsatz"]
    await run_to(hass, freezer, "11:05")
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id(
        {"type": "arbeitszeit/confirm_session", "session_id": einsatz["id"]}
    )
    assert (await client.receive_json())["success"]
    await run_to(hass, freezer, "16:00")
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "16:10")

    await press(hass, "UNDO")

    works = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert [span(s) for s in works] == [(utc("08:02"), utc("16:00"))]


async def test_an_undo_that_would_count_a_minute_twice_is_refused(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "09:00", einsatz_alarm="on")
    await advance(hass, freezer, "09:02")
    await call(hass, "start")
    await run_to(hass, freezer, "09:05")
    await press(hass, "DISCARD")
    await at(hass, freezer, "09:06", person="not_home", presence="off")
    await run_to(hass, freezer, "09:07")

    await press(hass, "UNDO")

    assert [s for s in stored(hass_storage) if s["kind"] == "work"] == []
    assert len(undo_messages(phone)) == 1


async def test_a_break_is_clipped_with_the_session_at_the_alarm(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer, LIVE)
    await at(hass, freezer, "09:15", einsatz_alarm="on")
    await at(hass, freezer, "09:20", presence="on", einsatz_alarm="on")
    await run_to(hass, freezer, "09:23")
    await press(hass, "DISCARD")
    await at(hass, freezer, "09:24", person="not_home", presence="off")
    await run_to(hass, freezer, "09:25")

    await press(hass, "UNDO")

    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert span(work)[1] == utc("09:15")
    assert [(b["start"], b["end"]) for b in work["breaks"]] == [
        (utc("09:00"), utc("09:15"))
    ]
    assert "09:00–09:15" in messages(phone, QUESTION_TAG)[-1]
