from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from ._helpers import call, hours, move_to, nothing_stored, setup, state

KEY = "arbeitszeit.data"


def stored(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["sessions"]


async def add(hass, date: str, start: str, end: str, **extra) -> dict:
    return await call(
        hass, "add_session", date=date, start=start, end=end, kind="work", **extra
    )


async def test_add_session_is_stored_as_utc_and_counted(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 14:00")

    result = await add(hass, "2026-12-07", "08:00:00", "12:00:00", note="synthetic")

    [session] = stored(hass_storage)
    assert result["session_id"] == session["id"]
    assert session["start"] == "2026-12-07T07:00:00+00:00"
    assert session["end"] == "2026-12-07T11:00:00+00:00"
    assert (session["kind"], session["source"], session["note"]) == (
        "work",
        "manual",
        "synthetic",
    )
    assert hours(hass, entry, "today") == pytest.approx(4.0)


@pytest.mark.parametrize(
    ("now", "sessions", "today"),
    [
        (
            "2026-12-07 14:00",
            [
                ("2026-12-07", "08:00:00", "12:00:00"),
                ("2026-12-07", "12:00:00", "13:30:00"),
            ],
            5.5,
        ),
        ("2026-10-25 12:00", [("2026-10-25", "01:30:00", "03:30:00")], 3.0),
    ],
)
async def test_added_sessions_count_real_elapsed_time(
    hass, hass_storage, freezer, now, sessions, today
):
    entry = await setup(hass, freezer, now)

    for session in sessions:
        await add(hass, *session)

    assert hours(hass, entry, "today") == pytest.approx(today)


@pytest.mark.parametrize(
    ("start", "end", "key"),
    [
        ("11:30:00", "13:00:00", "session_overlap"),
        ("13:00:00", "13:00:00", "end_before_start"),
        ("13:00:00", "12:30:00", "end_before_start"),
    ],
)
async def test_a_refused_add_stores_nothing(
    hass, hass_storage, freezer, start, end, key
):
    entry = await setup(hass, freezer, "2026-12-07 14:00")
    await add(hass, "2026-12-07", "08:00:00", "12:00:00")

    with pytest.raises(ServiceValidationError) as err:
        await add(hass, "2026-12-07", start, end)

    assert err.value.translation_key == key
    assert len(stored(hass_storage)) == 1
    assert hours(hass, entry, "today") == pytest.approx(4.0)


@pytest.mark.parametrize(
    ("now", "start_time", "later", "end_time", "today", "week"),
    [
        ("2026-12-07 08:12", None, "2026-12-07 12:30", None, 4.3, 4.3),
        (
            "2026-12-07 16:00",
            "2026-12-07 08:00:00",
            "2026-12-07 16:00",
            "2026-12-07 15:00:00",
            7.0,
            7.0,
        ),
        ("2026-12-07 23:30", "2026-12-07 23:00:00", "2026-12-08 00:30", None, 0.5, 1.5),
    ],
)
async def test_start_and_stop_book_the_clock_or_the_given_times(
    hass, hass_storage, freezer, now, start_time, later, end_time, today, week
):
    entry = await setup(hass, freezer, now)

    started = await call(
        hass, "start", **({"start_time": start_time} if start_time else {})
    )
    [open_session] = stored(hass_storage)
    assert started["session_id"] == open_session["id"]
    assert open_session["end"] is None
    assert state(hass, entry, "status").state == "arbeitet"
    assert state(hass, entry, "tracking", "switch").state == "on"
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "start")
    assert err.value.translation_key == "session_already_open"

    await move_to(hass, freezer, later)
    await call(hass, "stop", **({"end_time": end_time} if end_time else {}))

    [closed] = stored(hass_storage)
    assert closed["end"] is not None
    assert state(hass, entry, "status").state == "inaktiv"
    assert hours(hass, entry, "today") == pytest.approx(today)
    assert hours(hass, entry, "week") == pytest.approx(week)


async def test_an_open_session_counts_up_to_now_until_it_is_discarded(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    await call(hass, "start")
    assert hours(hass, entry, "today") == pytest.approx(0.0)

    await move_to(hass, freezer, "2026-12-07 09:30")
    assert hours(hass, entry, "today") == pytest.approx(1.5)

    await call(hass, "discard_current")

    assert stored(hass_storage) == []
    assert state(hass, entry, "status").state == "inaktiv"
    assert hours(hass, entry, "today") == pytest.approx(0.0)
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "discard_current")
    assert err.value.translation_key == "no_open_session"


@pytest.mark.parametrize(
    ("now", "date", "start", "end", "edit", "today", "week"),
    [
        (
            "2026-12-07 14:00",
            "2026-12-07",
            "08:00:00",
            "12:00:00",
            {"end": "2026-12-07 13:30:00", "note": "corrected"},
            5.5,
            5.5,
        ),
        (
            "2026-12-08 12:00",
            "2026-12-07",
            "22:00:00",
            "23:00:00",
            {"end": "2026-12-08 02:00:00"},
            2.0,
            4.0,
        ),
    ],
)
async def test_edit_session_changes_the_times_and_marks_it_edited(
    hass, hass_storage, freezer, now, date, start, end, edit, today, week
):
    entry = await setup(hass, freezer, now)
    added = await add(hass, date, start, end)

    await call(hass, "edit_session", session_id=added["session_id"], **edit)

    [session] = stored(hass_storage)
    assert session["source"] == "edited"
    assert session["note"] == edit.get("note", "")
    assert hours(hass, entry, "today") == pytest.approx(today)
    assert hours(hass, entry, "week") == pytest.approx(week)


async def test_edit_session_closes_an_open_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    started = await call(hass, "start")
    await move_to(hass, freezer, "2026-12-07 10:00")

    await call(
        hass,
        "edit_session",
        session_id=started["session_id"],
        end="2026-12-07 09:00:00",
    )

    assert state(hass, entry, "status").state == "inaktiv"
    assert hours(hass, entry, "today") == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("end", "key"),
    [
        ("2026-12-07 12:30:00", "session_overlap"),
        ("2026-12-07 07:00:00", "end_before_start"),
    ],
)
async def test_a_refused_edit_changes_nothing(hass, hass_storage, freezer, end, key):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    first = await add(hass, "2026-12-07", "08:00:00", "10:00:00")
    await add(hass, "2026-12-07", "12:00:00", "14:00:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_session", session_id=first["session_id"], end=end)

    assert err.value.translation_key == key
    assert stored(hass_storage)[0]["end"] == "2026-12-07T09:00:00+00:00"
    assert hours(hass, entry, "today") == pytest.approx(4.0)


async def test_delete_session_removes_it_from_the_totals(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 14:00")
    added = await add(hass, "2026-12-07", "08:00:00", "12:00:00")

    await call(hass, "delete_session", session_id=added["session_id"])

    assert stored(hass_storage) == []
    assert hours(hass, entry, "today") == pytest.approx(0.0)


async def test_the_switch_and_the_button_start_and_stop_with_the_clock(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:12")
    switch = state(hass, entry, "tracking", "switch").entity_id
    button = state(hass, entry, "stop_now", "button").entity_id
    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )
    nothing_stored(hass_storage)
    assert hass.states.get(switch).state == "off"

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": switch}, blocking=True
    )
    assert hass.states.get(switch).state == "on"
    assert stored(hass_storage)[0]["start"] == "2026-12-07T07:12:00+00:00"
    await move_to(hass, freezer, "2026-12-07 12:30")
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": switch}, blocking=True
    )
    assert hass.states.get(switch).state == "off"
    assert stored(hass_storage)[0]["end"] == "2026-12-07T11:30:00+00:00"

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": switch}, blocking=True
    )
    await move_to(hass, freezer, "2026-12-07 13:30")
    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )

    assert stored(hass_storage)[1]["end"] == "2026-12-07T12:30:00+00:00"
    assert hass.states.get(switch).state == "off"
    assert hours(hass, entry, "today") == pytest.approx(5.3)


@pytest.mark.parametrize(
    ("service", "data", "key"),
    [
        ("stop", {}, "no_open_session"),
        ("edit_session", {"session_id": "nope", "note": "x"}, "session_not_found"),
        ("delete_session", {"session_id": "nope"}, "session_not_found"),
    ],
)
async def test_services_refuse_without_a_matching_session(
    hass, hass_storage, freezer, service, data, key
):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, service, **data)

    assert err.value.translation_key == key
    nothing_stored(hass_storage)
