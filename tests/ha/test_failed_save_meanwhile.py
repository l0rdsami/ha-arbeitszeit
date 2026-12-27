import asyncio
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.arbeitszeit.core.tracker import ActionKind

from ._detect import ENTITY, at, run_to, span, utc
from ._helpers import call, move_to, setup
from ._store_data import stored
from .test_einsatz_runtime import working
from .test_live_mode import break_asked, status

MON, TUE = "2026-12-07", "2026-12-08"
NOW = f"{TUE} 16:00"


@pytest.fixture
def fail_during(hass):
    async def run(failing, change):
        write, entered, gate = Store._async_write_data, asyncio.Event(), asyncio.Event()

        async def held(self, data):
            if entered.is_set():
                return await write(self, data)
            entered.set()
            await gate.wait()
            raise OSError("no folder")

        with patch.object(Store, "_async_write_data", held):
            first = asyncio.create_task(failing)
            await asyncio.wait_for(entered.wait(), 5)
            second = asyncio.create_task(change)
            for _ in range(20):
                await asyncio.sleep(0)
            gate.set()
            with pytest.raises(HomeAssistantError) as err:
                await first
            assert err.value.translation_key == "save_failed"
            await second
            await hass.async_block_till_done()

    return run


async def alarm(hass):
    hass.states.async_set(ENTITY["einsatz_alarm"], "on")


async def settle(hass, freezer, when):
    await move_to(hass, freezer, when)
    await hass.async_block_till_done()


def add(hass, day, start="08:00", end="12:00", **more):
    return call(hass, "add_session", date=day, start=start, end=end, **more)


async def test_an_entry_made_while_another_one_fails_stays(
    hass, hass_storage, freezer, fail_during
):
    entry = await setup(hass, freezer, NOW)

    await fail_during(add(hass, MON), add(hass, TUE, "09:00", "10:00"))

    kept = [(utc(f"{TUE} 09:00"), utc(f"{TUE} 10:00"))]
    data = entry.runtime_data.data
    assert [s.start.isoformat()[:10] for s in data.sessions] == [TUE]
    await settle(hass, freezer, f"{TUE} 16:01")
    assert [span(s) for s in stored(hass_storage)] == kept


async def test_a_deleted_entry_comes_back_beside_a_changed_note(
    hass, hass_storage, freezer, fail_during
):
    await setup(hass, freezer, NOW)
    gone = (await add(hass, MON))["session_id"]
    noted = (await add(hass, TUE))["session_id"]

    await fail_during(
        call(hass, "delete_session", session_id=gone),
        call(hass, "edit_session", session_id=noted, note="Projekt"),
    )

    await settle(hass, freezer, f"{TUE} 16:01")
    assert {s["id"]: s["note"] for s in stored(hass_storage)} == {
        gone: "",
        noted: "Projekt",
    }


@pytest.mark.parametrize(
    ("second", "kept"),
    [
        (("2026-11-30", "5:00"), {"2026-11-30": 300, MON: 60}),
        ((MON, "2:00"), {MON: 120}),
        ((MON, "3:00"), {MON: 180}),
    ],
)
async def test_a_week_booked_while_another_booking_fails_stays(
    hass, hass_storage, freezer, fail_during, second, kept
):
    await setup(hass, freezer, NOW)
    await call(hass, "book_week", date=MON, hours="1:00")

    await fail_during(
        call(hass, "book_week", date=MON, hours="2:00"),
        call(hass, "book_week", date=second[0], hours=second[1]),
    )

    await settle(hass, freezer, f"{TUE} 16:01")
    assert {b["date"]: b["minutes"] for b in stored(hass_storage, "bookings")} == kept


async def test_an_alarm_during_a_failed_stop_is_kept_and_the_work_runs_on(
    hass, hass_storage, freezer, fail_during
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await fail_during(call(hass, "stop"), alarm(hass))

    assert status(hass, entry) == "arbeitet"
    await run_to(hass, freezer, "08:31")
    assert [(s["kind"], *span(s)) for s in stored(hass_storage)] == [
        ("work", utc("08:02"), None),
        ("einsatz", utc("08:30"), None),
    ]
    await call(hass, "stop")
    assert span(stored(hass_storage)[0]) == (utc("08:02"), utc("08:31"))


async def test_a_note_typed_during_a_failed_stop_is_kept_and_the_work_runs_on(
    hass, hass_storage, freezer, fail_during
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    (work,) = entry.runtime_data.data.sessions

    await fail_during(
        call(hass, "stop"),
        call(hass, "edit_session", session_id=work.id, note="Projekt"),
    )

    assert status(hass, entry) == "arbeitet"
    await run_to(hass, freezer, "08:31")
    (kept,) = stored(hass_storage)
    assert (kept["note"], kept["end"]) == ("Projekt", None)


async def test_work_started_during_a_failed_stop_keeps_the_stop(
    hass, hass_storage, freezer, fail_during
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")

    await fail_during(call(hass, "stop"), call(hass, "start"))

    assert status(hass, entry) == "arbeitet"
    await run_to(hass, freezer, "08:31")
    assert [span(s) for s in stored(hass_storage)] == [
        (utc("08:02"), utc("08:30")),
        (utc("08:30"), None),
    ]


async def test_a_stop_during_a_failed_break_answer_is_kept_and_reported(
    hass, hass_storage, freezer, fail_during
):
    entry = await break_asked(hass, freezer)
    await hass.async_block_till_done()
    (work,) = entry.runtime_data.data.sessions
    (brk,) = work.breaks
    stops = async_capture_events(hass, "arbeitszeit_stopped")
    runtime = entry.runtime_data

    await fail_during(
        runtime.run_action(lambda e: e.answer_break(brk.id, True)), call(hass, "stop")
    )

    assert status(hass, entry) == "inaktiv"
    assert len(stops) == 1
    assert [b["id"] for b in runtime.pending_breaks()] == [brk.id]
    await run_to(hass, freezer, "09:40")
    (kept,) = stored(hass_storage)
    assert kept["end"] is not None
    assert [b["status"] for b in kept["breaks"]] == ["pending"]


async def test_leaving_during_a_failed_edit_is_noticed(
    hass, hass_storage, freezer, fail_during
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    (work,) = entry.runtime_data.data.sessions

    async def leave():
        hass.states.async_set(ENTITY["presence"], "off")

    await fail_during(
        call(hass, "edit_session", session_id=work.id, start=f"{MON} 07:00:00"),
        leave(),
    )
    await at(hass, freezer, "08:31", presence="off")
    await run_to(hass, freezer, "10:30")

    assert status(hass, entry) == "inaktiv"
    (kept,) = stored(hass_storage)
    assert span(kept) == (utc("08:02"), utc("08:30"))


async def test_a_late_tap_during_a_failed_discard_leaves_the_work_running(
    hass, hass_storage, freezer, fail_during
):
    entry = await working(hass, freezer)
    runtime = entry.runtime_data
    await run_to(hass, freezer, "08:30")

    await fail_during(
        call(hass, "discard_current"),
        runtime.run_action(lambda e: e.user_action(ActionKind.CONTINUE)),
    )

    assert status(hass, entry) == "arbeitet"
    await run_to(hass, freezer, "08:31")
    assert [span(s) for s in stored(hass_storage)] == [(utc("08:02"), None)]


@pytest.mark.parametrize(
    ("failing", "change", "kept"),
    [
        (("delete_session", {}), ("08:00", "12:30"), [("08:00", "12:30")]),
        (
            ("edit_session", {"end": f"{MON} 10:00"}),
            ("11:00", "12:00"),
            [("08:00", "10:00"), ("11:00", "12:00")],
        ),
    ],
)
async def test_taking_back_a_failed_change_never_counts_time_twice(
    hass, hass_storage, freezer, fail_during, failing, change, kept
):
    entry = await setup(hass, freezer, NOW)
    await add(hass, MON)
    (old,) = entry.runtime_data.data.sessions
    service, fields = failing

    await fail_during(
        call(hass, service, session_id=old.id, **fields), add(hass, MON, *change)
    )

    await settle(hass, freezer, f"{TUE} 16:01")
    assert sorted(span(s) for s in stored(hass_storage)) == [
        (utc(f"{MON} {a}"), utc(f"{MON} {b}")) for a, b in kept
    ]


async def test_a_failed_move_never_leaves_an_end_before_the_start(
    hass, hass_storage, freezer, fail_during
):
    entry = await setup(hass, freezer, NOW)
    await add(hass, MON, "13:00", "15:00")
    (old,) = entry.runtime_data.data.sessions

    def edit(**fields):
        times = {k: f"{MON} {v}" for k, v in fields.items()}
        return call(hass, "edit_session", session_id=old.id, **times)

    await fail_during(edit(start="08:00", end="12:00"), edit(end="11:00"))

    await settle(hass, freezer, f"{TUE} 16:01")
    assert [span(s) for s in stored(hass_storage)] == [
        (utc(f"{MON} 08:00"), utc(f"{MON} 11:00"))
    ]


async def test_a_failed_removal_never_leaves_two_absences_on_one_day(
    hass, freezer, fail_during
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "add_absence", start_date=MON, end_date=MON, kind="urlaub")

    await fail_during(
        call(hass, "delete_absence", date=MON),
        call(hass, "add_absence", start_date=MON, end_date=MON, kind="gleittag"),
    )

    assert [a.kind.value for a in entry.runtime_data.data.absences] == ["gleittag"]
