import asyncio
from datetime import UTC, datetime

import pytest

from custom_components.arbeitszeit.core.model import (
    Break,
    BreakStatus,
    Session,
    SessionKind,
)

from ._detect import at, run_to, setup_detection
from ._helpers import call, local, setup
from ._store_data import stored
from .test_einsatz_runtime import calls_of, working
from .test_panel import NOW, non_admin_client, ok_week


async def summary(client) -> dict:
    await client.send_json_auto_id({"type": "arbeitszeit/summary"})
    return (await client.receive_json())["result"]


async def states(client) -> list[tuple]:
    both = (await summary(client), await ok_week(client, week_start="2026-11-30"))
    return [(r["status"], r["running"]) for r in both]


async def test_without_a_session_nothing_runs(hass, hass_ws_client, freezer):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    assert await states(client) == [("inaktiv", None)] * 2


@pytest.mark.parametrize(
    ("start", "today", "date", "clock", "worked"),
    [
        ("2026-12-11 14:30:00", True, "2026-12-11", "14:30", 1.5),
        ("2026-12-10 23:00:00", False, "2026-12-10", "23:00", 17.0),
    ],
)
async def test_the_running_session_is_reported_with_its_time(
    hass, hass_ws_client, hass_storage, freezer, start, today, date, clock, worked
):
    await setup(hass, freezer, NOW)
    await call(hass, "start", start_time=start)
    client = await non_admin_client(hass, hass_ws_client)

    (made,) = stored(hass_storage)
    running = {
        "id": made["id"],
        "date": date,
        "start_time": clock,
        "started_today": today,
        "worked_h": worked,
    }
    assert await states(client) == [("arbeitet", running)] * 2


@pytest.mark.parametrize(
    ("status", "worked"),
    [
        (BreakStatus.DEDUCTED, 1.5),
        (BreakStatus.KEPT, 2.0),
        (BreakStatus.PENDING, 2.0),
    ],
)
async def test_only_deducted_breaks_are_left_out(
    hass, hass_ws_client, freezer, status, worked
):
    entry = await setup(hass, freezer, NOW)
    brk = Break("b", local("2026-12-11 15:00"), local("2026-12-11 15:30"), status)
    entry.runtime_data.data.sessions = [
        Session("s", SessionKind.WORK, local("2026-12-11 14:00"), breaks=[brk])
    ]
    client = await non_admin_client(hass, hass_ws_client)

    assert (await summary(client))["running"]["worked_h"] == worked


async def test_a_running_call_is_reported(hass, hass_ws_client, freezer):
    entry = await setup(hass, freezer, NOW)
    entry.runtime_data.data.sessions = [
        Session("e", SessionKind.EINSATZ, local("2026-12-11 15:15"))
    ]
    entry.runtime_data.refresh()
    client = await non_admin_client(hass, hass_ws_client)

    result = await summary(client)

    assert result["status"] == "einsatz"
    assert (result["running"]["start_time"], result["running"]["worked_h"]) == (
        "15:15",
        0.75,
    )


@pytest.mark.parametrize(
    ("offset", "monday"), [(0, "2026-12-07"), (1, "2026-12-14"), (-2, "2026-11-23")]
)
async def test_a_week_can_be_asked_for_relative_to_today(
    hass, hass_ws_client, freezer, offset, monday
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    assert (await ok_week(client, week_offset=offset))["week_start"] == monday


async def token(client) -> str:
    both = (await summary(client), await ok_week(client))
    assert both[0]["token"] == both[1]["token"]
    return both[0]["token"]


async def press(client, action: str, shown: str) -> dict:
    await client.send_json_auto_id(
        {"type": "arbeitszeit/start_stop", "action": action, "shown": shown}
    )
    return await client.receive_json()


async def test_the_bar_starts_and_stops_what_it_shows(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    assert (await press(client, "start", await token(client)))["success"]
    freezer.move_to(local("2026-12-11 16:10"))
    assert (await press(client, "stop", await token(client)))["success"]

    (made,) = stored(hass_storage)
    assert made["start"] == "2026-12-11T15:00:00+00:00"
    assert made["end"] == "2026-12-11T15:10:00+00:00"


@pytest.mark.parametrize("detection", [False, True])
async def test_a_late_start_is_refused_after_a_session_elsewhere(
    hass, hass_ws_client, hass_storage, freezer, detection
):
    if detection:
        await setup_detection(hass, freezer)
    else:
        await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    shown = await token(client)
    await call(hass, "start")
    freezer.tick(60)
    await call(hass, "stop")
    before = [dict(s) for s in stored(hass_storage)]

    msg = await press(client, "start", shown)

    assert msg["error"]["translation_key"] == "state_changed"
    assert stored(hass_storage) == before


@pytest.mark.parametrize("detection", [False, True])
async def test_a_late_stop_leaves_a_newer_session_running(
    hass, hass_ws_client, hass_storage, freezer, detection
):
    if detection:
        await setup_detection(hass, freezer)
    else:
        await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    await call(hass, "start")
    shown = await token(client)
    freezer.tick(60)
    await call(hass, "stop")
    await call(hass, "start")
    before = [dict(s) for s in stored(hass_storage)]

    msg = await press(client, "stop", shown)

    assert msg["error"]["translation_key"] == "state_changed"
    assert stored(hass_storage) == before


async def test_the_token_changes_when_an_einsatz_starts_and_ends(
    hass, hass_ws_client, freezer
):
    await working(hass, freezer)

    async def fresh() -> str:
        return await token(await non_admin_client(hass, hass_ws_client))

    tokens = [await fresh()]
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    tokens.append(await fresh())
    await at(hass, freezer, "11:00", einsatz_alarm="off")
    await run_to(hass, freezer, "11:10")
    tokens.append(await fresh())

    assert len(set(tokens)) == 3


async def test_start_is_refused_once_an_einsatz_runs(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    entry.runtime_data.data.sessions = [
        Session("e", SessionKind.EINSATZ, local("2026-12-11 15:15"))
    ]
    await entry.runtime_data.store.async_save()
    client = await non_admin_client(hass, hass_ws_client)

    msg = await press(client, "start", await token(client))

    assert msg["error"]["translation_key"] == "state_changed"
    assert [s["id"] for s in stored(hass_storage)] == ["e"]


@pytest.mark.parametrize(
    "extra",
    [
        {"week_offset": True},
        {"week_offset": 1, "week_start": "2026-12-07"},
        {"week_start": "9999-12-31"},
        {"week_start": "0001-01-01"},
    ],
)
async def test_a_week_that_cannot_be_asked_for_is_refused(
    hass, hass_ws_client, freezer, extra
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": "arbeitszeit/week", **extra})

    msg = await client.receive_json()

    assert msg["success"] is False
    assert msg["error"]["code"] == "invalid_format"


async def test_a_session_stops_in_the_repeated_hour(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-10-25 01:00")
    entry.runtime_data.data.sessions = [
        Session("s", SessionKind.WORK, local("2026-10-25 02:30"))
    ]
    freezer.move_to(datetime(2026, 10, 25, 1, 15, tzinfo=UTC))

    await call(hass, "stop")

    (session,) = stored(hass_storage)
    assert session["end"] == "2026-10-25T01:15:00+00:00"


async def test_nothing_is_started_or_stopped_while_an_einsatz_runs(
    hass, hass_ws_client, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    entry.runtime_data.data.sessions = [
        Session("s", SessionKind.WORK, local("2026-12-11 14:00")),
        Session("e", SessionKind.EINSATZ, local("2026-12-11 15:15")),
    ]
    await entry.runtime_data.store.async_save()
    client = await non_admin_client(hass, hass_ws_client)
    before = [dict(s) for s in stored(hass_storage)]

    shown = await token(client)
    for action in ("start", "stop"):
        msg = await press(client, action, shown)
        assert msg["error"]["translation_key"] == "state_changed"
    assert stored(hass_storage) == before


async def test_a_bar_read_during_a_save_cannot_stop_the_work_behind_an_einsatz(
    hass, hass_ws_client, hass_storage, freezer, monkeypatch
):
    entry = await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:15")
    client = await non_admin_client(hass, hass_ws_client)
    store = entry.runtime_data.store
    save, entered, gate = store.async_save, asyncio.Event(), asyncio.Event()

    async def held():
        entered.set()
        await gate.wait()
        await save()

    monkeypatch.setattr(store, "async_save", held)
    confirming = asyncio.create_task(
        call(hass, "confirm_einsatz", alarm_time="2026-12-07 10:00:00")
    )
    await asyncio.wait_for(entered.wait(), 5)

    shown = await summary(client)
    msg = await asyncio.wait_for(press(client, "stop", shown["token"]), 5)
    gate.set()
    await confirming

    assert shown["status"] == "einsatz"
    assert msg["error"]["translation_key"] == "state_changed"
    assert [s["end"] for s in calls_of(stored(hass_storage), "work")] == [None]


@pytest.mark.parametrize(
    ("asked", "given"),
    [("2000-01-01", "1999-12-27"), ("1900-01-01", "1900-01-01")],
)
async def test_a_week_the_server_returned_can_be_asked_for_again(
    hass, hass_ws_client, freezer, asked, given
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    for day in (asked, given):
        await client.send_json_auto_id({"type": "arbeitszeit/week", "week_start": day})
        msg = await client.receive_json()

        assert msg["success"]
        assert msg["result"]["week_start"] == given
