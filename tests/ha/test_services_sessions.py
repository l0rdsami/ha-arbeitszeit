"""PR 4: manual work sessions through services, switch and button (IMPL §7.1/§7.2).

All times Berlin wall time (winter: UTC+1). Expected values are hand-calculated.
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.translation import async_get_translations

from ._helpers import call, hours, move_to, nothing_stored, setup, state

KEY = "arbeitszeit.data"


def stored(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["sessions"]


async def test_add_session_is_stored_as_utc_and_counted(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 14:00")

    result = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
        note="synthetic",
    )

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


async def test_overlapping_session_is_refused_and_nothing_is_stored(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 14:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_session",
            date="2026-12-07",
            start="11:30:00",
            end="13:00:00",
            kind="work",
        )

    assert err.value.translation_key == "session_overlap"
    assert len(stored(hass_storage)) == 1
    assert hours(hass, entry, "today") == pytest.approx(4.0)


async def test_session_touching_another_is_allowed(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 14:00")
    for start, end in (("08:00:00", "12:00:00"), ("12:00:00", "13:30:00")):
        await call(
            hass, "add_session", date="2026-12-07", start=start, end=end, kind="work"
        )
    assert hours(hass, entry, "today") == pytest.approx(5.5)


@pytest.mark.parametrize("end", ["08:00:00", "07:30:00"])
async def test_end_not_after_start_is_refused(hass, hass_storage, freezer, end):
    await setup(hass, freezer, "2026-12-07 14:00")

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_session",
            date="2026-12-07",
            start="08:00:00",
            end=end,
            kind="work",
        )

    assert err.value.translation_key == "end_before_start"
    nothing_stored(hass_storage)


async def test_error_text_is_german(hass, hass_storage, freezer):
    # str(ServiceValidationError) is English by design; the UI translates the key
    await setup(hass, freezer, "2026-12-07 14:00", language="de")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "add_session",
            date="2026-12-07",
            start="09:00:00",
            end="10:00:00",
            kind="work",
        )

    assert err.value.translation_domain == "arbeitszeit"
    texts = await async_get_translations(hass, "de", "exceptions", ["arbeitszeit"])
    message = texts[
        f"component.arbeitszeit.exceptions.{err.value.translation_key}.message"
    ]
    assert "überschneidet" in message


async def test_start_and_stop_with_the_clock(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:12")

    started = await call(hass, "start")
    assert state(hass, entry, "status").state == "arbeitet"
    [open_session] = stored(hass_storage)
    assert started["session_id"] == open_session["id"]
    assert open_session["start"] == "2026-12-07T07:12:00+00:00"
    assert open_session["end"] is None

    await move_to(hass, freezer, "2026-12-07 12:30")
    await call(hass, "stop")

    [closed] = stored(hass_storage)
    assert closed["end"] == "2026-12-07T11:30:00+00:00"
    assert state(hass, entry, "status").state == "inaktiv"
    assert hours(hass, entry, "today") == pytest.approx(4.3)  # 4:18


async def test_start_with_an_explicit_time_and_stop_with_an_explicit_time(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")

    await call(hass, "start", start_time="2026-12-07 08:00:00")
    await call(hass, "stop", end_time="2026-12-07 15:00:00")

    [session] = stored(hass_storage)
    assert (session["start"], session["end"]) == (
        "2026-12-07T07:00:00+00:00",
        "2026-12-07T14:00:00+00:00",
    )
    assert hours(hass, entry, "today") == pytest.approx(7.0)


async def test_open_session_counts_up_to_now_and_ticks_every_minute(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    await call(hass, "start")
    assert hours(hass, entry, "today") == pytest.approx(0.0)

    await move_to(hass, freezer, "2026-12-07 09:30")

    assert hours(hass, entry, "today") == pytest.approx(1.5)


async def test_second_start_while_open_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer)
    await call(hass, "start")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "start")

    assert err.value.translation_key == "session_already_open"
    assert len(stored(hass_storage)) == 1


async def test_start_inside_an_existing_session_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "start", start_time="2026-12-07 11:00:00")

    assert err.value.translation_key == "session_overlap"


async def test_stop_without_open_session_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "stop")

    assert err.value.translation_key == "no_open_session"
    nothing_stored(hass_storage)


async def test_stop_before_the_start_is_refused_and_keeps_the_session_open(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 10:00")
    await call(hass, "start")

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "stop", end_time="2026-12-07 09:00:00")

    assert err.value.translation_key == "end_before_start"
    assert stored(hass_storage)[0]["end"] is None
    assert state(hass, entry, "status").state == "arbeitet"


async def test_discard_current_removes_the_open_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    await call(hass, "start")
    await move_to(hass, freezer, "2026-12-07 09:00")

    await call(hass, "discard_current")

    assert stored(hass_storage) == []
    assert state(hass, entry, "status").state == "inaktiv"
    assert hours(hass, entry, "today") == pytest.approx(0.0)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "discard_current")
    assert err.value.translation_key == "no_open_session"


async def test_edit_session_changes_times_note_and_marks_it_edited(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 14:00")
    added = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )

    await call(
        hass,
        "edit_session",
        session_id=added["session_id"],
        end="2026-12-07 13:30:00",
        note="corrected",
    )

    [session] = stored(hass_storage)
    assert session["start"] == "2026-12-07T07:00:00+00:00"
    assert session["end"] == "2026-12-07T12:30:00+00:00"
    assert (session["note"], session["source"]) == ("corrected", "edited")
    assert hours(hass, entry, "today") == pytest.approx(5.5)


async def test_edit_session_can_cross_midnight(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-08 12:00")
    added = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="22:00:00",
        end="23:00:00",
        kind="work",
    )

    await call(
        hass, "edit_session", session_id=added["session_id"], end="2026-12-08 02:00:00"
    )

    # 22:00-02:00 = 2:00 on Monday and 2:00 on Tuesday (today)
    assert hours(hass, entry, "today") == pytest.approx(2.0)
    assert hours(hass, entry, "week") == pytest.approx(4.0)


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


async def test_edit_into_an_overlap_is_refused_and_nothing_changes(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:00")
    first = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="10:00:00",
        kind="work",
    )
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="12:00:00",
        end="14:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "edit_session",
            session_id=first["session_id"],
            end="2026-12-07 12:30:00",
        )

    assert err.value.translation_key == "session_overlap"
    assert stored(hass_storage)[0]["end"] == "2026-12-07T09:00:00+00:00"
    assert hours(hass, entry, "today") == pytest.approx(4.0)


async def test_edit_with_end_before_start_is_refused(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 16:00")
    added = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="10:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await call(
            hass,
            "edit_session",
            session_id=added["session_id"],
            end="2026-12-07 07:00:00",
        )

    assert err.value.translation_key == "end_before_start"


async def test_edit_and_delete_of_an_unknown_session_are_refused(
    hass, hass_storage, freezer
):
    await setup(hass, freezer)

    for service in ("edit_session", "delete_session"):
        with pytest.raises(ServiceValidationError) as err:
            await call(hass, service, session_id="does-not-exist")
        assert err.value.translation_key == "session_not_found"
    nothing_stored(hass_storage)


async def test_delete_session_removes_it_from_the_totals(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 14:00")
    added = await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="12:00:00",
        kind="work",
    )

    await call(hass, "delete_session", session_id=added["session_id"])

    assert stored(hass_storage) == []
    assert hours(hass, entry, "today") == pytest.approx(0.0)


async def test_switch_on_and_off_creates_a_session_with_the_clock_times(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:12")
    assert state(hass, entry, "tracking", "switch").state == "off"

    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": state(hass, entry, "tracking", "switch").entity_id},
        blocking=True,
    )
    assert state(hass, entry, "tracking", "switch").state == "on"
    assert stored(hass_storage)[0]["start"] == "2026-12-07T07:12:00+00:00"

    await move_to(hass, freezer, "2026-12-07 12:30")
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": state(hass, entry, "tracking", "switch").entity_id},
        blocking=True,
    )

    assert state(hass, entry, "tracking", "switch").state == "off"
    assert stored(hass_storage)[0]["end"] == "2026-12-07T11:30:00+00:00"
    assert hours(hass, entry, "today") == pytest.approx(4.3)


async def test_switch_follows_a_session_started_by_service(hass, hass_storage, freezer):
    entry = await setup(hass, freezer)

    await call(hass, "start")

    assert state(hass, entry, "tracking", "switch").state == "on"


async def test_button_stops_the_open_session_and_is_harmless_without_one(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    button = state(hass, entry, "stop_now", "button").entity_id

    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )
    nothing_stored(hass_storage)

    await call(hass, "start")
    await move_to(hass, freezer, "2026-12-07 10:00")
    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )

    assert stored(hass_storage)[0]["end"] == "2026-12-07T09:00:00+00:00"
    assert state(hass, entry, "tracking", "switch").state == "off"
    assert hours(hass, entry, "today") == pytest.approx(2.0)


async def test_session_over_midnight_counts_on_both_days(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 23:30")
    await call(hass, "start", start_time="2026-12-07 23:00:00")

    assert hours(hass, entry, "today") == pytest.approx(0.5)

    await move_to(hass, freezer, "2026-12-08 00:30")

    # 23:00-00:30: 1:00 on Monday, 0:30 on Tuesday (today)
    assert hours(hass, entry, "today") == pytest.approx(0.5)
    assert hours(hass, entry, "week") == pytest.approx(1.5)


async def test_dst_end_night_counts_real_elapsed_time(hass, hass_storage, freezer):
    # 25 Oct 2026: clocks go back 03:00 -> 02:00, so 01:30-03:30 local is 3 h
    entry = await setup(hass, freezer, "2026-10-25 12:00")

    await call(
        hass,
        "add_session",
        date="2026-10-25",
        start="01:30:00",
        end="03:30:00",
        kind="work",
    )

    assert hours(hass, entry, "today") == pytest.approx(3.0)
