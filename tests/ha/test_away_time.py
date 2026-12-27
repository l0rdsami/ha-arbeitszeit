from datetime import datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import Gap, Session, SessionKind

from ._detect import at, exactly, put, run_to, setup_detection, span, utc
from ._helpers import call, local
from ._store_data import stored
from .test_detection_options import full_learner, learned_file
from .test_detection_restart import restart
from .test_live_mode import (
    LIVE,
    QUESTION_TAG,
    action_ids,
    asked,
    button,
    cleared_tags,
    of_tag,
    press,
    refusals,
    tap,
)
from .test_notifications import phone_of, v
from .test_panel import non_admin_client
from .test_snapshot_compat import ASKING, WORK, seed

D = "2026-12-07"
PC_ON = {"pc_agent": "on", "pc_online": "on"}
LAPTOP_DESK = {
    "laptop": "not_home",
    "pc_agent": "on",
    "monitors": '{"kvm": "laptop"}',
}


def sessions(hass_storage) -> list[dict]:
    return sorted(stored(hass_storage), key=lambda s: s["start"])


def breaks(session: dict) -> list[tuple[str, str, str]]:
    return [(b["start"], b["end"], b["status"]) for b in session["breaks"]]


def questions(phone) -> list[str]:
    return [
        v(c)["message"]
        for c in of_tag(phone, QUESTION_TAG)
        if "Pause" in v(c)["message"]
    ]


def gap_notes(phone) -> list:
    return [
        c
        for c in phone
        if v(c)["data"].get("tag", "").startswith("arbeitszeit_luecke")
        and v(c)["message"] != "clear_notification"
    ]


def gap_texts(phone) -> list[str]:
    return [v(c)["message"] for c in gap_notes(phone)]


def gap_cleared(phone) -> int:
    return len([t for t in cleared_tags(phone) if t.startswith("arbeitszeit_luecke")])


def minutes(entry) -> int:
    return round(entry.runtime_data.today_worked() / timedelta(minutes=1))


async def pc_on_during_question(hass, freezer):
    entry = await asked(hass, freezer)
    await at(hass, freezer, "09:20", **PC_ON)
    await run_to(hass, freezer, "09:22")
    return entry


async def test_the_pc_ends_the_session_and_the_absence_is_asked_as_a_break(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await pc_on_during_question(hass, freezer)

    (done,) = exactly(sessions(hass_storage), 1)
    assert span(done) == (utc("08:02"), utc("09:20"))
    assert breaks(done) == [(utc("09:00"), utc("09:20"), "pending")]
    assert questions(phone) == ["Pause 09:00\N{EN DASH}09:20 (20 min) abziehen?"]
    assert minutes(entry) == 78

    await press(hass, f"BREAK_DEDUCT_{done['breaks'][0]['id']}")

    assert minutes(entry) == 58
    assert QUESTION_TAG in cleared_tags(phone)


async def test_a_late_answer_to_the_replaced_away_question_does_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    late = button(phone, "STOP_LEFT")
    await at(hass, freezer, "09:20", **PC_ON)
    await run_to(hass, freezer, "09:22")
    before = sessions(hass_storage)

    await tap(hass, late)

    assert sessions(hass_storage) == before
    exactly(refusals(phone), 1)


async def test_the_pc_three_minutes_after_leaving_asks_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await at(hass, freezer, "09:00", presence="off")
    await at(hass, freezer, "09:03", **PC_ON)
    await run_to(hass, freezer, "09:10")

    (done,) = exactly(sessions(hass_storage), 1)
    assert (done["end"], done["breaks"]) == (utc("09:03"), [])
    assert questions(phone) == []


async def test_the_pc_after_the_desk_return_asks_only_once(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, "09:20", presence="on")
    await run_to(hass, freezer, "09:25")
    await at(hass, freezer, "09:30", **PC_ON)
    await run_to(hass, freezer, "09:32")

    (done,) = exactly(sessions(hass_storage), 1)
    assert breaks(done) == [(utc("09:00"), utc("09:20"), "pending")]
    assert len(questions(phone)) == 1


async def test_the_new_absence_replaces_an_older_unanswered_break(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, "09:20", presence="on")
    await at(hass, freezer, "11:00", presence="off")
    await run_to(hass, freezer, "11:06")
    await at(hass, freezer, "11:10", **PC_ON)
    await run_to(hass, freezer, "11:12")

    (done,) = exactly(sessions(hass_storage), 1)
    assert breaks(done) == [
        (utc("09:00"), utc("09:20"), "kept"),
        (utc("11:00"), utc("11:10"), "pending"),
    ]
    assert questions(phone)[-1] == ("Pause 11:00\N{EN DASH}11:10 (10 min) abziehen?")


async def test_a_pc_shorter_than_its_debounce_leaves_the_question_open(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, f"{D} 09:20:00", **PC_ON)
    await at(hass, freezer, f"{D} 09:20:10", pc_agent="off", pc_online="off")
    await run_to(hass, freezer, "09:25")
    await press(hass, "CONTINUE")

    (running,) = exactly(sessions(hass_storage), 1)
    assert (running["end"], running["breaks"]) == (None, [])
    assert questions(phone) == []


async def test_the_break_of_a_session_ended_by_the_pc_survives_a_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await pc_on_during_question(hass, freezer)
    action = button(
        phone, f"BREAK_DEDUCT_{sessions(hass_storage)[0]['breaks'][0]['id']}"
    )

    await restart(hass, entry, freezer, "09:30")
    await tap(hass, action)

    assert breaks(sessions(hass_storage)[0])[0][2] == "deducted"
    assert minutes(entry) == 58


async def unanswered(hass, freezer):
    entry = await asked(hass, freezer)
    await run_to(hass, freezer, "10:10")
    return entry


async def back(hass, freezer, when: str = "10:30"):
    entry = await unanswered(hass, freezer)
    await at(hass, freezer, when, presence="on")
    await run_to(hass, freezer, "10:35")
    return entry


async def test_coming_back_after_an_unanswered_end_asks_about_the_gap_once(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await back(hass, freezer)

    old, new = exactly(sessions(hass_storage), 2)
    assert (old["end"], new["start"]) == (utc("09:00"), utc("10:30"))
    (note,) = exactly(gap_notes(phone), 1)
    assert v(note)["message"] == (
        "09:00\N{EN DASH}10:30 nicht gezählt. War das Arbeit?"
    )
    assert (v(note)["data"]["channel"], v(note)["data"]["sticky"]) == (
        "Arbeitszeit",
        True,
    )
    assert action_ids(note) == [
        (f"ARBEITSZEIT_GAP_WORK:{old['id']}:{new['id']}", "War Arbeit"),
        (f"ARBEITSZEIT_GAP_PAUSE:{old['id']}:{new['id']}", "War Pause"),
    ]


async def test_war_arbeit_moves_the_start_back_and_a_second_tap_is_refused(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await back(hass, freezer)
    action = button(phone, "GAP_WORK")

    await tap(hass, action)

    assert [span(s) for s in sessions(hass_storage)] == [
        (utc("08:02"), utc("09:00")),
        (utc("09:00"), None),
    ]
    assert minutes(entry) == 58 + 95
    assert gap_cleared(phone) == 1

    before = sessions(hass_storage)
    await tap(hass, action)

    assert sessions(hass_storage) == before
    exactly(refusals(phone), 1)


async def test_war_pause_counts_nothing_and_clears_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await back(hass, freezer)

    await press(hass, "GAP_PAUSE")

    assert sessions(hass_storage)[1]["start"] == utc("10:30")
    assert minutes(entry) == 58 + 5
    assert gap_cleared(phone) == 1


async def test_war_arbeit_works_after_the_new_session_ended_and_a_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await back(hass, freezer)
    action = button(phone, "GAP_WORK")
    await call(hass, "stop")
    await restart(hass, entry, freezer, "11:00")
    assert len(gap_texts(phone)) == 1

    await tap(hass, action)

    assert span(sessions(hass_storage)[1]) == (utc("09:00"), utc("10:35"))


@pytest.mark.parametrize("kind", ["work", "einsatz"])
async def test_war_arbeit_fills_only_the_time_around_another_entry(
    hass, hass_storage, freezer, kind
):
    phone_of(hass)
    await back(hass, freezer)
    await call(hass, "add_session", date=D, start="09:15", end="09:45", kind=kind)

    await press(hass, "GAP_WORK")

    assert [(s["kind"], *span(s)) for s in sessions(hass_storage)[1:]] == [
        ("work", utc("09:00"), utc("09:15")),
        (kind, utc("09:15"), utc("09:45")),
        ("work", utc("09:45"), None),
    ]


async def test_an_alarm_in_between_does_not_hide_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await unanswered(hass, freezer)
    options = {**entry.options, "einsatz_alarm": "binary_sensor.test_einsatz_aktiv"}
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()
    await at(hass, freezer, "10:12", einsatz_alarm="on")
    await at(hass, freezer, "10:16", einsatz_alarm="off")
    await at(hass, freezer, "10:30", presence="on")
    await run_to(hass, freezer, "10:35")

    assert gap_texts(phone) == [
        "09:00\N{EN DASH}10:12, 10:16\N{EN DASH}10:30 nicht gezählt. War das Arbeit?"
    ]


async def test_the_message_follows_the_uncounted_times(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await back(hass, freezer)
    await call(hass, "add_session", date=D, start="09:20", end="10:20")
    await hass.async_block_till_done()
    added = next(s for s in sessions(hass_storage) if s["start"] == utc("09:20"))
    await call(hass, "delete_session", session_id=added["id"])
    await hass.async_block_till_done()

    whole = "09:00\N{EN DASH}10:30 nicht gezählt. War das Arbeit?"
    parts = (
        "09:00\N{EN DASH}09:20, 10:20\N{EN DASH}10:30 nicht gezählt. War das Arbeit?"
    )
    assert gap_texts(phone) == [whole, parts, whole]
    assert len({v(c)["data"]["tag"] for c in gap_notes(phone)}) == 1


async def test_the_repeated_hour_in_autumn_is_asked_in_full(hass, freezer):
    entry = await setup_detection(hass, freezer, now="2026-10-25 08:00", options=LIVE)
    runtime = entry.runtime_data
    tz = runtime.tz
    first = datetime(2026, 10, 25, 2, tzinfo=tz)
    runtime.data.sessions = [
        Session("a", SessionKind.WORK, first, first.replace(minute=50))
    ]
    gap = Gap(first, None, first.replace(minute=20, fold=1), "b")

    ((start, end),) = runtime.uncounted(gap)

    assert end - start == timedelta(minutes=30)


async def test_an_edited_old_session_makes_the_question_old(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await back(hass, freezer)
    action = button(phone, "GAP_WORK")
    old = sessions(hass_storage)[0]
    await call(
        hass, "edit_session", session_id=old["id"], end=local("2026-12-07 09:30")
    )
    before = sessions(hass_storage)

    await tap(hass, action)

    assert sessions(hass_storage) == before
    assert gap_cleared(phone) == 1
    exactly(refusals(phone), 1)


async def test_a_deleted_new_session_makes_the_question_old(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await back(hass, freezer)
    action = button(phone, "GAP_WORK")
    await call(hass, "delete_session", session_id=sessions(hass_storage)[1]["id"])
    before = sessions(hass_storage)

    await tap(hass, action)

    assert sessions(hass_storage) == before
    exactly(refusals(phone), 1)


async def test_the_question_is_gone_the_next_day(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await back(hass, freezer)
    action = button(phone, "GAP_WORK")
    await call(hass, "stop")
    await run_to(hass, freezer, "2026-12-08 00:05", step=600)
    before = sessions(hass_storage)

    await tap(hass, action)

    assert sessions(hass_storage) == before
    exactly(refusals(phone), 1)


async def test_no_question_when_work_starts_the_next_day(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await unanswered(hass, freezer)
    await run_to(hass, freezer, "2026-12-08 08:00", step=600)
    await call(hass, "start")

    assert gap_texts(phone) == []


async def test_a_start_by_hand_asks_too(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await unanswered(hass, freezer)
    await run_to(hass, freezer, "10:20")
    await call(hass, "start")
    await hass.async_block_till_done()

    assert gap_texts(phone) == ["09:00\N{EN DASH}10:20 nicht gezählt. War das Arbeit?"]


async def left(hass, freezer):
    await press(hass, "STOP_LEFT")


async def now(hass, freezer):
    await press(hass, "STOP_NOW")


async def stop(hass, freezer):
    await call(hass, "stop")


async def pc(hass, freezer):
    put(hass, **PC_ON)
    await run_to(hass, freezer, "09:12")
    put(hass, pc_agent="off", pc_online="off")


@pytest.mark.parametrize("end", [left, now, stop, pc])
async def test_no_question_after_an_end_the_user_knows_about(
    hass, hass_storage, freezer, end
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await run_to(hass, freezer, "09:10")
    await end(hass, freezer)
    await run_to(hass, freezer, "09:30")
    await call(hass, "start")
    await hass.async_block_till_done()

    assert gap_texts(phone) == []


async def test_two_absences_on_one_day_are_asked_one_by_one(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await back(hass, freezer)
    await at(hass, freezer, "11:00", presence="off")
    await run_to(hass, freezer, "12:10")
    await at(hass, freezer, "12:30", presence="on")
    await run_to(hass, freezer, "12:35")

    assert gap_texts(phone) == [
        "09:00\N{EN DASH}10:30 nicht gezählt. War das Arbeit?",
        "11:00\N{EN DASH}12:30 nicht gezählt. War das Arbeit?",
    ]
    first, second = [action_ids(c)[0][0] for c in gap_notes(phone)]
    await tap(hass, first)
    await tap(hass, second)

    assert [span(s) for s in sessions(hass_storage)] == [
        (utc("08:02"), utc("09:00")),
        (utc("09:00"), utc("11:00")),
        (utc("11:00"), None),
    ]


async def test_the_panel_shows_the_question_and_answering_it_there_clears_the_phone(
    hass, hass_storage, freezer, hass_ws_client
):
    phone = phone_of(hass)
    await back(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)

    await client.send_json_auto_id({"type": "arbeitszeit/week"})
    (gap,) = (await client.receive_json())["result"]["gaps"]
    assert gap["times"] == "09:00\N{EN DASH}10:30"

    await client.send_json_auto_id(
        {
            "type": "arbeitszeit/answer_gap",
            "session_id": gap["session_id"],
            "previous_id": gap["previous_id"],
            "work": True,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    assert sessions(hass_storage)[1]["start"] == utc("09:00")
    assert gap_cleared(phone) == 1
    await client.send_json_auto_id({"type": "arbeitszeit/week"})
    assert (await client.receive_json())["result"]["gaps"] == []


async def laptop_desk(hass, freezer):
    entry = await setup_detection(hass, freezer, options=LIVE, **LAPTOP_DESK)
    await at(hass, freezer, "08:30", presence="on")
    return entry


async def walked_off(hass, freezer):
    entry = await laptop_desk(hass, freezer)
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await run_to(hass, freezer, "08:38")
    return entry


async def test_a_laptop_that_comes_up_after_leaving_starts_an_away_session(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await walked_off(hass, freezer)

    (running,) = exactly(sessions(hass_storage), 1)
    assert span(running) == (utc(f"{D} 08:36:20"), None)
    assert entry.runtime_data.engine.snapshot.state.value == "away"

    await run_to(hass, freezer, "08:42")

    assert "Weg seit 08:36. Arbeitszeit beenden?" in [
        v(c)["message"] for c in of_tag(phone, QUESTION_TAG)
    ]


async def test_unanswered_it_is_not_kept_and_asked_when_work_starts_again(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await walked_off(hass, freezer)
    await run_to(hass, freezer, "09:45")
    assert sessions(hass_storage) == []

    await at(hass, freezer, "10:00", presence="on")
    await run_to(hass, freezer, "10:05")

    assert gap_texts(phone) == ["08:36\N{EN DASH}10:00 nicht gezählt. War das Arbeit?"]
    await press(hass, "GAP_WORK")
    assert [span(s) for s in sessions(hass_storage)] == [(utc(f"{D} 08:36:20"), None)]


async def test_coming_back_in_time_keeps_the_session(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await walked_off(hass, freezer)
    await at(hass, freezer, "08:39", presence="on")
    await run_to(hass, freezer, "08:50")

    assert [span(s) for s in sessions(hass_storage)] == [(utc(f"{D} 08:36:20"), None)]
    assert of_tag(phone, QUESTION_TAG) == []


async def test_als_ich_gegangen_bin_keeps_nothing_and_asks_nothing_later(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await walked_off(hass, freezer)
    await run_to(hass, freezer, "08:42")
    await press(hass, "STOP_LEFT")
    await at(hass, freezer, "10:00", presence="on")
    await run_to(hass, freezer, "10:05")

    assert [span(s) for s in sessions(hass_storage)] == [(utc("10:00"), None)]
    assert gap_texts(phone) == []


async def test_an_earlier_gap_stays_when_the_walked_off_session_is_dropped(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await laptop_desk(hass, freezer)
    await at(hass, freezer, "08:31", laptop="home")
    await run_to(hass, freezer, "08:40")
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "10:10")
    await at(hass, freezer, "10:20", laptop="not_home", presence="on")
    await at(hass, freezer, f"{D} 10:25:00", presence="off")
    await at(hass, freezer, f"{D} 10:25:30", laptop="home")
    await run_to(hass, freezer, "11:35")
    await at(hass, freezer, "11:40", presence="on")
    await run_to(hass, freezer, "11:45")

    assert gap_texts(phone)[-1] == (
        "09:00\N{EN DASH}11:40 nicht gezählt. War das Arbeit?"
    )
    await press(hass, "GAP_WORK")
    assert [span(s) for s in sessions(hass_storage)] == [
        (utc("08:31"), utc("09:00")),
        (utc("09:00"), None),
    ]


async def nothing_started(hass, hass_storage, freezer) -> None:
    await run_to(hass, freezer, "08:45")
    assert sessions(hass_storage) == []


async def test_a_laptop_in_use_before_leaving_starts_nothing(
    hass, hass_storage, freezer
):
    await laptop_desk(hass, freezer)
    await at(hass, freezer, f"{D} 08:35:30", laptop="home")
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await nothing_started(hass, hass_storage, freezer)


async def test_a_laptop_more_than_two_minutes_later_starts_nothing(
    hass, hass_storage, freezer
):
    await laptop_desk(hass, freezer)
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:38:10", laptop="home")
    await nothing_started(hass, hass_storage, freezer)


async def test_a_laptop_back_from_unknown_starts_nothing(hass, hass_storage, freezer):
    await laptop_desk(hass, freezer)
    await at(hass, freezer, "08:35", laptop="unavailable")
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await nothing_started(hass, hass_storage, freezer)


async def test_a_desk_back_from_unknown_starts_nothing(hass, hass_storage, freezer):
    await laptop_desk(hass, freezer)
    await at(hass, freezer, "08:35", presence="unavailable")
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await nothing_started(hass, hass_storage, freezer)


async def test_a_restart_between_leaving_and_the_laptop_starts_nothing(
    hass, hass_storage, freezer
):
    entry = await laptop_desk(hass, freezer)
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await restart(hass, entry, freezer, f"{D} 08:36:30", laptop="home")
    await nothing_started(hass, hass_storage, freezer)


async def test_an_active_pc_starts_nothing(hass, hass_storage, freezer):
    await laptop_desk(hass, freezer)
    put(hass, pc_online="on", monitors='{"kvm": "pc"}')
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await nothing_started(hass, hass_storage, freezer)


async def test_an_einsatz_starts_no_work(hass, hass_storage, freezer):
    await laptop_desk(hass, freezer)
    options = {**LIVE, "einsatz_alarm": "binary_sensor.test_einsatz_aktiv"}
    entry = hass.config_entries.async_entries("arbeitszeit")[0]
    hass.config_entries.async_update_entry(entry, options={**entry.options, **options})
    await hass.async_block_till_done()
    await at(hass, freezer, "08:35", einsatz_alarm="on")
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await run_to(hass, freezer, "08:45")

    assert [s["kind"] for s in sessions(hass_storage)] == ["einsatz"]


@pytest.mark.parametrize("off", [f"{D} 08:37:20", "08:45"])
async def test_a_pc_switched_off_later_does_not_back_date_a_start(
    hass, hass_storage, freezer, off
):
    await laptop_desk(hass, freezer)
    put(hass, pc_online="on", monitors='{"kvm": "pc"}')
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await at(hass, freezer, off, pc_online="off", monitors='{"kvm": "laptop"}')
    await run_to(hass, freezer, "08:50")

    assert sessions(hass_storage) == []


async def test_an_older_version_stored_mid_question_leads_to_the_gap_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seed(hass_storage, [dict(WORK)], dict(ASKING))
    await setup_detection(hass, freezer, now=f"{D} 09:30", options=LIVE)
    await run_to(hass, freezer, "10:10")
    await at(hass, freezer, "10:30", presence="on", power="160.0")
    await run_to(hass, freezer, "10:35")

    assert gap_texts(phone) == ["09:00\N{EN DASH}10:32 nicht gezählt. War das Arbeit?"]


async def test_restart_due_start(hass, hass_storage, freezer):
    phone = phone_of(hass)
    learned_file(hass_storage, *full_learner())
    entry = await setup_detection(
        hass, freezer, options=LIVE, pc_agent="on", monitors='{"SN-A":"0x11"}'
    )
    await at(hass, freezer, "08:00", presence="on", laptop="home")
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "10:10")
    await at(hass, freezer, "10:30", presence="on")
    await run_to(hass, freezer, "10:31")
    await restart(hass, entry, freezer, "10:34")
    assert gap_texts(phone) == ["09:00\N{EN DASH}10:30 nicht gezählt. War das Arbeit?"]
    await restart(hass, entry, freezer, "10:36")
    assert gap_texts(phone) == ["09:00\N{EN DASH}10:30 nicht gezählt. War das Arbeit?"]


async def test_restart_due_pc(hass, freezer):
    phone = phone_of(hass)
    entry = await asked(hass, freezer)
    await at(hass, freezer, "09:20", **PC_ON)
    await restart(hass, entry, freezer, "09:22")
    assert questions(phone) == ["Pause 09:00\N{EN DASH}09:20 (20 min) abziehen?"]
    assert v(of_tag(phone, QUESTION_TAG)[-1])["message"] == questions(phone)[0]


@pytest.mark.parametrize("kind", ["work", "einsatz"])
async def test_filling_the_whole_gap_ends_the_question(hass, freezer, kind):
    phone = phone_of(hass)
    await back(hass, freezer)
    await call(hass, "add_session", date=D, start="09:00", end="10:30", kind=kind)
    await hass.async_block_till_done()
    assert gap_cleared(phone) == 1


@pytest.mark.parametrize("undo", [True, False])
async def test_gap_discard(hass, hass_storage, freezer, undo):
    phone = phone_of(hass)
    await back(hass, freezer)
    await press(hass, "DISCARD")
    if undo:
        await press(hass, "UNDO")
        await press(hass, "GAP_WORK")
        assert sessions(hass_storage)[-1]["start"] == utc("09:00")
        assert gap_cleared(phone) == 2
    else:
        await at(hass, freezer, "10:40", presence="off")
        await at(hass, freezer, "11:00", presence="on")
        await run_to(hass, freezer, "11:05")
        assert (
            gap_texts(phone)[-1]
            == "09:00\N{EN DASH}11:00 nicht gezählt. War das Arbeit?"
        )


async def test_leaving_rearms_a_laptop_start_after_discard(hass, hass_storage, freezer):
    phone_of(hass)
    await laptop_desk(hass, freezer)
    await call(hass, "start")
    await hass.async_block_till_done()
    await press(hass, "DISCARD")
    await at(hass, freezer, f"{D} 08:36:00", presence="off")
    await at(hass, freezer, f"{D} 08:36:20", laptop="home")
    await run_to(hass, freezer, "08:42")
    assert [span(s) for s in sessions(hass_storage)] == [(utc(f"{D} 08:36:20"), None)]


async def test_a_pc_just_before_the_unanswered_end_still_decides(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, f"{D} 10:04:50", **PC_ON)
    await run_to(hass, freezer, "10:07")

    (work,) = sessions(hass_storage)
    assert span(work) == (utc("08:02"), utc(f"{D} 10:04:50"))
    assert len(questions(phone)) == 1


async def test_a_pc_gone_again_leaves_the_unanswered_end(hass, hass_storage, freezer):
    phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, f"{D} 10:04:50", **PC_ON)
    await at(hass, freezer, f"{D} 10:05:10", pc_agent="off", pc_online="off")
    await run_to(hass, freezer, "10:07")

    (work,) = sessions(hass_storage)
    assert span(work) == (utc("08:02"), utc("09:00"))


async def test_a_discarded_start_by_hand_hands_the_gap_on(hass, freezer):
    phone = phone_of(hass)
    await unanswered(hass, freezer)
    await run_to(hass, freezer, "10:20")
    await call(hass, "start")
    await hass.async_block_till_done()
    await call(hass, "discard_current")
    await at(hass, freezer, "11:00", presence="on")
    await run_to(hass, freezer, "11:05")

    assert gap_texts(phone)[-1] == (
        "09:00\N{EN DASH}11:00 nicht gezählt. War das Arbeit?"
    )


async def test_an_undo_after_a_new_start_keeps_asking_about_the_rest(hass, freezer):
    phone = phone_of(hass)
    entry = await back(hass, freezer)
    await press(hass, "DISCARD")
    await at(hass, freezer, "10:40", presence="off")
    await at(hass, freezer, "11:00", presence="on")
    await run_to(hass, freezer, "11:05")
    await press(hass, "UNDO")

    (gap,) = entry.runtime_data.gap_views()
    assert gap["times"].startswith("09:00\N{EN DASH}10:30, 10:")
    assert gap["times"].endswith("\N{EN DASH}11:00")
    assert gap_texts(phone)[-1].startswith(gap["times"])


async def test_undo_during_the_pc_delay_never_leaves_work_without_an_end(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await asked(hass, freezer)
    await at(hass, freezer, f"{D} 10:04:50", **PC_ON)
    await at(hass, freezer, f"{D} 10:05:05")
    await press(hass, "DISCARD")
    await at(hass, freezer, f"{D} 10:05:10", pc_agent="off", pc_online="off")
    await press(hass, "UNDO")
    await run_to(hass, freezer, "10:08")

    (work,) = sessions(hass_storage)
    assert span(work) == (utc("08:02"), utc("09:00"))
