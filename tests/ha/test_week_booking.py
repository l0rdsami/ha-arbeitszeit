import pytest
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import async_capture_events

from ._helpers import call, move_to, setup, state
from ._store_data import KEY, file_of, stored
from .test_cards import send
from .test_notifications import ON, phone_of
from .test_panel import non_admin_client, ok_week

NOW = "2026-12-11 16:00"
MON, TUE, WED, THU, FRI = (f"2026-12-{d:02d}" for d in (7, 8, 9, 10, 11))
SUN = "2026-12-13"
LAST_MON, LAST_THU, LAST_FRI = "2026-11-30", "2026-12-03", "2026-12-04"
TAP = "mobile_app_notification_action"


async def work(hass, day, start="08:00", end="12:00", **more):
    await call(hass, "add_session", date=day, start=start, end=end, **more)


async def book(hass, day, text):
    await call(hass, "book_week", date=day, hours=text)


def totals(hass_storage) -> dict[str, int]:
    return {b["date"]: b["minutes"] for b in stored(hass_storage, "bookings")}


async def save(client, *items):
    return await send(client, "arbeitszeit/save_weeks", weeks=list(items))


def item(day, hours, shown=None):
    return {"date": day, "hours": hours, "shown": shown}


def seed(hass_storage, *bookings, start="2026-11-02"):
    hass_storage[KEY] = file_of(
        {
            "balance_base": {"start_date": start, "start_minutes": 0},
            "bookings": [{"date": d, "minutes": m, "note": n} for d, m, n in bookings],
        }
    )


async def booking_of(hass, hass_ws_client, **extra):
    client = await non_admin_client(hass, hass_ws_client)
    return (await ok_week(client, **extra))["booking"]


DAYS = (
    ("2027-01-01", 120, "new year"),
    (TUE, 420, ""),
    (MON, 405, "Projekt"),
    (SUN, 60, "weekend"),
    ("2026-12-28", 450, ""),
    (LAST_FRI, 1440, ""),
    (LAST_THU, 1440, ""),
)
WEEKS = [
    {"date": LAST_MON, "minutes": 2880, "note": ""},
    {"date": MON, "minutes": 885, "note": "Projekt; weekend"},
    {"date": "2026-12-28", "minutes": 570, "note": "new year"},
]


async def test_bookings_per_day_are_added_up_per_week_and_stay_so(
    hass, hass_storage, freezer
):
    seed(hass_storage, *DAYS)
    entry = await setup(hass, freezer, NOW)
    await work(hass, WED)

    assert stored(hass_storage, "bookings") == WEEKS

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await work(hass, THU)

    assert stored(hass_storage, "bookings") == WEEKS


async def test_an_added_up_week_is_compared_with_the_recorded_week(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(hass_storage, (MON, 405, ""), (TUE, 420, ""))
    await setup(hass, freezer, NOW)
    await work(hass, MON, "08:00", "15:00")
    await work(hass, WED, "08:00", "15:00")

    booking = await booking_of(hass, hass_ws_client)

    assert booking["week_start"] == MON
    assert booking["recorded_h"] == pytest.approx(14.0)
    assert booking["booked_h"] == pytest.approx(13.75)


async def test_the_week_to_book_counts_a_buerotag_and_the_weekend_but_no_call(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-13 20:00")
    await work(hass, MON, "08:00", "13:00")
    await work(hass, MON, "14:00", "16:00", kind="einsatz")
    await call(hass, "add_absence", start_date=TUE, end_date=TUE, kind="buerotag")
    await work(hass, TUE, "18:00", "20:00")
    await work(hass, SUN, "10:00", "11:30")

    booking = await booking_of(hass, hass_ws_client)

    assert booking["recorded_h"] == pytest.approx(8.5)
    assert booking["booked_h"] is None


@pytest.mark.parametrize(
    ("booked", "open_"), [(None, True), ("5:00", True), ("7:00", False), ("8", False)]
)
async def test_last_week_is_offered_while_hours_are_open_there(
    hass, hass_ws_client, hass_storage, freezer, booked, open_
):
    seed(hass_storage)
    await setup(hass, freezer, NOW)
    await work(hass, LAST_THU, "08:00", "15:00")
    if booked:
        await book(hass, LAST_THU, booked)

    before = (await booking_of(hass, hass_ws_client))["before"]

    assert (before is not None) is open_
    if open_:
        assert before["week_start"] == LAST_MON
        assert before["recorded_h"] == pytest.approx(7.0)
        assert before["booked_h"] == (5.0 if booked else None)


@pytest.mark.parametrize(
    ("start", "offered"), [(LAST_FRI, True), (MON, False), (THU, False)]
)
async def test_a_week_wholly_before_the_start_date_is_not_offered(
    hass, hass_ws_client, hass_storage, freezer, start, offered
):
    seed(hass_storage, start=start)
    await setup(hass, freezer, NOW)
    await work(hass, LAST_THU, "08:00", "15:00")

    before = (await booking_of(hass, hass_ws_client))["before"]

    assert (before is not None) is offered


async def test_only_the_week_before_the_shown_one_is_offered(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await work(hass, LAST_FRI)

    assert (await booking_of(hass, hass_ws_client, week_offset=-1))["before"] is None


async def test_a_total_is_stored_on_the_monday_and_replaced(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)

    await book(hass, THU, "28:15")
    await book(hass, SUN, "31,5")

    assert stored(hass_storage, "bookings") == [
        {"date": MON, "minutes": 1890, "note": ""}
    ]


async def test_a_week_holds_168_hours_and_no_more(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)

    with pytest.raises(ServiceValidationError) as err:
        await book(hass, MON, "168:01")
    assert err.value.translation_key == "booking_too_long"
    assert stored(hass_storage, "bookings") == []

    await book(hass, MON, "168:00")
    assert totals(hass_storage) == {MON: 10080}


async def test_a_total_is_removed_by_any_date_of_its_week(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await book(hass, MON, "7:00")
    await book(hass, LAST_MON, "8:00")

    await call(hass, "delete_week_booking", date=SUN)

    assert totals(hass_storage) == {LAST_MON: 480}
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_week_booking", date=MON)
    assert err.value.translation_key == "booking_not_found"


async def test_the_services_for_days_are_gone(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)

    assert not hass.services.has_service("arbeitszeit", "set_booking")
    assert not hass.services.has_service("arbeitszeit", "delete_booking")


async def test_both_weeks_of_the_form_are_saved_in_one_step(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "28:15"), item(LAST_MON, "31:40"))

    assert msg["success"] and msg["result"] == {}
    assert totals(hass_storage) == {LAST_MON: 1900, MON: 1695}


@pytest.mark.parametrize("bad", ["viel", "168:01", "-1:00"])
async def test_a_bad_value_saves_neither_week(
    hass, hass_ws_client, hass_storage, freezer, bad
):
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "7:00"), item(LAST_MON, bad))

    assert not msg["success"]
    assert totals(hass_storage) == {}


async def test_an_empty_field_removes_the_total(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await book(hass, MON, "7:00")
    client = await non_admin_client(hass, hass_ws_client)

    msg = await save(client, item(MON, "", 420))

    assert msg["result"] == {}
    assert totals(hass_storage) == {}


async def test_changing_a_total_keeps_the_note_of_the_old_bookings(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(hass_storage, (TUE, 420, "Projekt"))
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    await save(client, item(MON, "6:00", 420))

    assert stored(hass_storage, "bookings") == [
        {"date": MON, "minutes": 360, "note": "Projekt"}
    ]


@pytest.mark.parametrize(
    ("meanwhile", "shown", "found"),
    [("7:30", 420, 450), ("5:00", None, 300), (None, 420, None)],
)
async def test_a_total_changed_meanwhile_stops_the_whole_save(
    hass, hass_ws_client, hass_storage, freezer, meanwhile, shown, found
):
    await setup(hass, freezer, NOW)
    if meanwhile:
        await book(hass, MON, meanwhile)
    client = await non_admin_client(hass, hass_ws_client)
    before = stored(hass_storage, "bookings") if meanwhile else []

    msg = await save(client, item(LAST_MON, "6:00"), item(MON, "6:00", shown))

    assert msg["success"]
    assert msg["result"] == {"conflicts": [{"date": MON, "stored": found}]}
    assert stored(hass_storage, "bookings") == before


async def test_the_total_counts_finished_weeks_and_a_booked_current_week(
    hass, hass_storage, freezer
):
    seed(hass_storage, start="2026-11-23")
    entry = await setup(hass, freezer, NOW)
    await work(hass, LAST_THU, "08:00", "15:00")
    await work(hass, MON, "08:00", "15:00")

    assert state(hass, entry, "booked_diff_week").state == "unknown"
    assert float(state(hass, entry, "booked_diff_total").state) == -7

    await book(hass, LAST_MON, "6:30")
    assert state(hass, entry, "booked_diff_week").state == "unknown"
    assert float(state(hass, entry, "booked_diff_total").state) == -0.5

    await book(hass, MON, "7:15")
    assert float(state(hass, entry, "booked_diff_week").state) == 0.25
    assert float(state(hass, entry, "booked_diff_total").state) == -0.25
    assert "tage_ohne_buchung" not in state(hass, entry, "booked_diff_week").attributes


async def test_the_total_difference_leaves_out_weeks_before_the_start_date(
    hass, hass_storage, freezer
):
    seed(hass_storage, start="2026-12-02")
    entry = await setup(hass, freezer, NOW)

    await book(hass, "2026-11-23", "5:00")
    await book(hass, LAST_MON, "1:00")
    await book(hass, "2026-12-14", "3:00")

    assert float(state(hass, entry, "booked_diff_total").state) == 1.0


async def remind(hass, freezer, hass_storage, last=True):
    seed(hass_storage)
    phone = phone_of(hass)
    await setup(hass, freezer, "2026-12-10 18:00", options=ON)
    await work(hass, MON, "08:00", "15:00")
    await work(hass, TUE, "08:00", "14:00")
    await work(hass, LAST_THU, "08:00", "15:00")
    if last:
        await book(hass, LAST_THU, "3:35")
    else:
        await book(hass, LAST_THU, "7:00")
    phone.clear()
    await move_to(hass, freezer, "2026-12-11 10:00")
    (sent,) = phone
    phone.clear()
    return phone, sent.data


def button(sent, title):
    return next(a for a in sent["data"]["actions"] if a["title"] == title)


async def tap(hass, action, **more):
    hass.bus.async_fire(TAP, {"action": action, **more})
    await hass.async_block_till_done()


async def test_the_reminder_names_the_total_the_days_and_last_week(
    hass, hass_storage, freezer
):
    _, sent = await remind(hass, freezer, hass_storage)

    lines = sent["message"].splitlines()
    assert lines[:3] == [
        "Diese Woche zu buchen: 13:00 h (Stand 10:00)",
        "Mo: Ganztägige Mobilarbeit (7:00 h)",
        "Fr: Anteilige Mobilarbeit 6:00 h (Rest der Woche)",
    ]
    assert lines[3:] == ["Vorwoche: noch 3:25 h"]
    assert [a["title"] for a in sent["data"]["actions"]] == [
        "Woche gebucht",
        "Öffnen",
    ]
    assert button(sent, "Öffnen")["uri"] == "/arbeitszeit?book=1"
    tapped = sent["data"]
    assert (tapped["clickAction"], tapped["url"]) == ("/arbeitszeit?book=1",) * 2


async def test_the_reminder_leaves_last_week_out_when_it_is_booked(
    hass, hass_storage, freezer
):
    _, sent = await remind(hass, freezer, hass_storage, last=False)

    assert "Vorwoche" not in sent["message"]


async def test_week_booked_stores_the_hours_at_the_tap_for_both_weeks(
    hass, hass_storage, freezer
):
    phone, sent = await remind(hass, freezer, hass_storage)
    await work(hass, THU, "08:00", "09:00")
    await work(hass, LAST_FRI, "08:00", "09:00")

    await tap(hass, button(sent, "Woche gebucht")["action"])

    assert totals(hass_storage) == {LAST_MON: 480, MON: 840}
    (cleared,) = phone
    assert cleared.data["message"] == "clear_notification"
    assert cleared.data["data"]["tag"] == sent["data"]["tag"]


async def test_a_message_sent_before_the_update_stores_the_hours_at_the_tap(
    hass, hass_storage, freezer
):
    await remind(hass, freezer, hass_storage)
    await work(hass, THU, "08:00", "09:00")

    await tap(hass, f"ARBEITSZEIT_WEEK_{MON}/600/")

    assert totals(hass_storage)[MON] == 840


async def test_a_booked_week_with_an_open_form_is_reported_without_booking(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{WED} 17:00", options=ON)
    await call(
        hass, "add_session", date=WED, start="08:00", end="09:00", kind="einsatz"
    )
    phone.clear()

    await move_to(hass, freezer, f"{FRI} 10:00")

    (sent,) = phone
    assert sent.data["message"] == "1 Einsatz-Formular offen (Mi 09.12.)"
    assert [a["title"] for a in sent.data["data"]["actions"]] == ["Öffnen"]


async def test_nothing_to_book_and_nothing_open_sends_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{WED} 17:00", options=ON)
    phone.clear()

    await move_to(hass, freezer, f"{FRI} 10:00")

    assert phone == []


async def test_week_booked_leaves_a_booked_last_week_alone(hass, hass_storage, freezer):
    _, sent = await remind(hass, freezer, hass_storage, last=False)
    await book(hass, LAST_MON, "2:00")

    await tap(hass, button(sent, "Woche gebucht")["action"])

    assert totals(hass_storage) == {LAST_MON: 120, MON: 780}


async def test_a_second_tap_changes_and_says_nothing_new(hass, hass_storage, freezer):
    phone, sent = await remind(hass, freezer, hass_storage)
    action = button(sent, "Woche gebucht")["action"]
    await tap(hass, action)
    phone.clear()

    await tap(hass, action)

    assert totals(hass_storage) == {LAST_MON: 420, MON: 780}
    assert [c.data["message"] for c in phone] == ["clear_notification"]


@pytest.mark.parametrize(
    ("day", "text", "said"),
    [
        (MON, "12:00", "Für die Woche ab 07.12. sind inzwischen 12:00 h gebucht."),
        (LAST_MON, "5:00", "Für die Woche ab 30.11. sind inzwischen 5:00 h gebucht."),
        (LAST_MON, None, "Die Buchung der Woche ab 30.11. wurde inzwischen entfernt."),
    ],
)
async def test_a_total_stored_or_changed_meanwhile_is_kept_and_named(
    hass, hass_storage, freezer, day, text, said
):
    phone, sent = await remind(hass, freezer, hass_storage)
    if text:
        await book(hass, day, text)
    else:
        await call(hass, "delete_week_booking", date=day)
    before = totals(hass_storage)

    await tap(hass, button(sent, "Woche gebucht")["action"])

    assert totals(hass_storage) == before
    (answer,) = phone
    assert answer.data["message"] == f"Nicht übernommen: {said}"
    assert answer.data["data"]["tag"] == sent["data"]["tag"]
    assert [a["title"] for a in answer.data["data"]["actions"]] == ["Öffnen"]


async def test_an_empty_reminder_comes_later_that_day_once_there_is_something(
    hass, hass_storage, freezer
):
    seen = async_capture_events(hass, "arbeitszeit_booking_reminder")
    phone = phone_of(hass)
    await setup(hass, freezer, f"{WED} 17:00", options=ON)
    await move_to(hass, freezer, f"{FRI} 10:00")
    assert seen == []
    phone.clear()

    await move_to(hass, freezer, f"{FRI} 12:00")
    await work(hass, FRI, "08:00", "11:00")
    await move_to(hass, freezer, f"{FRI} 13:00")
    await work(hass, FRI, "11:00", "12:00")

    assert len(seen) == 1
    assert [c.data["message"].split(":")[0] for c in phone] == ["Diese Woche zu buchen"]


async def test_a_week_booked_too_high_sends_no_reminder(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{WED} 17:00", options=ON)
    await work(hass, MON)
    await book(hass, MON, "5:00")
    phone.clear()

    await move_to(hass, freezer, f"{FRI} 10:00")

    assert phone == []


async def test_a_late_reminder_waits_until_the_hours_have_an_entry(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{WED} 17:00", options=ON)
    await move_to(hass, freezer, f"{FRI} 10:00")
    await call(hass, "start")
    phone.clear()

    await move_to(hass, freezer, f"{FRI} 10:04")
    assert [c.data["message"] for c in phone if "buchen" in c.data["message"]] == []
    await move_to(hass, freezer, f"{FRI} 10:05")

    (sent,) = [c for c in phone if "buchen" in c.data["message"]]
    assert sent.data["message"].splitlines() == [
        "Diese Woche zu buchen: 0:05 h (Stand 10:05)",
        "Fr: Anteilige Mobilarbeit 0:05 h (Rest der Woche)",
    ]


@pytest.mark.parametrize("meanwhile", [None, "1:00"])
async def test_an_older_reminder_leaves_the_newer_one_alone(
    hass, hass_storage, freezer, meanwhile
):
    phone, old = await remind(hass, freezer, hass_storage)
    await move_to(hass, freezer, "2026-12-16 10:00")
    await work(hass, "2026-12-16", "08:00", "09:00")
    await move_to(hass, freezer, "2026-12-18 10:00")
    assert [c.data["data"]["tag"] for c in phone] == [old["data"]["tag"]]
    phone.clear()
    if meanwhile:
        await book(hass, MON, meanwhile)

    await tap(hass, button(old, "Woche gebucht")["action"])

    assert all(c.data["data"]["tag"] != old["data"]["tag"] for c in phone)
    assert len(phone) == (1 if meanwhile else 0)


async def test_a_damaged_week_action_is_refused(hass, hass_storage, freezer):
    phone, _sent = await remind(hass, freezer, hass_storage)
    before = totals(hass_storage)

    await tap(hass, "ARBEITSZEIT_WEEK_kaputt")

    assert totals(hass_storage) == before
    (refused,) = phone
    assert refused.data["message"].startswith("Nicht übernommen:")


async def test_done_from_an_older_message_only_clears_it(hass, hass_storage, freezer):
    phone, _sent = await remind(hass, freezer, hass_storage)
    before = totals(hass_storage)

    await tap(hass, "ARBEITSZEIT_REMINDER_DONE")

    assert totals(hass_storage) == before
    (cleared,) = phone
    assert cleared.data["message"] == "clear_notification"


async def test_a_reply_for_a_day_from_an_older_message_is_refused(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MON} 17:00", options=ON)
    phone.clear()

    await tap(hass, f"ARBEITSZEIT_BOOKING_{MON}", reply_text="7:30")

    assert stored(hass_storage, "bookings") == []
    (refused,) = phone
    assert "pro Woche" in refused.data["message"]
    assert "actions" not in refused.data["data"]


async def test_the_daily_report_has_no_buttons(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MON} 08:00", options=ON)
    await work_until(hass, freezer)
    phone.clear()

    await move_to(hass, freezer, f"{MON} 16:00")

    (report,) = phone
    assert "actions" not in report.data["data"]


async def work_until(hass, freezer):
    await move_to(hass, freezer, f"{MON} 15:00")
    await work(hass, MON, "08:00", "14:00")


async def test_the_event_carries_the_total_to_book(hass, hass_storage, freezer):
    seen = async_capture_events(hass, "arbeitszeit_booking_reminder")
    await remind(hass, freezer, hass_storage)

    (event,) = seen
    assert event.data["week"] == "2026-W50"
    assert event.data["week_start"] == MON
    assert event.data["recorded_h"] == pytest.approx(13.0)
    assert event.data["booked_h"] is None
    assert event.data["before"]["week_start"] == LAST_MON
    assert event.data["before"]["booked_h"] == pytest.approx(3.5833, abs=1e-3)
    assert [d["datum"] for d in event.data["days"]] == [MON, TUE]
