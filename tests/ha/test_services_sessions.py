import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from ._helpers import DOMAIN, call, hours, move_to, nothing_stored, setup, state
from ._store_data import KEY, file_of, stored
from .test_notifications import ON, phone_of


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


@pytest.mark.parametrize(
    ("end", "refused"),
    [("2026-12-07T12:01:00", True), ("2026-12-07T12:00:00", False)],
)
async def test_a_stop_after_now_is_refused_and_the_session_keeps_running(
    hass, hass_storage, freezer, end, refused
):
    entry = await setup(hass, freezer, "2026-12-07 12:00")
    await call(hass, "start", start_time="2026-12-07T08:00:00")

    if refused:
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "stop", end_time=end)
        assert err.value.translation_key == "in_future"
        assert state(hass, entry, "status").state == "arbeitet"
        assert stored(hass_storage)[0]["end"] is None
        with pytest.raises(ServiceValidationError) as err:
            await call(
                hass, "add_session", date="2026-12-08", start="08:00:00", end="09:00:00"
            )
        assert err.value.translation_key == "in_future"
    else:
        await call(hass, "stop", end_time=end)
        assert hours(hass, entry, "today") == pytest.approx(4.0)


@pytest.mark.parametrize(
    ("end", "key"),
    [
        ("2026-12-08T01:00:00", None),
        ("2026-12-09T01:00:00", "credit_day_too_long"),
        ("2026-12-07T21:00:00", "credit_day_not_applicable"),
    ],
)
async def test_a_credit_day_needs_a_call_over_one_or_two_calendar_days(
    hass, hass_storage, freezer, end, key
):
    await setup(hass, freezer, "2026-12-09 10:00")
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="19:00:00",
        kind="einsatz",
    )
    sid = created["session_id"]
    await call(
        hass, "edit_session", session_id=sid, start="2026-12-07T20:00:00", end=end
    )
    before = stored(hass_storage)

    if key is None:
        await call(hass, "edit_einsatz", session_id=sid, credit_next_day=True)
        assert stored(hass_storage)[0]["credit_next_day"] is True
    else:
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, "edit_einsatz", session_id=sid, credit_next_day=True)
        assert err.value.translation_key == key
        assert stored(hass_storage) == before


async def _call_with_credit(hass, freezer) -> tuple[object, str]:
    entry = await setup(hass, freezer, "2026-12-07 21:00")
    await call(hass, "add_session", date="2026-12-07", start="08:00:00", end="14:30:00")
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="20:00:00",
        kind="einsatz",
    )
    session_id = created["session_id"]
    await call(
        hass, "edit_einsatz", session_id=session_id, employer_credit_hours="1:00"
    )
    return entry, session_id


async def test_clear_employer_credit_restores_the_rule(hass, hass_storage, freezer):
    entry, session_id = await _call_with_credit(hass, freezer)
    assert hours(hass, entry, "today") == pytest.approx(7.5)

    await call(hass, "edit_einsatz", session_id=session_id, clear_employer_credit=True)

    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert stored(hass_storage)[1]["employer_credit_minutes"] is None


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        (
            {"clear_employer_credit": True, "employer_credit_hours": "0:30"},
            "employer_credit_conflict",
        ),
        ({"clear_employer_credit": False}, "nothing_to_change"),
    ],
)
async def test_a_contradicting_or_empty_credit_edit_is_refused(
    hass, hass_storage, freezer, extra, key
):
    entry, session_id = await _call_with_credit(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=session_id, **extra)

    assert err.value.translation_key == key
    assert hours(hass, entry, "today") == pytest.approx(7.5)


async def test_the_session_select_is_gone_and_its_registry_entry_goes_at_the_next_start(
    hass, hass_storage, freezer
):
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "select", DOMAIN, f"{entry.entry_id}_session", config_entry=entry
    )
    assert registry.async_get(old.entity_id)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get(old.entity_id) is None
    assert hass.states.async_entity_ids("select") == []


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("edit_session", {"note": "x"}),
        ("delete_session", {}),
        ("edit_einsatz", {"no_credit": True}),
    ],
)
async def test_the_session_services_need_a_session_id(
    hass, hass_storage, freezer, service, data
):
    await setup(hass, freezer, "2026-12-15 12:00")
    await add(hass, "2026-12-15", "08:00:00", "10:00:00")
    before = [dict(s) for s in stored(hass_storage)]

    with pytest.raises(vol.Invalid):
        await call(hass, service, **data)

    assert stored(hass_storage) == before


async def two_sessions(hass, freezer, options=None):
    await setup(hass, freezer, "2026-12-09 14:00", options=options)
    ids = []
    for start, end in (("08:00:00", "10:00:00"), ("11:00:00", "12:00:00")):
        added = await add(hass, "2026-12-09", start, end, note="alt")
        ids.append(added["session_id"])
    return ids


@pytest.mark.parametrize(
    ("which", "edit", "left", "message"),
    [
        (
            0,
            {
                "start": "2026-12-09 08:30:00",
                "end": "2026-12-09 10:45:00",
                "note": "neu",
            },
            [("07:30", "09:45", "neu"), ("10:00", "11:00", "alt")],
            "Geändert: Mi 09.12. 08:30–10:45 (Arbeit)",
        ),
        (
            0,
            {"end": "2026-12-09 11:00:00"},
            [("07:00", "10:00", "alt"), ("10:00", "11:00", "alt")],
            "Geändert: Mi 09.12. 08:00–11:00 (Arbeit)",
        ),
        (
            1,
            None,
            [("07:00", "09:00", "alt")],
            "Gelöscht: Mi 09.12. 11:00–12:00 (Arbeit)",
        ),
    ],
)
async def test_edit_and_delete_act_on_the_named_session_and_send_the_receipt(
    hass, hass_storage, freezer, which, edit, left, message
):
    ids = await two_sessions(hass, freezer, ON)
    phone = phone_of(hass)

    if edit is None:
        await call(hass, "delete_session", session_id=ids[which], receipt=True)
    else:
        await call(hass, "edit_session", session_id=ids[which], receipt=True, **edit)

    rows = sorted(stored(hass_storage), key=lambda s: s["start"])
    assert [(s["start"][11:16], s["end"][11:16], s["note"]) for s in rows] == left
    assert [c.data["message"] for c in phone] == [message]


async def test_a_plain_edit_or_delete_sends_no_receipt(hass, hass_storage, freezer):
    first, second = await two_sessions(hass, freezer, ON)
    phone = phone_of(hass)

    await call(hass, "edit_session", session_id=first, note="neu")
    await call(hass, "delete_session", session_id=second)
    await hass.async_block_till_done()

    assert phone == []


def _work(sid: str, start: str, end: str) -> dict:
    return {
        "id": sid,
        "kind": "work",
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


async def test_equal_labels_in_the_fall_back_hour_get_the_zone_name(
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
    await setup(hass, freezer, "2026-10-26 10:00")

    first = await call(hass, "delete_session", session_id="cest")
    second = await call(hass, "delete_session", session_id="cet")

    assert first == {"session": "So 25.10. 02:10–02:40 (Arbeit, CEST)"}
    assert second == {"session": "So 25.10. 02:10–02:40 (Arbeit)"}


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        (
            [{"credit_next_day": True, "employer_credit_hours": "0:45"}],
            (True, False, 45),
        ),
        ([{"no_credit": True}], (None, True, None)),
        (
            [
                {"credit_next_day": True, "no_credit": True},
                {"employer_credit_hours": "1:00"},
            ],
            (True, True, 60),
        ),
        (
            [
                {"no_credit": True, "employer_credit_hours": "0:45"},
                {"no_credit": False, "clear_employer_credit": True},
            ],
            (None, False, None),
        ),
    ],
)
async def test_edit_einsatz_changes_only_what_it_is_given(
    hass, hass_storage, freezer, steps, expected
):
    await setup(hass, freezer, "2026-12-08 10:00", options=ON)
    created = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="21:30:00",
        end="23:00:00",
        kind="einsatz",
        note="",
    )
    phone = phone_of(hass)

    for fields in steps:
        await call(
            hass,
            "edit_einsatz",
            session_id=created["session_id"],
            receipt=True,
            **fields,
        )

    [s] = stored(hass_storage)
    got = (s.get("credit_next_day"), s["no_credit"], s.get("employer_credit_minutes"))
    assert got == expected
    assert {c.data["message"] for c in phone} == {
        "Einsatz geändert: Mo 07.12. 21:30–23:00 (Einsatz)"
    }


async def test_edit_einsatz_refuses_a_work_session(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-08 10:00")
    added = await add(hass, "2026-12-07", "08:00:00", "10:00:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id=added["session_id"], no_credit=True)

    assert err.value.translation_key == "not_einsatz"
