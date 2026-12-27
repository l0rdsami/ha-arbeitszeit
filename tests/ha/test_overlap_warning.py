from ._detect import at, run_to, span, utc
from ._helpers import call, setup
from ._store_data import stored
from .test_einsatz_runtime import calls_of, working
from .test_panel import non_admin_client

NOW = "2026-12-07 18:00"
D = "2026-12-07"


def works(hass_storage) -> list[tuple[str, str | None]]:
    found = calls_of(stored(hass_storage), "work")
    return [span(s) for s in sorted(found, key=lambda s: s["start"])]


async def added(hass, kind: str, start: str, end: str) -> str:
    result = await call(hass, "add_session", date=D, start=start, end=end, kind=kind)
    return result["session_id"]


async def sent(hass, hass_ws_client, command: str, **data) -> dict:
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": f"arbeitszeit/{command}", **data})
    return await client.receive_json()


async def warned(hass, hass_ws_client, **query) -> list[tuple]:
    result = (await sent(hass, hass_ws_client, "overlaps", **query))["result"]
    return [(s["kind"], s["start_time"], s["end_time"]) for s in result["sessions"]]


def pair(start: str, end: str) -> tuple[str, str]:
    return utc(start), utc(end)


async def test_the_sessions_concerned_are_named(
    hass, hass_storage, freezer, hass_ws_client
):
    await setup(hass, freezer, NOW)
    work = await added(hass, "work", "07:45", "11:50")
    await added(hass, "work", "13:00", "14:00")
    await added(hass, "einsatz", "15:00", "16:00")

    hole = {"kind": "einsatz", "start": f"{D} 10:00:00", "end": f"{D} 11:30:00"}
    assert await warned(hass, hass_ws_client, **hole) == [("work", "07:45", "11:50")]
    inside = {"kind": "work", "start": f"{D} 14:30:00", "end": f"{D} 15:30:00"}
    assert await warned(hass, hass_ws_client, **inside) == [
        ("einsatz", "15:00", "16:00")
    ]
    moved = {"session_id": work, "end": f"{D} 15:30:00"}
    assert await warned(hass, hass_ws_client, **moved) == [
        ("einsatz", "15:00", "16:00")
    ]


async def test_an_einsatz_over_work_leaves_the_work_as_entered(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "07:45", "11:50")

    await added(hass, "einsatz", "10:00", "11:30")

    assert works(hass_storage) == [pair("07:45", "11:50")]


async def test_nothing_under_one_minute_is_named(
    hass, hass_storage, freezer, hass_ws_client
):
    await setup(hass, freezer, NOW)
    await added(hass, "work", "08:00", "10:00:30")
    query = {"kind": "einsatz", "start": f"{D} 10:00:00", "end": f"{D} 10:30:00"}

    assert await warned(hass, hass_ws_client, **query) == []


async def test_overlaps_needs_times_or_a_session(
    hass, hass_storage, freezer, hass_ws_client
):
    await setup(hass, freezer, NOW)

    answer = await sent(hass, hass_ws_client, "overlaps", kind="work")

    assert answer["success"] is False
    assert answer["error"]["code"] == "invalid_format"


async def test_confirming_over_work_warns_and_changes_no_work(
    hass, hass_storage, freezer, hass_ws_client
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await run_to(hass, freezer, "10:30")
    (einsatz,) = calls_of(stored(hass_storage), "einsatz")
    query = {"session_id": einsatz["id"]}
    assert await warned(hass, hass_ws_client, **query) == []
    query["confirm"] = True
    assert await warned(hass, hass_ws_client, **query) == [("work", "08:02", None)]

    await sent(hass, hass_ws_client, "confirm_session", session_id=einsatz["id"])
    await hass.async_block_till_done()

    assert works(hass_storage) == [(utc("08:02"), None)]
