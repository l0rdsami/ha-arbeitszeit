import pytest

from ._helpers import call, setup
from ._store_data import stored
from .test_cards import send
from .test_panel import non_admin_client, ok_week

NOW = "2026-12-11 16:00"
MON, TUE, WED, THU, FRI = (f"2026-12-{d:02d}" for d in (7, 8, 9, 10, 11))
LAST_THU, LAST_FRI = "2026-12-03", "2026-12-04"


async def work(hass, day, start="08:00", end="12:00", **more):
    await call(hass, "add_session", date=day, start=start, end=end, **more)


async def book(hass, day, text):
    await call(hass, "set_booking", date=day, hours=text)


def minutes(hass_storage) -> dict[str, int]:
    return {b["date"]: b["minutes"] for b in stored(hass_storage, "bookings")}


async def save(client, *items):
    return await send(client, "arbeitszeit/save_bookings", bookings=list(items))


def item(day, hours, shown=None):
    return {"date": day, "hours": hours, "shown": shown}


async def days_of(hass, hass_ws_client, **extra):
    client = await non_admin_client(hass, hass_ws_client)
    week = await ok_week(client, **extra)
    return {d["date"]: d for d in week["days"]}, week


async def test_a_day_shows_the_recorded_hours_including_credited_calls(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await work(hass, MON, "08:00", "13:00")
    await call(
        hass,
        "add_session",
        date=MON,
        start="14:00",
        end="16:00",
        kind="einsatz",
    )

    days, _ = await days_of(hass, hass_ws_client)

    assert days[MON]["recorded_h"] == pytest.approx(7.0)
    assert days[TUE]["recorded_h"] == pytest.approx(0.0)


async def test_on_a_buerotag_the_recorded_hours_are_the_home_part_only(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await call(hass, "add_absence", start_date=TUE, end_date=TUE, kind="buerotag")
    await call(hass, "set_office_hours", date=TUE, hours="6:00")
    await work(hass, TUE, "18:00", "20:00")
    await call(hass, "add_absence", start_date=WED, end_date=WED, kind="buerotag")
    await work(hass, WED, "18:00", "19:30")

    days, _ = await days_of(hass, hass_ws_client)

    assert days[TUE]["recorded_h"] == pytest.approx(2.0)
    assert days[TUE]["worked_h"] == pytest.approx(8.0)
    assert days[WED]["recorded_h"] == pytest.approx(1.5)


async def test_last_weeks_days_with_work_and_no_booking_are_listed_for_this_week(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await work(hass, LAST_THU, "08:00", "15:00")
    await work(hass, LAST_FRI, "08:00", "11:30")
    await book(hass, LAST_THU, "7:00")

    _, week = await days_of(hass, hass_ws_client)

    assert week["unbooked_before"] == [
        {"date": LAST_FRI, "recorded_h": 3.5, "buerotag": False}
    ]


async def test_no_days_are_listed_when_last_week_is_booked_or_empty(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await work(hass, LAST_THU, "08:00", "15:00")
    await book(hass, LAST_THU, "7:00")

    _, week = await days_of(hass, hass_ws_client)

    assert week["unbooked_before"] == []


async def test_only_the_week_before_the_shown_one_is_listed(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await work(hass, LAST_FRI, "08:00", "11:30")

    _, week = await days_of(hass, hass_ws_client, week_offset=-1)

    assert week["unbooked_before"] == []


async def test_a_buerotag_with_only_office_hours_is_not_listed_as_unbooked(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await call(
        hass, "add_absence", start_date=LAST_FRI, end_date=LAST_FRI, kind="buerotag"
    )
    await call(hass, "set_office_hours", date=LAST_FRI, hours="7:00")

    _, week = await days_of(hass, hass_ws_client)

    assert week["unbooked_before"] == []


async def test_all_days_of_the_form_are_saved_in_one_step(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "7:00"), item(TUE, "6,5"), item(WED, "7.25"))

    assert msg["success"] and msg["result"] == {}
    assert minutes(hass_storage) == {MON: 420, TUE: 390, WED: 435}


async def test_a_value_that_cannot_be_read_saves_nothing_for_any_day(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "7:00"), item(TUE, "viel"))

    assert not msg["success"]
    assert minutes(hass_storage) == {}


async def test_more_than_24_hours_saves_nothing_for_any_day(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "7:00"), item(TUE, "24:01"))

    assert not msg["success"]
    assert minutes(hass_storage) == {}


async def test_an_empty_field_removes_the_booking_and_keeps_the_others(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await book(hass, MON, "7:00")
    await book(hass, TUE, "6:00")
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "", 420), item(WED, "5:00"))

    assert msg["result"] == {}
    assert minutes(hass_storage) == {TUE: 360, WED: 300}


async def test_changing_a_booking_keeps_its_note(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await call(hass, "set_booking", date=MON, hours="7:00", note="Projekt")
    client = await non_admin_client(hass, hass_ws_client)

    await save(client, item(MON, "6:00", 420))

    assert stored(hass_storage, "bookings") == [
        {"date": MON, "minutes": 360, "note": "Projekt"}
    ]


async def test_a_value_changed_elsewhere_meanwhile_stops_the_whole_save(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await book(hass, MON, "7:00")
    await book(hass, TUE, "7:00")
    await book(hass, MON, "7:30")
    client = await non_admin_client(hass, hass_ws_client)
    before = stored(hass_storage, "bookings")

    msg = await save(client, item(MON, "6:00", 420), item(TUE, "6:00", 420))

    assert msg["success"]
    assert msg["result"] == {"conflicts": [{"date": MON, "stored": 450}]}
    assert stored(hass_storage, "bookings") == before


async def test_a_booking_that_appeared_meanwhile_conflicts_with_an_empty_shown_value(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await book(hass, MON, "5:00")
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "7:00", None))

    assert msg["result"] == {"conflicts": [{"date": MON, "stored": 300}]}
    assert minutes(hass_storage) == {MON: 300}


async def test_a_booking_that_vanished_meanwhile_conflicts_too(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "7:00", 420))

    assert msg["result"] == {"conflicts": [{"date": MON, "stored": None}]}
    assert minutes(hass_storage) == {}


async def test_a_second_try_with_the_stored_value_as_shown_goes_through(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await book(hass, MON, "7:30")
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "6:00", 450))

    assert msg["result"] == {}
    assert minutes(hass_storage) == {MON: 360}


async def test_a_listed_day_of_last_week_says_whether_it_was_a_buerotag(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await call(
        hass, "add_absence", start_date=LAST_THU, end_date=LAST_THU, kind="buerotag"
    )
    await work(hass, LAST_THU, "18:00", "19:30")
    await work(hass, LAST_FRI, "08:00", "11:30")

    _, week = await days_of(hass, hass_ws_client)

    assert week["unbooked_before"] == [
        {"date": LAST_THU, "recorded_h": 1.5, "buerotag": True},
        {"date": LAST_FRI, "recorded_h": 3.5, "buerotag": False},
    ]
