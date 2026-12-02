"""PR 6: the optional calendar view (PLAN §5, IMPLEMENTATION §7.1).

Now = Mon 7 Dec 2026 16:00 Berlin (CET, UTC+1), so 08:00 local = 07:00 UTC.
The calendar is a view on the store: its events are the sessions, and an edit in
the calendar goes through the same validation as the services.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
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
    """The calendar's events between two local times, as (start, end, ...) dicts."""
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
    """Connects a websocket client when called, i.e. after the test has frozen
    the clock in 2026: a client that was connected before the jump is dropped
    now and then, and its access token would have expired."""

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


# -- events match the stored sessions --


async def test_the_calendar_is_on_by_default_and_named_arbeitszeit(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)

    eid = calendar_id(hass, entry)

    assert eid == "calendar.arbeitszeit"
    assert hass.states.get(eid) is not None


async def test_events_match_the_stored_sessions(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "12:30:00", "15:00:00", note="Projekt")
    await work(hass, "13:00:00", "14:00:00", kind="einsatz")

    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")

    assert [(e["start"], e["end"], e["summary"], e["description"]) for e in found] == [
        (local("2026-12-07 08:00"), local("2026-12-07 12:00"), "Work", ""),
        (local("2026-12-07 12:30"), local("2026-12-07 15:00"), "Work", "Projekt"),
        (local("2026-12-07 13:00"), local("2026-12-07 14:00"), "Call-out", ""),
    ]


async def test_the_event_titles_are_german(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW, language="de")
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "13:00:00", "14:00:00", kind="einsatz")

    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")

    assert [e["summary"] for e in found] == ["Arbeit", "Einsatz"]


async def test_a_day_without_sessions_has_no_events(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    await work(hass)

    assert await events(hass, entry, "2026-12-06 00:00", "2026-12-07 00:00") == []
    assert await events(hass, entry, "2026-12-08 00:00", "2026-12-09 00:00") == []


async def test_a_session_over_midnight_is_one_event_seen_from_both_days(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(
        hass,
        "add_session",
        date="2026-12-06",
        start="22:00:00",
        end="23:30:00",
        kind="work",
    )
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


async def test_the_calendar_follows_changes_made_through_the_services(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass)
    uid = only_session_id(hass_storage)

    await call(hass, "edit_session", session_id=uid, end="2026-12-07 11:00:00")
    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [e["end"] for e in found] == [local("2026-12-07 11:00")]

    await call(hass, "delete_session", session_id=uid)
    assert await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00") == []


# -- editing in the calendar runs the same validation as the services --


async def test_moving_an_event_changes_the_stored_session(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass)
    uid = only_session_id(hass_storage)

    result = await edit(
        hass,
        client,
        entry,
        uid,
        dtstart="2026-12-07T08:30:00+01:00",
        dtend="2026-12-07T11:00:00+01:00",
        summary="Work",
        description="Nachgetragen",
    )

    assert result["success"], result
    [stored] = sessions(hass_storage)
    assert (stored["start"], stored["end"], stored["note"]) == (
        "2026-12-07T07:30:00+00:00",
        "2026-12-07T10:00:00+00:00",
        "Nachgetragen",
    )
    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [(e["start"], e["end"]) for e in found] == [
        (local("2026-12-07 08:30"), local("2026-12-07 11:00"))
    ]


@pytest.mark.parametrize(
    ("dtstart", "dtend"),
    [
        ("2026-12-07T11:30:00+01:00", "2026-12-07T13:00:00+01:00"),  # into 08-12
        ("2026-12-07T07:00:00+01:00", "2026-12-07T12:45:00+01:00"),  # over 08-12
    ],
)
async def test_an_overlap_made_in_the_calendar_is_rejected(
    hass, hass_storage, client, freezer, dtstart, dtend
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "12:30:00", "15:00:00")
    before = [dict(s) for s in sessions(hass_storage)]

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage, 1),
        dtstart=dtstart,
        dtend=dtend,
        summary="Work",
    )

    assert not result["success"], result
    assert result["error"]["code"] == "failed", result  # ours, not HA's schema
    assert sessions(hass_storage) == before
    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [(e["start"], e["end"]) for e in found] == [
        (local("2026-12-07 08:00"), local("2026-12-07 12:00")),
        (local("2026-12-07 12:30"), local("2026-12-07 15:00")),
    ]


async def test_an_einsatz_may_overlap_work_also_in_the_calendar(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "13:00:00", "14:00:00", kind="einsatz")

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage, 1),
        dtstart="2026-12-07T11:00:00+01:00",
        dtend="2026-12-07T14:00:00+01:00",
        summary="Call-out",
    )

    assert result["success"], result
    assert sessions(hass_storage)[1]["start"] == "2026-12-07T10:00:00+00:00"


@pytest.mark.parametrize(
    ("dtstart", "dtend"),
    [
        ("2026-12-07T16:30:00+01:00", "2026-12-07T17:30:00+01:00"),  # start after now
        ("2026-12-07T08:00:00+01:00", "2026-12-07T17:00:00+01:00"),  # end after now
        ("2026-12-07", "2026-12-08"),  # an all-day event is no work session
    ],
)
async def test_other_invalid_edits_are_rejected_and_change_nothing(
    hass, hass_storage, client, freezer, dtstart, dtend
):
    entry = await setup(hass, freezer, NOW)
    await work(hass)
    before = [dict(s) for s in sessions(hass_storage)]

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage),
        dtstart=dtstart,
        dtend=dtend,
        summary="Work",
    )

    assert not result["success"], result
    assert result["error"]["code"] == "failed", result  # ours, not HA's schema
    assert sessions(hass_storage) == before


async def test_the_start_of_an_open_session_can_be_moved_but_it_stays_open(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage),
        dtstart="2026-12-07T14:30:00+01:00",
        dtend="2026-12-07T16:16:00+01:00",  # the end shown to a window reaching on
        summary="Work",
    )

    assert result["success"], result
    [stored] = sessions(hass_storage)
    assert (stored["start"], stored["end"]) == ("2026-12-07T13:30:00+00:00", None)


async def test_creating_an_event_adds_a_work_session(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)

    result = await ws(
        client,
        {
            "type": "calendar/event/create",
            "entity_id": calendar_id(hass, entry),
            "event": {
                "dtstart": "2026-12-07T09:00:00+01:00",
                "dtend": "2026-12-07T10:30:00+01:00",
                "summary": "Anything",
                "description": "Aus dem Kalender",
            },
        },
    )

    assert result["success"], result
    [stored] = sessions(hass_storage)
    assert (stored["kind"], stored["start"], stored["end"], stored["note"]) == (
        "work",
        "2026-12-07T08:00:00+00:00",
        "2026-12-07T09:30:00+00:00",
        "Aus dem Kalender",
    )
    assert hass.states.get(calendar_id(hass, entry)) is not None


async def test_creating_an_event_over_midnight_works(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)

    result = await ws(
        client,
        {
            "type": "calendar/event/create",
            "entity_id": calendar_id(hass, entry),
            "event": {
                "dtstart": "2026-12-06T22:00:00+01:00",
                "dtend": "2026-12-07T01:00:00+01:00",
                "summary": "Nachtschicht",
            },
        },
    )

    assert result["success"], result
    [stored] = sessions(hass_storage)
    assert (stored["start"], stored["end"]) == (
        "2026-12-06T21:00:00+00:00",
        "2026-12-07T00:00:00+00:00",
    )


@pytest.mark.parametrize(
    ("dtstart", "dtend"),
    [
        ("2026-12-07T11:00:00+01:00", "2026-12-07T13:00:00+01:00"),  # overlap
        ("2026-12-07T16:30:00+01:00", "2026-12-07T17:30:00+01:00"),  # start after now
        ("2026-12-07T15:00:00+01:00", "2026-12-07T17:00:00+01:00"),  # end after now
        ("2026-12-08", "2026-12-09"),  # all day
    ],
)
async def test_an_invalid_new_event_is_rejected_and_nothing_is_stored(
    hass, hass_storage, client, freezer, dtstart, dtend
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    before = [dict(s) for s in sessions(hass_storage)]

    result = await ws(
        client,
        {
            "type": "calendar/event/create",
            "entity_id": calendar_id(hass, entry),
            "event": {"dtstart": dtstart, "dtend": dtend, "summary": "x"},
        },
    )

    assert not result["success"], result
    assert result["error"]["code"] == "failed", result  # ours, not HA's schema
    assert sessions(hass_storage) == before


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
    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [e["start"] for e in found] == [local("2026-12-07 13:00")]


async def test_deleting_an_unknown_event_is_rejected(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass)

    result = await ws(
        client,
        {
            "type": "calendar/event/delete",
            "entity_id": calendar_id(hass, entry),
            "uid": "does-not-exist",
        },
    )

    assert not result["success"], result
    assert len(sessions(hass_storage)) == 1


# -- the option --


async def set_calendar_view(hass, entry, on: bool) -> None:
    result = await open_step(hass, entry, "behaviour")
    await submit(hass, result, {"calendar_view": on})
    await hass.async_block_till_done()


async def test_turning_the_option_off_removes_the_entity_and_keeps_the_data(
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
    await hass.async_block_till_done()
    await hass.config_entries.async_unload(entry.entry_id)  # flush to the file
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    before = hass_storage[KEY]["data"]
    before = {k: v for k, v in before.items() if k != "holidays_fetched_at"}
    calendar_id(hass, entry)  # exists

    await set_calendar_view(hass, entry, False)

    assert (
        er.async_get(hass).async_get_entity_id(
            "calendar", DOMAIN, f"{entry.entry_id}_calendar"
        )
        is None
    )
    assert hass.states.get("calendar.arbeitszeit") is None
    await hass.config_entries.async_unload(entry.entry_id)
    after = {
        k: v for k, v in hass_storage[KEY]["data"].items() if k != "holidays_fetched_at"
    }
    assert after == before


async def test_everything_else_keeps_working_with_the_calendar_off(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await set_calendar_view(hass, entry, False)

    await work(hass, "08:00:00", "12:00:00")

    assert hours(hass, entry, "today") == pytest.approx(4.0)
    assert hass.states.get("calendar.arbeitszeit") is None


async def test_turning_the_option_on_again_brings_the_events_back(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await work(hass, "08:00:00", "12:00:00")
    await set_calendar_view(hass, entry, False)

    await set_calendar_view(hass, entry, True)

    found = await events(hass, entry, "2026-12-07 00:00", "2026-12-08 00:00")
    assert [(e["start"], e["end"]) for e in found] == [
        (local("2026-12-07 08:00"), local("2026-12-07 12:00"))
    ]


async def test_changing_another_option_leaves_the_calendar_alone(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    before = calendar_id(hass, entry)

    result = await open_step(hass, entry, "behaviour")
    await submit(hass, result, {"crediting": False})

    assert calendar_id(hass, entry) == before
    assert hass.states.get("calendar.arbeitszeit") is not None


# -- review follow-ups --


async def listed_end(hass, entry, first: str, last: str) -> datetime:
    [found] = await events(hass, entry, first, last)
    return found["end"]


async def test_an_open_session_ends_beyond_a_window_that_reaches_into_the_future(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")

    # window end 16:15 is after now (16:00): the session is still going on
    assert await listed_end(
        hass, entry, "2026-12-07 16:00", "2026-12-07 16:15"
    ) == local("2026-12-07 16:16")
    # HA's trigger windows run a little over 15 minutes when a poll is late
    assert await listed_end(
        hass, entry, "2026-12-07 16:00", "2026-12-07 16:15:01"
    ) == local("2026-12-07 16:16:01")
    # a window of exactly 15 minutes (HA's trigger span) is trigger-sized too
    assert await listed_end(
        hass, entry, "2026-12-07 15:50", "2026-12-07 16:05"
    ) == local("2026-12-07 16:06")
    # a window that ends at or before now sees it up to now
    assert await listed_end(
        hass, entry, "2026-12-07 00:00", "2026-12-07 16:00"
    ) == local("2026-12-07 16:00")
    assert await listed_end(
        hass, entry, "2026-12-07 14:00", "2026-12-07 15:30"
    ) == local("2026-12-07 16:00")


@pytest.mark.parametrize(
    ("first", "last"),
    [
        ("2026-12-07 00:00", "2026-12-08 00:00"),  # day
        ("2026-12-07 00:00", "2026-12-14 00:00"),  # week
        ("2026-12-01 00:00", "2027-01-01 00:00"),  # month
        ("2026-12-07 15:30", "2026-12-07 16:16"),  # just over the trigger span
    ],
)
async def test_day_week_and_month_windows_show_an_open_session_up_to_now(
    hass, hass_storage, freezer, first, last
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")

    assert await listed_end(hass, entry, first, last) == local("2026-12-07 16:00")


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
    """Move the clock in 15-minute steps, each a second late like a real timer
    (the trigger polls every 15 minutes)."""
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
        # Not even the real stop is seen: the session ends at the moment of the
        # stop, which lies before the trigger's next window starts, so HA never
        # asks for an `end` there. Use the `arbeitszeit_stopped` event instead.
        assert fired == []
    finally:  # no trigger timer may outlive the test
        await hass.services.async_call(
            "automation", "turn_off", {"entity_id": "all"}, blocking=True
        )


# -- errors arrive in the user's language --


async def test_a_rejected_calendar_edit_answers_in_german(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW, language="de")
    await work(hass, "08:00:00", "12:00:00")
    await work(hass, "12:30:00", "15:00:00")

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage, 1),
        dtstart="2026-12-07T11:30:00+01:00",
        dtend="2026-12-07T13:00:00+01:00",
        summary="Arbeit",
    )

    assert not result["success"], result
    assert "überschneidet" in result["error"]["message"]


async def test_placeholders_are_filled_in_german_calendar_errors(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW, language="de")

    result = await ws(
        client,
        {
            "type": "calendar/event/delete",
            "entity_id": calendar_id(hass, entry),
            "uid": "does-not-exist",
        },
    )

    assert result["error"]["message"] == "Diese Sitzung gibt es nicht."


# -- nothing is ignored silently --


async def test_changing_the_title_of_an_event_is_rejected(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW, language="de")
    await work(hass)
    before = [dict(s) for s in sessions(hass_storage)]

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage),
        dtstart="2026-12-07T08:00:00+01:00",
        dtend="2026-12-07T11:00:00+01:00",
        summary="Besprechung",
    )

    assert not result["success"], result
    assert result["error"]["code"] == "failed", result
    assert "Titel" in result["error"]["message"]
    assert sessions(hass_storage) == before


async def test_the_unchanged_title_in_the_users_language_is_accepted(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW, language="de")
    await work(hass, kind="einsatz")

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage),
        dtstart="2026-12-07T08:00:00+01:00",
        dtend="2026-12-07T11:00:00+01:00",
        summary="Einsatz",
    )

    assert result["success"], result


async def test_setting_the_end_of_an_open_session_is_rejected(
    hass, hass_storage, client, freezer
):
    entry = await setup(hass, freezer, NOW, language="de")
    await call(hass, "start", start_time="2026-12-07 15:00:00")
    before = [dict(s) for s in sessions(hass_storage)]

    result = await edit(
        hass,
        client,
        entry,
        only_session_id(hass_storage),
        dtstart="2026-12-07T15:00:00+01:00",
        dtend="2026-12-07T15:30:00+01:00",  # before now: an attempt to stop it
        summary="Arbeit",
    )

    assert not result["success"], result
    assert result["error"]["code"] == "failed", result
    assert "Stopp" in result["error"]["message"]
    assert sessions(hass_storage) == before


# -- titles are read per call --


async def test_the_current_event_follows_a_change_of_language(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await call(hass, "start", start_time="2026-12-07 15:00:00")
    assert state(hass, entry, "calendar", "calendar").attributes["message"] == "Work"

    hass.config.language = "de"
    await move_to(hass, freezer, "2026-12-07 16:01")

    assert state(hass, entry, "calendar", "calendar").attributes["message"] == "Arbeit"


# -- DST and window boundaries --


async def test_a_session_over_the_end_of_summer_time_is_three_hours(
    hass, hass_storage, freezer
):
    # Sun 25 Oct 2026: 03:00 CEST becomes 02:00 CET; 01:30 CEST - 03:30 CET = 3 h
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
        ("2026-12-07 12:00", "2026-12-07 13:00", False),  # starts where it ended
        ("2026-12-07 07:00", "2026-12-07 08:00", False),  # ends where it starts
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
