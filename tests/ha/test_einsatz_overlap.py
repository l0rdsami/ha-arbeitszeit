import pytest

from ._detect import at, exactly, run_to, setup_detection, span, utc
from ._helpers import call, hours
from ._store_data import stored
from .test_detection_restart import restart
from .test_einsatz_runtime import LIVE, calls_of, working
from .test_live_mode import QUESTION_TAG, cleared_tags, of_tag, press, tap
from .test_notifications import phone_of

D = "2026-12-07"


def works(hass_storage) -> list[tuple[str, str | None]]:
    return [span(s) for s in calls_of(stored(hass_storage), "work")]


async def leave(hass, freezer, when: str = "10:04") -> None:
    await at(hass, freezer, when, person="not_home", presence="off")
    await run_to(hass, freezer, f"{when[:3]}{int(when[3:]) + 10:02d}")


async def alarmed_and_stopped(hass, freezer, alarm="10:00", stop="10:03"):
    entry = await working(hass, freezer)
    await at(hass, freezer, alarm, einsatz_alarm="on")
    await at(hass, freezer, stop, einsatz_alarm="on")
    await call(hass, "stop")
    return entry


@pytest.mark.parametrize(
    ("stop", "after"),
    [("10:03", ("08:02", "10:00")), ("09:59", ("08:02", "09:59"))],
)
async def test_work_stopped_after_the_alarm_ends_at_the_alarm_once_leaving_confirms(
    hass, hass_storage, freezer, stop, after
):
    await working(hass, freezer)
    await at(hass, freezer, "09:59" if stop == "09:59" else "10:00", einsatz_alarm="on")
    if stop == "09:59":
        await call(hass, "stop")
        await at(hass, freezer, "10:00", einsatz_alarm="on")
    else:
        await at(hass, freezer, stop, einsatz_alarm="on")
        await call(hass, "stop")
    await leave(hass, freezer)

    assert works(hass_storage) == [(utc(after[0]), utc(after[1]))]
    assert exactly(calls_of(stored(hass_storage), "einsatz"), 1)[0]["confirmed"]


async def test_the_day_counts_the_minutes_after_the_alarm_only_once(
    hass, hass_storage, freezer
):
    entry = await alarmed_and_stopped(hass, freezer)
    await leave(hass, freezer)
    await at(hass, freezer, "10:30", einsatz_alarm="off")
    await run_to(hass, freezer, "10:40")

    assert works(hass_storage) == [(utc("08:02"), utc("10:00"))]
    assert hours(hass, entry, "einsatz_today") == pytest.approx(0.5)
    assert hours(hass, entry, "today") == pytest.approx(
        118 / 60 + hours(hass, entry, "einsatz_credited_today"), abs=1e-3
    )


async def test_work_begun_after_the_alarm_is_removed(hass, hass_storage, freezer):
    await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:01", einsatz_alarm="on")
    await call(hass, "start", start_time=f"{D}T10:01:00")
    await at(hass, freezer, "10:03", einsatz_alarm="on")
    await call(hass, "stop")
    assert works(hass_storage) == [(utc("10:01"), utc("10:03"))]

    await leave(hass, freezer)

    assert works(hass_storage) == []


async def test_work_started_again_and_still_open_leaves_only_the_clipped_one(
    hass, hass_storage, freezer
):
    await alarmed_and_stopped(hass, freezer)
    freezer.tick(30)
    await call(hass, "start")
    await leave(hass, freezer)

    assert works(hass_storage) == [(utc("08:02"), utc("10:00"))]


async def test_confirming_later_by_service_changes_no_work(hass, hass_storage, freezer):
    await alarmed_and_stopped(hass, freezer)
    await run_to(hass, freezer, "10:15")
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")

    await call(hass, "confirm_einsatz", alarm_time=f"{D} 10:00:00")

    assert works(hass_storage) == [(utc("08:02"), utc("10:03"))]


async def test_a_restart_between_stop_and_leaving_changes_nothing_about_the_result(
    hass, hass_storage, freezer
):
    entry = await alarmed_and_stopped(hass, freezer)
    await restart(hass, entry, freezer, f"{D} 10:03:30", einsatz_alarm="on")
    await leave(hass, freezer)

    assert works(hass_storage) == [(utc("08:02"), utc("10:00"))]


async def test_an_edited_session_keeps_its_source_and_note_when_clipped(
    hass, hass_storage, freezer
):
    await alarmed_and_stopped(hass, freezer)
    (work,) = calls_of(stored(hass_storage), "work")
    await call(hass, "edit_session", session_id=work["id"], note="Projekt")
    await leave(hass, freezer)

    (clipped,) = calls_of(stored(hass_storage), "work")
    assert (clipped["id"], clipped["source"], clipped["note"]) == (
        work["id"],
        "edited",
        "Projekt",
    )
    assert span(clipped) == (utc("08:02"), utc("10:00"))


async def test_a_stop_with_an_explicit_end_after_the_alarm_is_clipped_too(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:03", einsatz_alarm="on")
    await call(hass, "stop", end_time=f"{D}T10:02:00")
    assert works(hass_storage) == [(utc("08:02"), utc("10:02"))]
    await leave(hass, freezer)

    assert works(hass_storage) == [(utc("08:02"), utc("10:00"))]


async def test_an_alarm_before_midnight_clips_a_stop_after_midnight(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "23:58", einsatz_alarm="on")
    await at(hass, freezer, "2026-12-08 00:02", einsatz_alarm="on")
    await call(hass, "stop")
    await at(hass, freezer, "2026-12-08 00:03", person="not_home", presence="off")
    await run_to(hass, freezer, "2026-12-08 00:15")

    assert works(hass_storage) == [(utc("08:02"), utc("23:58"))]


async def break_then_alarm(hass, freezer, alarm: str):
    entry = await setup_detection(hass, freezer, options=LIVE)
    steps = {
        "08:00:00": {"presence": "on", "power": "160.0"},
        "08:21:00": {"presence": "off"},
        "08:26:30": {"presence": "on"},
        "08:29:00": {},
    }
    steps[alarm] = {**steps.get(alarm, {}), "einsatz_alarm": "on"}
    for when, states in sorted(steps.items()):
        await at(hass, freezer, f"{D} {when}", **states)
    await run_to(hass, freezer, f"{D} 08:29:10")
    await call(hass, "stop")
    return entry


async def test_a_break_after_the_alarm_is_dropped_with_its_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await break_then_alarm(hass, freezer, "08:20:30")
    (before,) = calls_of(stored(hass_storage), "work")
    (brk,) = before["breaks"]
    assert (brk["start"], brk["status"]) == (utc("08:21"), "pending")
    assert of_tag(phone, QUESTION_TAG)
    cleared = cleared_tags(phone).count(QUESTION_TAG)

    await at(hass, freezer, f"{D} 08:29:30", person="not_home", presence="off")
    await run_to(hass, freezer, "08:45")

    (work,) = calls_of(stored(hass_storage), "work")
    assert (work["end"], work["breaks"]) == (utc(f"{D} 08:20:30"), [])
    assert entry.runtime_data.engine.snapshot.pending_breaks == ()
    assert entry.runtime_data.engine.snapshot.break_sessions == {}
    assert cleared_tags(phone).count(QUESTION_TAG) == cleared + 1


@pytest.mark.parametrize("status", ["pending", "kept"])
async def test_a_break_reaching_past_the_alarm_is_clipped(
    hass, hass_storage, freezer, status
):
    entry = await break_then_alarm(hass, freezer, "08:23:00")
    if status == "kept":
        (brk,) = calls_of(stored(hass_storage), "work")[0]["breaks"]
        await tap(hass, f"ARBEITSZEIT_BREAK_KEEP_{brk['id']}")
    await at(hass, freezer, f"{D} 08:29:30", person="not_home", presence="off")
    await run_to(hass, freezer, "08:45")

    (work,) = calls_of(stored(hass_storage), "work")
    (brk,) = work["breaks"]
    assert work["end"] == utc("08:23")
    assert (brk["start"], brk["end"], brk["status"]) == (
        utc("08:21"),
        utc("08:23"),
        status,
    )
    assert bool(entry.runtime_data.engine.snapshot.pending_breaks) == (
        status == "pending"
    )


async def test_the_kept_minute_of_a_short_manual_session_ends_at_the_alarm(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "09:00", presence="off")
    await call(hass, "start", start_time=f"{D}T09:00:00")
    await at(hass, freezer, f"{D} 09:00:20", einsatz_alarm="on")
    await run_to(hass, freezer, f"{D} 09:05:05")
    await press(hass, "STOP_LEFT")
    assert works(hass_storage) == [(utc("09:00"), utc("09:01"))]
    await at(hass, freezer, f"{D} 09:05:15", person="not_home")
    await run_to(hass, freezer, "09:20")

    assert works(hass_storage) == [(utc("09:00"), utc(f"{D} 09:00:20"))]
