import pytest

from ._detect import at, put, run_to, setup_detection, span, utc
from ._helpers import call
from ._store_data import KEY, file_of, stored
from .test_einsatz_runtime import LIVE, calls_of, pushes
from .test_live_mode import (
    SESSION_TAG,
    button,
    of_tag,
    press,
    refusals,
    tap,
)
from .test_notifications import phone_of

D = "2026-12-07"


def iso(clock: str) -> str:
    return utc(f"{D} {clock}")


WORK = {
    "id": "w1",
    "kind": "work",
    "start": iso("08:02"),
    "end": None,
    "source": "detected",
    "note": "",
    "breaks": [],
    "confirmed": True,
}
EINSATZ = {
    "id": "e1",
    "kind": "einsatz",
    "start": iso("10:00"),
    "end": None,
    "source": "detected",
    "note": "",
    "breaks": [],
    "confirmed": True,
}


def seed(hass_storage, sessions, snapshot) -> None:
    hass_storage[KEY] = file_of({"sessions": sessions, "snapshot": snapshot})


WORKING = {"state": "working", "open_session_id": "w1"}
ASKING = {
    "state": "asking",
    "open_session_id": "w1",
    "away_since": iso("09:00"),
    "away_cause": "desk",
    "asked_at": iso("09:05"),
    "timers": {"auto_stop": iso("10:05")},
}
CALL = {
    "einsatz": {
        "alarm_at": iso("10:00"),
        "phase": "active",
        "was_home": True,
        "check_pending": False,
        "deleted": False,
    },
    "calls": [
        {
            "session_id": "e1",
            "alarm_at": iso("10:00"),
            "confirmed": True,
            "ended_at": None,
        }
    ],
}


async def test_a_session_stored_by_an_older_version_runs_on_with_new_buttons(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seed(hass_storage, [WORK], WORKING)
    await setup_detection(
        hass, freezer, f"{D} 09:00", options=LIVE, presence="on", power="160.0"
    )
    await run_to(hass, freezer, f"{D} 09:10")

    assert of_tag(phone, SESSION_TAG)
    assert button(phone, "STOP") == "ARBEITSZEIT_STOP:w1"
    await press(hass, "STOP")
    assert [span(s) for s in stored(hass_storage)] == [(iso("08:02"), iso("09:10"))]
    assert refusals(phone) == []


async def test_an_old_unbound_button_of_that_session_is_refused(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seed(hass_storage, [WORK], WORKING)
    await setup_detection(
        hass, freezer, f"{D} 09:00", options=LIVE, presence="on", power="160.0"
    )
    await tap(hass, "ARBEITSZEIT_DISCARD")

    assert [s["id"] for s in stored(hass_storage)] == ["w1"]
    assert len(refusals(phone)) == 1


@pytest.mark.parametrize("name", ["STOP_LEFT", "STOP_NOW", "CONTINUE"])
async def test_a_question_open_in_an_older_snapshot_refuses_the_old_buttons(
    hass, hass_storage, freezer, name
):
    phone = phone_of(hass)
    seed(hass_storage, [WORK], ASKING)
    entry = await setup_detection(
        hass, freezer, f"{D} 09:20", options=LIVE, presence="off"
    )
    await run_to(hass, freezer, f"{D} 09:25")
    assert entry.runtime_data.engine.snapshot.state.value == "asking"

    await tap(hass, f"ARBEITSZEIT_{name}")

    assert len(refusals(phone)) == 1
    assert entry.runtime_data.engine.snapshot.state.value == "asking"
    await call(hass, "stop")
    assert [span(s) for s in stored(hass_storage)] == [(iso("08:02"), iso("09:25"))]


async def test_a_call_stored_by_an_older_version_survives_a_blind_start(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seed(hass_storage, [WORK | {"end": iso("10:00")}, EINSATZ], CALL)
    await setup_detection(
        hass, freezer, f"{D} 10:30", options=LIVE, without=("einsatz_alarm",)
    )
    freezer.tick(1)
    put(hass, einsatz_alarm="on")
    await run_to(hass, freezer, f"{D} 11:00")

    assert [c["id"] for c in calls_of(stored(hass_storage), "einsatz")] == ["e1"]
    assert pushes(phone) == []
    await at(hass, freezer, f"{D} 11:30", einsatz_alarm="off")
    await run_to(hass, freezer, f"{D} 11:40")
    (done,) = calls_of(stored(hass_storage), "einsatz")
    assert span(done) == (iso("10:00"), iso("11:30"))


async def test_a_call_stored_with_an_open_question_keeps_it_and_a_new_alarm_is_new(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    snapshot = CALL | {"einsatz": CALL["einsatz"] | {"check_pending": True}}
    seed(hass_storage, [WORK | {"end": iso("10:00")}, EINSATZ], snapshot)
    await setup_detection(hass, freezer, f"{D} 10:30", options=LIVE)
    await run_to(hass, freezer, f"{D} 10:40")
    assert pushes(phone) == []

    await at(hass, freezer, f"{D} 11:00", einsatz_alarm="on")
    await run_to(hass, freezer, f"{D} 11:10")

    first, second = calls_of(stored(hass_storage), "einsatz")
    assert (first["id"], first["end"]) == ("e1", iso("11:00"))
    assert second["start"] == iso("11:00")
