import pytest

from custom_components.arbeitszeit.core.model import (
    Break,
    BreakStatus,
    Session,
    SessionKind,
)

from ._helpers import call, local, setup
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
    hass, hass_ws_client, freezer, start, today, date, clock, worked
):
    await setup(hass, freezer, NOW)
    await call(hass, "start", start_time=start)
    client = await non_admin_client(hass, hass_ws_client)

    running = {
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
