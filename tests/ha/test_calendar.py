from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from ._helpers import DOMAIN, call, entity_id, hours, local, move_to, setup, state
from ._store_data import KEY
from .test_options_flow import open_step, submit

NOW = "2026-12-07 16:00"


def sessions(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["sessions"]


def calendar_id(hass: HomeAssistant, entry) -> str:
    eid = entity_id(entry, hass, "calendar", "calendar")
    assert eid is not None, "the calendar entity does not exist"
    return eid


async def events(hass: HomeAssistant, entry, first: str, last: str) -> list[dict]:
    eid = calendar_id(hass, entry)
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": eid,
            "start_date_time": local(first).isoformat(),
            "end_date_time": local(last).isoformat(),
        },
        blocking=True,
        return_response=True,
    )
    return [
        {
            "start": datetime.fromisoformat(e["start"]),
            "end": datetime.fromisoformat(e["end"]),
            "summary": e["summary"],
            "description": e.get("description", ""),
        }
        for e in result[eid]["events"]
    ]


async def work(hass, start="08:00:00", end="12:00:00", **extra):
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start=start,
        end=end,
        kind=extra.pop("kind", "work"),
        **extra,
    )


@pytest.fixture
def client(hass, hass_ws_client, hass_admin_user):

    async def connect():
        refresh = await hass.auth.async_create_refresh_token(
            hass_admin_user,
            "calendar tests",
            access_token_expiration=timedelta(days=1),
        )
        return await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))

    return connect


async def ws(client, message: dict) -> dict:
    connection = await client()
    await connection.send_json_auto_id(message)
    return await connection.receive_json()


async def edit(hass, client, entry, uid: str, **event) -> dict:
    return await ws(
        client,
        {
            "type": "calendar/event/update",
            "entity_id": calendar_id(hass, entry),
            "uid": uid,
            "event": event,
        },
    )


def only_session_id(hass_storage: dict, index: int = 0) -> str:
    return sessions(hass_storage)[index]["id"]


async def test_events_match_the_stored_sessions(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "12:30:00", "15:00:00", note="Projekt")
    await work(hass, "13:00:00", "14:00:00", kind="einsatz")

    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")

    assert calendar_id(hass, entry) == "calendar.arbeitszeit"
    assert [(e["start"], e["end"], e["summary"], e["description"]) for e in found] == [
        (local("2026-12-07 08:00"), local("2026-12-07 12:00"), "Work", ""),
        (local("2026-12-07 12:30"), local("2026-12-07 15:00"), "Work", "Projekt"),
        (local("2026-12-07 13:00"), local("2026-12-07 14:00"), "Call-out", ""),
    ]
    uid = only_session_id(hass_storage)
    await call(hass, "edit_session", session_id=uid, end="2026-12-07 11:00:00")
    await call(hass, "delete_session", session_id=only_session_id(hass_storage, 1))
    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [e["end"] for e in found] == [
        local("2026-12-07 11:00"),
        local("2026-12-07 14:00"),
    ]


async def test_a_session_over_midnight_is_one_event_seen_from_both_days(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "add_session", date="2026-12-06", start="22:00:00", end="23:30:00")
    await call(
        hass,
        "edit_session",
        session_id=only_session_id(hass_storage),
        end="2026-12-07 02:00:00",
    )

    for first, last in (
        ("2026-12-06 00:00", "2026-12-07 00:00"),
        ("2026-12-07 00:00", "2026-12-08 00:00"),
    ):
        found = await events(hass, entry, first, last)
        assert [(e["start"], e["end"]) for e in found] == [
            (local("2026-12-06 22:00"), local("2026-12-07 02:00"))
        ]


async def test_an_open_session_is_an_event_reaching_to_now(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")

    found = await events(hass, entry, "2026-12-07 00:00", NOW)

    assert [(e["start"], e["end"], e["summary"]) for e in found] == [
        (local("2026-12-07 15:00"), local("2026-12-07 16:00"), "Work")
    ]
    assert state(hass, entry, "calendar", "calendar").state == "on"


async def two_sessions(hass, kind="work"):
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "12:30:00", "15:00:00", kind=kind)


async def open_session(hass):
    await call(hass, "start", start_time="2026-12-07 15:00:00")


@pytest.mark.parametrize(
    ("make", "index", "dtstart", "dtend", "summary", "start", "end"),
    [
        (work, 0, "08:30", "11:00", "Work", "07:30", "10:00"),
        (
            lambda h: two_sessions(h, "einsatz"),
            1,
            "11:00",
            "14:00",
            "Call-out",
            "10:00",
            "13:00",
        ),
        (open_session, 0, "14:30", "16:16", "Work", "13:30", None),
    ],
)
async def test_an_event_moved_in_the_calendar_moves_the_session(
    hass,
    hass_storage,
    client,
    freezer,
    make,
    index,
    dtstart,
    dtend,
    summary,
    start,
    end,
):
    entry = await setup(hass, freezer, NOW)
    await make(hass)

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage, index),
        dtstart=f"2026-12-07T{dtstart}:00+01:00",
        dtend=f"2026-12-07T{dtend}:00+01:00",
        summary=summary,
        description="Nachgetragen",
    )

    assert result["success"], result
    stored = sessions(hass_storage)[index]
    assert stored["start"] == f"2026-12-07T{start}:00+00:00"
    assert stored["end"] == (end and f"2026-12-07T{end}:00+00:00")
    assert stored["note"] == "Nachgetragen"


@pytest.mark.parametrize(
    ("make", "index", "dtstart", "dtend", "summary", "key"),
    [
        (two_sessions, 1, "11:30", "13:00", "Arbeit", "session_overlap"),
        (two_sessions, 1, "07:00", "12:45", "Arbeit", "session_overlap"),
        (work, 0, "08:00", "11:00", "Besprechung", "calendar_title_fixed"),
        (open_session, 0, "15:00", "15:30", "Arbeit", "calendar_open_end"),
    ],
)
async def test_a_refused_calendar_edit_answers_in_the_users_language(
    hass, hass_storage, client, freezer, make, index, dtstart, dtend, summary, key
):
    entry = await setup(hass, freezer, NOW, language="de")
    await make(hass)
    before = [dict(s) for s in sessions(hass_storage)]

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage, index),
        dtstart=f"2026-12-07T{dtstart}:00+01:00",
        dtend=f"2026-12-07T{dtend}:00+01:00",
        summary=summary,
    )

    assert result["error"]["code"] == "failed", result
    texts = await async_get_translations(hass, "de", "exceptions", [DOMAIN])
    assert (
        result["error"]["message"]
        == texts[f"component.{DOMAIN}.exceptions.{key}.message"]
    )
    assert sessions(hass_storage) == before


@pytest.mark.parametrize(
    ("dtstart", "dtend", "start", "end"),
    [
        (
            "2026-12-07T09:00",
            "2026-12-07T10:30",
            "2026-12-07T08:00",
            "2026-12-07T09:30",
        ),
        (
            "2026-12-06T22:00",
            "2026-12-07T01:00",
            "2026-12-06T21:00",
            "2026-12-07T00:00",
        ),
    ],
)
async def test_creating_an_event_adds_a_work_session(
    hass, hass_storage, client, freezer, dtstart, dtend, start, end
):
    entry = await setup(hass, freezer, NOW)

    result = await ws(
        client,
        {
            "type": "calendar/event/create",
            "entity_id": calendar_id(hass, entry),
            "event": {
                "dtstart": f"{dtstart}:00+01:00",
                "dtend": f"{dtend}:00+01:00",
                "summary": "Anything",
                "description": "Aus dem Kalender",
            },
        },
    )

    assert result["success"], result
    [stored] = sessions(hass_storage)
    assert (stored["kind"], stored["start"], stored["end"], stored["note"]) == (
        "work",
        f"{start}:00+00:00",
        f"{end}:00+00:00",
        "Aus dem Kalender",
    )


async def test_deleting_an_event_deletes_the_session(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "13:00:00", "14:00:00")
    keep = only_session_id(hass_storage, 1)

    result = await ws(
        client,
        {
            "type": "calendar/event/delete",
            "entity_id": calendar_id(hass, entry),
            "uid": only_session_id(hass_storage, 0),
        },
    )

    assert result["success"], result
    assert [s["id"] for s in sessions(hass_storage)] == [keep]


async def set_calendar_view(hass, entry, on: bool) -> None:
    result = await open_step(hass, entry, "behaviour")
    await submit(hass, result, {"calendar_view": on})
    await hass.async_block_till_done()


def without_fetch_time(hass_storage):
    data = hass_storage[KEY]["data"]
    return {k: v for k, v in data.items() if k != "holidays_fetched_at"}


async def test_the_option_removes_and_restores_the_entity_and_keeps_the_data(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-08",
        end_date="2026-12-08",
        kind="urlaub",
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    before = without_fetch_time(hass_storage)

    await set_calendar_view(hass, entry, False)

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id("calendar", DOMAIN, f"{entry.entry_id}_calendar")
        is None
    )
    assert hass.states.get("calendar.arbeitszeit") is None
    await work(hass, "13:00:00", "14:00:00")
    assert hours(hass, entry, "today") == pytest.approx(5.0)
    await call(hass, "delete_session", session_id=only_session_id(hass_storage, 1))
    assert without_fetch_time(hass_storage) == before

    await set_calendar_view(hass, entry, True)

    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [(e["start"], e["end"]) for e in found] == [
        (local("2026-12-07 08:00"), local("2026-12-07 12:00"))
    ]


async def listed_end(hass, entry, first: str, last: str) -> datetime:
    [found] = await events(hass, entry, first, last)
    return found["end"]


async def fire_calendar_end_trigger(hass, entry, fired_calls):
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "triggers": {
                    "trigger": "calendar",
                    "event": "end",
                    "entity_id": calendar_id(hass, entry),
                },
                "actions": {"action": "test.fired"},
            }
        },
    )
    await hass.async_block_till_done()


async def advance(hass, freezer, first: str, last: str) -> None:
    moment = local(first)
    while moment < local(last):
        moment += timedelta(minutes=15)
        await move_to(hass, freezer, (moment + timedelta(seconds=1)).isoformat()[:19])


async def test_the_calendar_end_trigger_does_not_fire_while_a_session_is_open(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")
    fired = async_mock_service(hass, "test", "fired")
    await fire_calendar_end_trigger(hass, entry, fired)
    try:
        await advance(hass, freezer, NOW, "2026-12-07 17:00")
        assert fired == []

        await call(hass, "stop")
        await advance(hass, freezer, "2026-12-07 17:00", "2026-12-07 18:00")
        assert fired == []
    finally:
        await hass.services.async_call(
            "automation", "turn_off", {"entity_id": "all"}, blocking=True
        )


async def test_the_current_event_follows_a_change_of_language(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")
    assert state(hass, entry, "calendar", "calendar").attributes["message"] == "Work"

    hass.config.language = "de"
    await move_to(hass, freezer, "2026-12-07 16:01")

    assert state(hass, entry, "calendar", "calendar").attributes["message"] == "Arbeit"


async def test_a_session_over_the_end_of_summer_time_is_three_hours(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-10-26 10:00")
    await call(
        hass,
        "add_session",
        date="2026-10-25",
        start="01:30:00",
        end="03:30:00",
        kind="work",
    )

    [found] = await events(hass, entry, "2026-10-25 00:00", "2026-10-26 00:00")

    assert found["end"] - found["start"] == timedelta(hours=3)
    assert found["start"] == datetime(2026, 10, 24, 23, 30, tzinfo=UTC)
    assert found["end"] == datetime(2026, 10, 25, 2, 30, tzinfo=UTC)
    assert found["start"].utcoffset() == timedelta(hours=2)
    assert found["end"].utcoffset() == timedelta(hours=1)


@pytest.mark.parametrize(
    ("first", "last", "listed"),
    [
        ("2026-12-06 00:00", "2026-12-07 00:00", False),
        ("2026-12-08 00:00", "2026-12-09 00:00", False),
        ("2026-12-07 12:00", "2026-12-07 13:00", False),
        ("2026-12-07 07:00", "2026-12-07 08:00", False),
        ("2026-12-07 11:59", "2026-12-07 12:30", True),
        ("2026-12-07 07:00", "2026-12-07 08:01", True),
        ("2026-12-07 08:00", "2026-12-07 12:00", True),
    ],
)
async def test_the_query_window_is_half_open(
    hass, hass_storage, freezer, first, last, listed
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")

    found = await events(hass, entry, first, last)

    assert (len(found) == 1) is listed


async def test_an_all_day_edit_is_refused(hass, hass_storage, client, freezer):
    entry = await setup(hass, freezer, NOW, language="de")
    await work(hass)
    before = [dict(s) for s in sessions(hass_storage)]

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage),
        dtstart="2026-12-07",
        dtend="2026-12-08",
        summary="Arbeit",
    )

    assert result["error"]["code"] == "failed", result
    texts = await async_get_translations(hass, "de", "exceptions", [DOMAIN])
    assert (
        result["error"]["message"]
        == texts[f"component.{DOMAIN}.exceptions.calendar_event_unsupported.message"]
    )
    assert sessions(hass_storage) == before
