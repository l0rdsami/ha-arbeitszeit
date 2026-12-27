import asyncio
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import async_capture_events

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
            await first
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


async def test_both_entries_stay_when_only_the_first_save_fails(
    hass, hass_storage, freezer, fail_during
):
    await setup(hass, freezer, NOW)

    await fail_during(add(hass, MON), add(hass, TUE, "09:00", "10:00"))

    await settle(hass, freezer, f"{TUE} 16:01")
    assert [span(s) for s in stored(hass_storage)] == [
        (utc(f"{MON} 08:00"), utc(f"{MON} 12:00")),
        (utc(f"{TUE} 09:00"), utc(f"{TUE} 10:00")),
    ]


@pytest.mark.parametrize("kind", ["work", "einsatz"])
async def test_an_entry_replacing_a_deleted_one_never_counts_time_twice(
    hass, hass_storage, freezer, fail_during, kind
):
    await setup(hass, freezer, NOW)
    old = (await add(hass, MON, kind=kind))["session_id"]

    await fail_during(
        call(hass, "delete_session", session_id=old),
        add(hass, MON, "09:00", "11:00", kind=kind),
    )

    await settle(hass, freezer, f"{TUE} 16:01")
    assert [span(s) for s in stored(hass_storage)] == [
        (utc(f"{MON} 09:00"), utc(f"{MON} 11:00"))
    ]


async def test_two_edits_of_one_entry_leave_a_valid_time(
    hass, hass_storage, freezer, fail_during
):
    await setup(hass, freezer, NOW)
    old = (await add(hass, MON, "08:00", "10:00"))["session_id"]

    def edit(**times):
        return call(hass, "edit_session", session_id=old, **times)

    await fail_during(edit(end=f"{MON} 12:00"), edit(start=f"{MON} 10:00"))

    await settle(hass, freezer, f"{TUE} 16:01")
    assert [span(s) for s in stored(hass_storage)] == [
        (utc(f"{MON} 10:00"), utc(f"{MON} 12:00"))
    ]


async def test_the_last_total_booked_for_a_week_counts(
    hass, hass_storage, freezer, fail_during
):
    await setup(hass, freezer, NOW)

    await fail_during(
        call(hass, "book_week", date=MON, hours="2:00"),
        call(hass, "book_week", date=MON, hours="3:00"),
    )

    await settle(hass, freezer, f"{TUE} 16:01")
    assert [b["minutes"] for b in stored(hass_storage, "bookings")] == [180]


async def test_an_alarm_during_a_failed_stop_keeps_both(
    hass, hass_storage, freezer, fail_during
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "08:30")
    stops = async_capture_events(hass, "arbeitszeit_stopped")

    await fail_during(call(hass, "stop"), alarm(hass))

    assert status(hass, entry) != "arbeitet"
    assert len(stops) == 1
    await run_to(hass, freezer, "08:31")
    assert [(s["kind"], *span(s)) for s in stored(hass_storage)] == [
        ("work", utc("08:02"), utc("08:30")),
        ("einsatz", utc("08:30"), None),
    ]


async def test_work_started_during_a_failed_stop_is_a_second_session(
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


async def test_deleting_the_session_during_a_failed_break_answer_ends_its_question(
    hass, hass_storage, freezer, fail_during
):
    entry = await break_asked(hass, freezer)
    await call(hass, "stop")
    await hass.async_block_till_done()
    runtime = entry.runtime_data
    (work,) = runtime.data.sessions

    await fail_during(
        runtime.run_action(lambda e: e.answer_break(work.breaks[0].id, True)),
        call(hass, "delete_session", session_id=work.id),
    )

    assert runtime.pending_breaks() == []
    await run_to(hass, freezer, "09:40")
    assert stored(hass_storage) == []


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
    assert span(kept) == (utc("07:00"), utc("08:30"))


async def test_a_kept_entry_is_stored_although_the_next_save_fails_too(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    write, gates = Store._async_write_data, [asyncio.Event(), asyncio.Event()]
    waiting = list(gates)

    async def held(self, data):
        if not waiting:
            return await write(self, data)
        await waiting.pop(0).wait()
        raise OSError("no folder")

    with patch.object(Store, "_async_write_data", held):
        first = asyncio.create_task(add(hass, MON))
        for _ in range(20):
            await asyncio.sleep(0)
        second = asyncio.create_task(add(hass, TUE, "09:00", "10:00"))
        for _ in range(20):
            await asyncio.sleep(0)
        for gate in gates:
            gate.set()
        await first
        with pytest.raises(HomeAssistantError):
            await second

    await settle(hass, freezer, f"{TUE} 16:01")
    assert [span(s) for s in stored(hass_storage)] == [
        (utc(f"{MON} 08:00"), utc(f"{MON} 12:00"))
    ]
