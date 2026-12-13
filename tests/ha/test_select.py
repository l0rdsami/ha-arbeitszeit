from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from ._helpers import call, entity_id, move_to, setup
from ._store_data import file_of

KEY = "arbeitszeit.data"


def stored(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["sessions"]


async def add(hass, day: str, start: str, end: str, kind: str = "work") -> str:
    result = await call(
        hass, "add_session", date=day, start=start, end=end, kind=kind, note=""
    )
    return result["session_id"]


def select_id(hass, entry) -> str:
    eid = entity_id(entry, hass, "select", "session")
    assert eid is not None, "no select entity"
    return eid


def shown(hass, entry):
    return hass.states.get(select_id(hass, entry))


async def choose(hass, entry, option: str) -> None:
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": select_id(hass, entry), "option": option},
        blocking=True,
    )


async def test_lists_only_the_last_14_days_newest_first_and_follows_the_clock(
    hass, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    assert shown(hass, entry).attributes["options"] == []
    assert shown(hass, entry).state == "unknown"
    await add(hass, "2026-12-01", "08:00:00", "09:00:00")
    await add(hass, "2026-12-02", "08:12:00", "12:30:00")
    await add(hass, "2026-12-09", "09:00:00", "10:00:00")
    await add(hass, "2026-12-09", "20:00:00", "21:15:00", "einsatz")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")

    assert shown(hass, entry).attributes["options"] == [
        "Di 15.12. 08:00–10:00 (Arbeit)",
        "Mi 09.12. 20:00–21:15 (Einsatz)",
        "Mi 09.12. 09:00–10:00 (Arbeit)",
        "Mi 02.12. 08:12–12:30 (Arbeit)",
    ]
    with pytest.raises(ServiceValidationError):
        await choose(hass, entry, "Di 01.12. 08:00–09:00 (Arbeit)")
    await move_to(hass, freezer, "2026-12-16 00:01")
    assert (
        "Mi 02.12. 08:12–12:30 (Arbeit)" not in shown(hass, entry).attributes["options"]
    )


async def test_the_services_act_on_the_selection_unless_given_an_id(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-09", "09:00:00", "10:00:00")
    await add(hass, "2026-12-09", "20:00:00", "21:15:00", "einsatz")
    other = await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    await choose(hass, entry, "Mi 09.12. 09:00–10:00 (Arbeit)")

    edited = await call(hass, "edit_session", end="2026-12-09T11:30:00")
    assert edited == {"session": "Mi 09.12. 09:00–11:30 (Arbeit)"}
    assert shown(hass, entry).state == "Mi 09.12. 09:00–11:30 (Arbeit)"
    deleted = await call(hass, "delete_session", session_id=other)
    assert deleted == {"session": "Di 15.12. 08:00–10:00 (Arbeit)"}
    await choose(hass, entry, "Mi 09.12. 20:00–21:15 (Einsatz)")
    changed = await call(hass, "edit_einsatz", no_credit=True)
    assert changed == {"session": "Mi 09.12. 20:00–21:15 (Einsatz)"}
    await call(hass, "delete_session")

    [left] = stored(hass_storage)
    assert (left["start"], left["end"]) == (
        "2026-12-09T08:00:00+00:00",
        "2026-12-09T10:30:00+00:00",
    )
    assert shown(hass, entry).state == "unknown"
    assert shown(hass, entry).attributes["options"] == [
        "Mi 09.12. 09:00–11:30 (Arbeit)"
    ]


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("edit_session", {"note": "x"}),
        ("delete_session", {}),
        ("edit_einsatz", {"no_credit": True}),
    ],
)
async def test_nothing_selected_is_refused_and_changes_nothing(
    hass, hass_storage, freezer, service, data
):
    await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    before = [dict(s) for s in stored(hass_storage)]

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, service, **data)

    assert err.value.translation_key == "no_session_selected"
    assert stored(hass_storage) == before


async def test_a_running_session_shows_laeuft_and_the_selection_follows_the_stop(
    hass, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 09:30")
    await call(hass, "start", start_time="2026-12-15T08:00:00")
    assert shown(hass, entry).attributes["options"] == [
        "Di 15.12. 08:00–läuft (Arbeit)"
    ]
    await choose(hass, entry, "Di 15.12. 08:00–läuft (Arbeit)")

    await call(hass, "stop", end_time="2026-12-15T09:00:00")

    assert shown(hass, entry).state == "Di 15.12. 08:00–09:00 (Arbeit)"


async def test_a_session_past_midnight_is_stored_and_labelled_with_its_start_day(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await call(
        hass,
        "add_session",
        date="2026-12-14",
        start="22:00:00",
        end="01:00:00",
        end_date="2026-12-15",
        kind="einsatz",
        note="",
    )

    [s] = stored(hass_storage)
    assert (s["start"], s["end"]) == (
        "2026-12-14T21:00:00+00:00",
        "2026-12-15T00:00:00+00:00",
    )
    assert shown(hass, entry).attributes["options"] == [
        "Mo 14.12. 22:00–01:00 (Einsatz)"
    ]


def _work(sid: str, start: str, end: str, kind: str = "work") -> dict:
    return {
        "id": sid,
        "kind": kind,
        "start": start,
        "end": end,
        "source": "manual",
        "note": "",
        "breaks": [],
        "confirmed": True,
        "no_credit": False,
        "employer_credit_minutes": None,
        "credit_next_day": None,
    }


async def test_a_session_across_the_fall_back_hour_shows_wall_clock_times(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {
            "sessions": [
                _work("a", "2026-10-24T23:30:00+00:00", "2026-10-25T01:30:00+00:00")
            ]
        }
    )
    entry = await setup(hass, freezer, "2026-10-26 10:00")

    assert shown(hass, entry).attributes["options"] == [
        "So 25.10. 01:30–02:30 (Arbeit)"
    ]


async def test_equal_labels_in_the_fall_back_hour_stay_two_options(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {
            "sessions": [
                _work("cest", "2026-10-25T00:10:00+00:00", "2026-10-25T00:40:00+00:00"),
                _work("cet", "2026-10-25T01:10:00+00:00", "2026-10-25T01:40:00+00:00"),
            ]
        }
    )
    entry = await setup(hass, freezer, "2026-10-26 10:00")

    assert shown(hass, entry).attributes["options"] == [
        "So 25.10. 02:10–02:40 (Arbeit, CET)",
        "So 25.10. 02:10–02:40 (Arbeit, CEST)",
    ]
    await choose(hass, entry, "So 25.10. 02:10–02:40 (Arbeit, CEST)")
    await call(hass, "delete_session")
    assert shown(hass, entry).attributes["options"] == [
        "So 25.10. 02:10–02:40 (Arbeit)"
    ]
