from datetime import datetime
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from ._detect import at, run_to, span, utc
from ._helpers import call, setup
from ._store_data import stored
from .test_einsatz_runtime import calls_of, working
from .test_panel import non_admin_client

NOW = "2026-12-07 18:00"
D = "2026-12-07"


def works(hass_storage) -> list[tuple[str, str | None]]:
    return [
        span(s)
        for s in sorted(
            calls_of(stored(hass_storage), "work"), key=lambda s: s["start"]
        )
    ]


async def added(hass, kind: str, start: str, end: str, **more) -> str:
    result = await call(
        hass, "add_session", date=D, start=start, end=end, kind=kind, **more
    )
    return result["session_id"]


def pair(start: str, end: str) -> tuple[str, str]:
    return utc(start), utc(end)


async def test_an_einsatz_over_work_cuts_it_out_and_splits(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "07:45", "11:50")

    await added(hass, "einsatz", "10:00", "11:30", cut_work=True)

    assert works(hass_storage) == [pair("07:45", "10:00"), pair("11:30", "11:50")]


async def test_without_the_option_both_are_kept(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "07:45", "11:50")

    await added(hass, "einsatz", "10:00", "11:30")

    assert works(hass_storage) == [pair("07:45", "11:50")]


async def test_work_covered_by_the_einsatz_goes(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "08:00", "09:00")
    await added(hass, "work", "10:30", "11:00")
    await added(hass, "work", "12:00", "13:00")

    await added(hass, "einsatz", "08:30", "12:30", cut_work=True)

    assert works(hass_storage) == [pair("08:00", "08:30"), pair("12:30", "13:00")]


async def test_work_entered_over_an_einsatz_is_cut_around_it(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await added(hass, "einsatz", "10:00", "11:30")

    await added(hass, "work", "07:45", "11:50", cut_work=True)

    assert works(hass_storage) == [pair("07:45", "10:00"), pair("11:30", "11:50")]


async def test_work_that_lies_inside_an_einsatz_is_refused_when_cutting(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await added(hass, "einsatz", "10:00", "11:30")

    with pytest.raises(ServiceValidationError) as err:
        await added(hass, "work", "10:15", "11:00", cut_work=True)

    assert err.value.translation_key == "einsatz_covers_work"
    assert works(hass_storage) == []


async def test_a_changed_einsatz_cuts_the_work(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "08:00", "12:00")
    einsatz = await added(hass, "einsatz", "13:00", "14:00")

    await call(
        hass,
        "edit_session",
        session_id=einsatz,
        start=f"{D} 11:00:00",
        cut_work=True,
    )

    assert works(hass_storage) == [pair("08:00", "11:00")]


async def test_a_failed_save_leaves_neither_the_einsatz_nor_the_cut(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "07:45", "11:50")

    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError),
    ):
        await added(hass, "einsatz", "10:00", "11:30", cut_work=True)

    assert works(hass_storage) == [pair("07:45", "11:50")]
    assert calls_of(stored(hass_storage), "einsatz") == []


async def test_the_running_session_goes_on_after_the_einsatz(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "10:00")

    await added(hass, "einsatz", "09:00", "09:30", cut_work=True)

    assert works(hass_storage) == [pair("08:02", "09:00"), (utc("09:30"), None)]
    snapshot = entry.runtime_data.engine.snapshot
    assert snapshot.open_session_start == datetime.fromisoformat(utc("09:30"))
    await call(hass, "stop")
    assert works(hass_storage) == [pair("08:02", "09:00"), pair("09:30", "10:00")]


async def test_nothing_is_left_of_a_running_session_before_the_einsatz(
    hass, hass_storage, freezer
):
    entry = await working(hass, freezer)
    await run_to(hass, freezer, "10:00")

    await added(hass, "einsatz", "08:00", "09:30", cut_work=True)

    assert works(hass_storage) == [(utc("09:30"), None)]
    snapshot = entry.runtime_data.engine.snapshot
    assert snapshot.open_session_start == datetime.fromisoformat(utc("09:30"))


async def test_breaks_are_cut_with_the_work(hass, hass_storage, freezer):
    entry = await working(hass, freezer)
    await at(hass, freezer, "08:21", presence="off")
    await at(hass, freezer, "08:41", presence="on")
    await run_to(hass, freezer, "09:00")
    await call(hass, "stop")

    await added(hass, "einsatz", "08:30", "08:35", cut_work=True)

    first, second = sorted(
        calls_of(stored(hass_storage), "work"), key=lambda s: s["start"]
    )
    (early,), (late,) = first["breaks"], second["breaks"]
    assert span(early) == pair("08:21", "08:30")
    assert span(late) == pair("08:35", "08:41")
    assert early["id"] != late["id"]
    snapshot = entry.runtime_data.engine.snapshot
    assert set(snapshot.pending_breaks) <= {early["id"], late["id"]}


async def overlaps(hass, hass_ws_client, **query) -> list[tuple]:
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": "arbeitszeit/overlaps", **query})
    result = (await client.receive_json())["result"]["sessions"]
    return [(s["kind"], s["start_time"], s["end_time"]) for s in result]


async def test_the_sessions_concerned_are_named(
    hass, hass_storage, freezer, hass_ws_client
):
    await setup(hass, freezer, NOW)
    work = await added(hass, "work", "07:45", "11:50")
    await added(hass, "work", "13:00", "14:00")
    await added(hass, "einsatz", "15:00", "16:00")

    asked = await overlaps(
        hass,
        hass_ws_client,
        kind="einsatz",
        start=f"{D} 10:00:00",
        end=f"{D} 11:30:00",
    )
    assert asked == [("work", "07:45", "11:50")]
    assert await overlaps(
        hass,
        hass_ws_client,
        kind="work",
        start=f"{D} 14:30:00",
        end=f"{D} 15:30:00",
    ) == [("einsatz", "15:00", "16:00")]
    moved = await overlaps(hass, hass_ws_client, session_id=work, end=f"{D} 15:30:00")
    assert moved == [("einsatz", "15:00", "16:00")]
