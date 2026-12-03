"""PR 7: the session select and the services' default (IMPL §7.1/§7.2, PLAN §7c).

Dec 2026: Mo 7, Di 8, Mi 9, Do 10, Fr 11, Mo 14, Di 15. Times are Berlin wall time
(winter: UTC+1). "Last 14 days" = today and the 13 days before it (local days).
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.translation import async_get_translations

from ._helpers import call, entity_id, setup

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


async def test_lists_only_the_last_14_days_newest_first(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-01", "08:00:00", "09:00:00")  # 14 days ago: out
    await add(hass, "2026-12-02", "08:12:00", "12:30:00")  # 13 days ago: in
    await add(hass, "2026-12-09", "09:00:00", "10:00:00")
    await add(hass, "2026-12-09", "20:00:00", "21:15:00", "einsatz")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")

    assert shown(hass, entry).attributes["options"] == [
        "Di 15.12. 08:00–10:00 (Arbeit)",
        "Mi 09.12. 20:00–21:15 (Einsatz)",
        "Mi 09.12. 09:00–10:00 (Arbeit)",
        "Mi 02.12. 08:12–12:30 (Arbeit)",
    ]


async def test_no_sessions_means_no_options_and_nothing_selected(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")

    assert shown(hass, entry).attributes["options"] == []
    assert shown(hass, entry).state == "unknown"


async def test_the_list_follows_the_clock(hass, freezer):
    from ._helpers import move_to

    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-02", "08:12:00", "12:30:00")
    assert len(shown(hass, entry).attributes["options"]) == 1

    # on 16 Dec the 2nd is 14 days back and drops out
    await move_to(hass, freezer, "2026-12-16 00:01")

    assert shown(hass, entry).attributes["options"] == []


async def test_edit_without_session_id_changes_the_selected_session(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-09", "09:00:00", "10:00:00")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    await choose(hass, entry, "Mi 09.12. 09:00–10:00 (Arbeit)")

    await call(hass, "edit_session", end="2026-12-09T11:30:00")

    by_start = {s["start"]: s for s in stored(hass_storage)}
    assert by_start["2026-12-09T08:00:00+00:00"]["end"] == "2026-12-09T10:30:00+00:00"
    assert by_start["2026-12-15T07:00:00+00:00"]["end"] == "2026-12-15T09:00:00+00:00"


async def test_selection_follows_the_session_when_its_label_changes(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-02", "08:12:00", "12:30:00")
    await choose(hass, entry, "Mi 02.12. 08:12–12:30 (Arbeit)")

    await call(hass, "edit_session", end="2026-12-02T12:45:00")

    assert shown(hass, entry).state == "Mi 02.12. 08:12–12:45 (Arbeit)"


async def test_delete_without_session_id_deletes_the_selected_one_and_clears_it(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-09", "09:00:00", "10:00:00")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    await choose(hass, entry, "Di 15.12. 08:00–10:00 (Arbeit)")

    await call(hass, "delete_session")

    assert [s["start"] for s in stored(hass_storage)] == ["2026-12-09T08:00:00+00:00"]
    assert shown(hass, entry).state == "unknown"
    assert shown(hass, entry).attributes["options"] == [
        "Mi 09.12. 09:00–10:00 (Arbeit)"
    ]


async def test_edit_einsatz_without_session_id_uses_the_selected_call(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-09", "20:00:00", "21:15:00", "einsatz")
    await choose(hass, entry, "Mi 09.12. 20:00–21:15 (Einsatz)")

    await call(hass, "edit_einsatz", no_credit=True)

    [session] = stored(hass_storage)
    assert session["no_credit"] is True


async def test_an_explicit_session_id_beats_the_selection(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-09", "09:00:00", "10:00:00")
    other = await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    await choose(hass, entry, "Mi 09.12. 09:00–10:00 (Arbeit)")

    await call(hass, "delete_session", session_id=other)

    assert [s["start"] for s in stored(hass_storage)] == ["2026-12-09T08:00:00+00:00"]


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("edit_session", {"note": "x"}),
        ("delete_session", {}),
        ("edit_einsatz", {"no_credit": True}),
    ],
)
async def test_nothing_selected_is_a_german_error_and_changes_nothing(
    hass, hass_storage, freezer, service, data
):
    await setup(hass, freezer, "2026-12-15 12:00", language="de")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    before = [dict(s) for s in stored(hass_storage)]

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, service, **data)

    assert err.value.translation_key == "no_session_selected"
    assert stored(hass_storage) == before
    texts = await async_get_translations(hass, "de", "exceptions", ["arbeitszeit"])
    assert (
        texts["component.arbeitszeit.exceptions.no_session_selected.message"]
        == "Es ist keine Sitzung ausgewählt. Bitte zuerst eine Sitzung auswählen."
    )


async def test_picking_a_session_outside_the_list_is_refused(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-02", "08:12:00", "12:30:00")

    with pytest.raises(ServiceValidationError):
        await choose(hass, entry, "Di 01.12. 08:00–09:00 (Arbeit)")


# -- label variants and review follow-ups ------------------------------------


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


async def test_a_session_past_midnight_is_labelled_with_its_start_day(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    await call(
        hass,
        "add_session",
        date="2026-12-14",
        start="22:00:00",
        end="01:00:00",
        end_date="2026-12-15",
        kind="work",
        note="",
    )

    assert shown(hass, entry).attributes["options"] == [
        "Mo 14.12. 22:00–01:00 (Arbeit)"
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
    from ._store_data import file_of

    # Sun 25 Oct 2026: 03:00 CEST becomes 02:00 CET. 01:30 CEST (23:30Z) to
    # 02:30 CET (01:30Z) is two hours of real time.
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
    from ._store_data import file_of

    # 02:10-02:40 happens twice on Sun 25 Oct 2026: first in CEST (00:10Z-00:40Z),
    # then in CET (01:10Z-01:40Z).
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


async def test_add_session_can_end_on_the_next_day(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-08 10:00")

    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="21:30:00",
        end="00:30:00",
        end_date="2026-12-08",
        kind="einsatz",
        note="",
    )

    [s] = stored(hass_storage)
    assert s["start"] == "2026-12-07T20:30:00+00:00"
    assert s["end"] == "2026-12-07T23:30:00+00:00"


async def test_session_services_answer_with_the_label_of_the_session(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-15 12:00")
    sid = await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    await add(hass, "2026-12-09", "20:00:00", "21:15:00", "einsatz")

    edited = await call(hass, "edit_session", session_id=sid, end="2026-12-15T10:30:00")
    assert edited == {"session": "Di 15.12. 08:00–10:30 (Arbeit)"}

    await choose(hass, entry, "Mi 09.12. 20:00–21:15 (Einsatz)")
    changed = await call(hass, "edit_einsatz", no_credit=True)
    assert changed == {"session": "Mi 09.12. 20:00–21:15 (Einsatz)"}

    deleted = await call(hass, "delete_session", session_id=sid)
    assert deleted == {"session": "Di 15.12. 08:00–10:30 (Arbeit)"}
