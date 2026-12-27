import pytest

from ._detect import at, run_to, setup_detection, span, utc
from ._helpers import call
from ._store_data import stored
from .test_einsatz_runtime import LIVE, calls_of, working

D, FRI = "2026-12-07", "2026-12-04"


def works(hass_storage) -> list[dict]:
    return sorted(calls_of(stored(hass_storage), "work"), key=lambda s: s["start"])


async def added(hass, day: str, start: str, end: str) -> None:
    await call(hass, "add_session", date=day, start=start, end=end)


async def call_moved_to(hass, hass_storage, freezer, start: str) -> None:
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:02")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=einsatz["id"], start=start)
    await at(hass, freezer, "10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "10:30")


async def test_a_start_moved_to_an_earlier_day_keeps_the_finished_work(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await added(hass, FRI, "08:00", "15:00")
    await added(hass, D, "06:00", "07:30")

    await call_moved_to(hass, hass_storage, freezer, f"{FRI} 10:00:00")

    assert [span(s) for s in works(hass_storage)] == [
        (utc(f"{FRI} 08:00"), utc(f"{FRI} 15:00")),
        (utc("06:00"), utc("07:30")),
        (utc("08:02"), utc("10:00")),
    ]


async def test_work_stopped_after_the_alarm_is_cut_at_the_alarm_not_dropped(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:01")
    await call(hass, "stop")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=einsatz["id"], start=f"{FRI} 10:00:00")
    await at(hass, freezer, "10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "10:30")

    (work,) = works(hass_storage)
    assert span(work) == (utc("08:02"), utc("10:00"))


async def test_a_start_before_the_running_session_cuts_it_at_the_alarm(
    hass, hass_storage, freezer
):
    await working(hass, freezer)

    await call_moved_to(hass, hass_storage, freezer, f"{D} 07:00:00")

    (work,) = works(hass_storage)
    assert span(work) == (utc("08:02"), utc("10:00"))


@pytest.mark.parametrize(
    ("entered", "starts"),
    [(("07:00", "08:03"), "08:03"), (("08:02:30", "08:03"), "08:03")],
)
async def test_the_detected_start_moves_behind_work_entered_by_hand(
    hass, hass_storage, freezer, entered, starts
):
    entry = await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:03")
    await added(hass, D, *entered)

    await run_to(hass, freezer, "08:10")

    manual, detected = works(hass_storage)
    assert manual["end"] == utc("08:03")
    assert detected["start"] == utc(starts)
    snapshot = entry.runtime_data.engine.snapshot
    assert snapshot.open_session_start.isoformat() == utc(starts)


async def test_work_entered_that_ended_before_the_start_leaves_it_alone(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:03")
    await added(hass, D, "07:00", "07:45")

    await run_to(hass, freezer, "08:10")

    assert works(hass_storage)[1]["start"] == utc("08:02")


async def moved_after_stop(hass, hass_storage, freezer, start: str) -> None:
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await call(hass, "stop")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    await call(hass, "edit_session", session_id=einsatz["id"], start=start)
    await at(hass, freezer, "10:04", person="not_home", presence="off")
    await run_to(hass, freezer, "10:30")


async def test_work_stopped_right_at_the_alarm_is_not_cut(hass, hass_storage, freezer):
    await working(hass, freezer)

    await moved_after_stop(hass, hass_storage, freezer, f"{D} 09:00:00")

    (work,) = works(hass_storage)
    assert span(work) == (utc("08:02"), utc("10:00"))


async def test_a_start_equal_to_the_running_session_keeps_it(
    hass, hass_storage, freezer
):
    await working(hass, freezer)

    await call_moved_to(hass, hass_storage, freezer, f"{D} 08:02:00")

    (work,) = works(hass_storage)
    assert span(work) == (utc("08:02"), utc("10:00"))
