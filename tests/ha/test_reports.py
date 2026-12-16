import asyncio
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.arbeitszeit.runtime import Runtime
from custom_components.arbeitszeit.store import ArbeitszeitStore

from ._export import parsed
from ._helpers import call, local, move_to, setup
from ._store_data import KEY, file_of, populated, stored
from .test_options_flow import open_step, submit

SCRIPT = "script.test_notify_people"
ON = {"notify_script": SCRIPT}
TAP = "mobile_app_notification_action"
MONDAY = "2026-12-07"


def phone_of(hass) -> list:
    return async_mock_service(hass, "script", "test_notify_people")


def reports(hass) -> list:
    return async_capture_events(hass, "arbeitszeit_report")


def reminders(hass) -> list:
    return async_capture_events(hass, "arbeitszeit_booking_reminder")


def seed(hass_storage, **data) -> None:
    hass_storage[KEY] = file_of(data)


def base_from(day: str) -> dict:
    return {"balance_base": {"start_date": day, "start_minutes": 0}}


async def work(hass, freezer, day: str, start: str, end: str) -> None:
    await call(
        hass,
        "add_session",
        date=day,
        start=f"{start}:00",
        end=f"{end}:00",
        kind="work",
    )


async def run_day(hass, freezer, start: str, stop: str, day: str = MONDAY) -> None:
    await move_to(hass, freezer, f"{day} {start}")
    await call(hass, "start")
    await move_to(hass, freezer, f"{day} {stop}")
    await call(hass, "stop")


async def reply(hass, action: str, text: str) -> None:
    hass.bus.async_fire(TAP, {"action": action, "reply_text": text})
    await hass.async_block_till_done()


async def restart_at(hass, freezer, entry, moment: str) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.move_to(local(moment))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def move_utc(hass, freezer, moment: str) -> None:
    at = datetime.fromisoformat(moment).replace(tzinfo=UTC)
    freezer.move_to(at)
    async_fire_time_changed(hass, at)
    await hass.async_block_till_done()


def booking_actions(message_call) -> list[str]:
    actions = message_call.data["data"].get("actions", [])
    return [
        a["action"] for a in actions if a["action"].startswith("ARBEITSZEIT_BOOKING_")
    ]


async def test_a_stop_before_16_00_gives_the_report_at_16_00(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "15:10")

    await move_to(hass, freezer, f"{MONDAY} 15:59")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 16:00")

    (report,) = seen
    assert report.data["type"] == "daily"
    assert report.data["date"] == MONDAY


async def test_a_stop_after_16_00_gives_the_report_30_minutes_later(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "17:20")

    await move_to(hass, freezer, f"{MONDAY} 17:49")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 17:50")

    assert len(seen) == 1


async def test_a_session_still_running_at_16_00_delays_the_report(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00")
    await move_to(hass, freezer, f"{MONDAY} 08:00")
    await call(hass, "start")

    await move_to(hass, freezer, f"{MONDAY} 16:00")
    await move_to(hass, freezer, f"{MONDAY} 17:00")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 18:00")
    await call(hass, "stop")
    await move_to(hass, freezer, f"{MONDAY} 18:29")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 18:30")

    assert len(seen) == 1


async def test_resuming_within_the_30_minutes_restarts_the_wait(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "16:10")
    await move_to(hass, freezer, f"{MONDAY} 16:30")
    await call(hass, "start")
    await move_to(hass, freezer, f"{MONDAY} 17:00")
    await call(hass, "stop")

    await move_to(hass, freezer, f"{MONDAY} 17:29")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 17:30")

    assert len(seen) == 1


async def test_a_running_call_out_delays_the_report_like_a_session(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(
        hass_storage,
        sessions=[
            {
                "id": "e1",
                "kind": "einsatz",
                "start": "2026-12-07T14:30:00+00:00",
                "end": None,
                "confirmed": True,
            }
        ],
    )
    await setup(hass, freezer, f"{MONDAY} 15:45")
    await work(hass, freezer, MONDAY, "08:00", "14:00")

    await move_to(hass, freezer, f"{MONDAY} 16:40")
    assert seen == []
    await call(hass, "edit_session", session_id="e1", end=f"{MONDAY} 16:40:00")

    await move_to(hass, freezer, f"{MONDAY} 17:09")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 17:10")

    assert len(seen) == 1


async def test_no_report_on_a_free_day_with_nothing_worked(hass, hass_storage, freezer):
    seen = reports(hass)
    phone = phone_of(hass)
    await setup(hass, freezer, "2026-12-12 09:00", options=ON)

    await move_to(hass, freezer, "2026-12-12 12:00")
    await move_to(hass, freezer, "2026-12-12 18:00")

    assert seen == []
    assert phone == []


async def test_work_on_a_free_day_is_reported(hass, hass_storage, freezer):
    seen = reports(hass)
    await setup(hass, freezer, "2026-12-12 09:00")
    await run_day(hass, freezer, "09:00", "11:00", "2026-12-12")

    await move_to(hass, freezer, "2026-12-12 16:00")

    (report,) = seen
    assert report.data["tracked_h"] == pytest.approx(2.0)
    assert report.data["target_h"] == pytest.approx(0.0)


async def test_credited_call_out_time_counts_as_worked_on_a_free_day(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, "2026-12-12 09:00")
    made = await call(
        hass,
        "add_session",
        date="2026-12-12",
        start="08:00:00",
        end="09:00:00",
        kind="einsatz",
    )
    await call(
        hass,
        "edit_einsatz",
        session_id=made["session_id"],
        employer_credit_hours="1",
    )

    await move_to(hass, freezer, "2026-12-12 16:00")

    (report,) = seen
    assert report.data["tracked_h"] == pytest.approx(1.0)


async def test_the_report_names_the_hours_the_difference_and_the_balance(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)
    await call(hass, "adjust_balance", hours="3:28", reason="test")
    await run_day(hass, freezer, "08:00", "15:12")

    await move_to(hass, freezer, f"{MONDAY} 16:00")

    (report,) = seen
    assert report.data["tracked_h"] == pytest.approx(7.2)
    assert report.data["target_h"] == pytest.approx(7.0)
    assert report.data["delta_h"] == pytest.approx(0.2)
    assert report.data["balance_h"] == pytest.approx(3 + 40 / 60, abs=1e-3)
    message = phone[-1].data["message"]
    assert "7:12" in message
    assert "+0:12" in message
    assert "+3:40" in message


async def test_the_report_is_pushed_through_the_script_with_a_reply_action(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)
    await run_day(hass, freezer, "08:00", "15:00")
    phone.clear()

    await move_to(hass, freezer, f"{MONDAY} 16:00")

    (sent,) = phone
    assert booking_actions(sent) == [f"ARBEITSZEIT_BOOKING_{MONDAY}"]


async def test_events_fire_without_a_script_and_nothing_is_pushed(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "15:00")

    await move_to(hass, freezer, f"{MONDAY} 16:00")

    assert len(seen) == 1
    assert phone == []


async def test_the_switch_turns_the_pushes_off_but_not_the_events(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    phone = phone_of(hass)
    await setup(
        hass, freezer, f"{MONDAY} 08:00", options={**ON, "notifications": False}
    )
    await run_day(hass, freezer, "08:00", "15:00")

    await move_to(hass, freezer, f"{MONDAY} 16:00")

    assert len(seen) == 1
    assert phone == []


async def test_the_report_comes_once_per_day(hass, hass_storage, freezer):
    seen = reports(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "15:00")

    for at in ("16:00", "16:01", "17:00", "21:00"):
        await move_to(hass, freezer, f"{MONDAY} {at}")

    assert len(seen) == 1


async def test_a_report_due_after_midnight_belongs_to_the_day_of_the_session(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 14:00", options=ON)
    await call(hass, "start")
    await move_to(hass, freezer, f"{MONDAY} 23:30")
    await move_to(hass, freezer, "2026-12-08 00:10")
    await call(hass, "stop")

    await move_to(hass, freezer, "2026-12-08 00:39")
    assert seen == []
    await move_to(hass, freezer, "2026-12-08 00:40")

    (report,) = seen
    assert report.data["date"] == MONDAY
    assert booking_actions(phone[-1]) == [f"ARBEITSZEIT_BOOKING_{MONDAY}"]


async def test_the_30_minutes_are_real_time_across_the_end_of_summer_time(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, "2026-10-25 02:50")
    await call(
        hass,
        "add_session",
        date="2026-10-24",
        start="22:00:00",
        end="02:40:00",
        end_date="2026-10-25",
        kind="work",
    )

    await move_utc(hass, freezer, "2026-10-25T01:05:00")
    assert seen == []
    await move_utc(hass, freezer, "2026-10-25T01:15:00")

    (report,) = seen
    assert report.data["date"] == "2026-10-24"


async def test_a_report_missed_while_ha_was_down_is_sent_on_the_same_day(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    entry = await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "15:10")

    await restart_at(hass, freezer, entry, f"{MONDAY} 21:00")

    assert len(seen) == 1
    assert seen[0].data["date"] == MONDAY


async def test_a_report_missed_over_the_day_is_skipped(hass, hass_storage, freezer):
    seen = reports(hass)
    entry = await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "15:10")

    await restart_at(hass, freezer, entry, "2026-12-08 07:00")
    await run_day(hass, freezer, "08:00", "15:00", "2026-12-08")
    await move_to(hass, freezer, "2026-12-08 16:00")

    assert [e.data["date"] for e in seen] == ["2026-12-08"]


async def test_a_sent_report_is_not_sent_again_after_a_restart(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    entry = await setup(hass, freezer, f"{MONDAY} 08:00")
    await run_day(hass, freezer, "08:00", "15:10")
    await move_to(hass, freezer, f"{MONDAY} 16:00")
    assert len(seen) == 1

    await restart_at(hass, freezer, entry, f"{MONDAY} 16:30")
    await move_to(hass, freezer, f"{MONDAY} 18:00")

    assert len(seen) == 1


async def test_updating_sends_no_report_for_past_days_or_months(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    gone = reminders(hass)
    phone = phone_of(hass)
    data = populated()
    data["sessions"][1]["start"] = "2026-12-01T08:00:00+00:00"
    data["sessions"][1]["end"] = "2026-12-01T08:30:00+00:00"
    hass_storage[KEY] = file_of(data)

    await setup(hass, freezer, "2026-12-01 11:00", options=ON)
    await move_to(hass, freezer, "2026-12-01 11:30")
    await move_to(hass, freezer, "2026-12-01 16:00")

    assert [e.data["date"] for e in seen if e.data["type"] == "daily"] == ["2026-12-01"]
    assert [e for e in seen if e.data["type"] == "monthly"] == []
    assert gone == []
    assert not any("November" in c.data["message"] for c in phone)


async def test_the_reply_books_the_hours_for_the_day_of_the_report(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)

    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", "7,5")

    assert stored(hass_storage, "bookings") == [
        {"date": MONDAY, "minutes": 450, "note": ""}
    ]


async def test_a_reply_after_midnight_books_the_day_of_the_report_not_today(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await setup(hass, freezer, "2026-12-08 00:20", options=ON)

    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", "7:30")

    assert [b["date"] for b in stored(hass_storage, "bookings")] == [MONDAY]


async def test_an_unparseable_reply_stores_nothing_and_offers_the_reply_again(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)
    phone.clear()

    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", "viel")

    assert stored(hass_storage, "bookings") == []
    (error,) = phone
    assert booking_actions(error) == [f"ARBEITSZEIT_BOOKING_{MONDAY}"]


async def test_a_good_reply_after_a_bad_one_is_stored(hass, hass_storage, freezer):
    phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)

    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", "viel")
    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", "7.25")

    assert [b["minutes"] for b in stored(hass_storage, "bookings")] == [435]


FRIDAY = "2026-12-11"


async def test_a_normal_week_reminds_on_friday_at_10_00(hass, hass_storage, freezer):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-10 09:00")

    await move_to(hass, freezer, "2026-12-10 10:00")
    assert seen == []
    await move_to(hass, freezer, f"{FRIDAY} 09:59")
    assert seen == []
    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert len(seen) == 1


async def test_a_holiday_on_friday_moves_it_to_thursday(hass, hass_storage, freezer):
    seen = reminders(hass)
    seed(
        hass_storage,
        holidays={"2026": {"Testtag": {"datum": FRIDAY, "hinweis": ""}}},
    )
    await setup(hass, freezer, "2026-12-09 09:00")

    await move_to(hass, freezer, "2026-12-10 10:00")

    assert len(seen) == 1


async def test_thursday_and_friday_off_moves_it_to_wednesday(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-07 09:00")
    await call(
        hass, "add_absence", start_date="2026-12-10", end_date=FRIDAY, kind="urlaub"
    )

    await move_to(hass, freezer, "2026-12-09 09:59")
    assert seen == []
    await move_to(hass, freezer, "2026-12-09 10:00")

    assert len(seen) == 1


async def test_a_four_day_schedule_reminds_on_thursday(hass, hass_storage, freezer):
    seen = reminders(hass)
    seed(
        hass_storage,
        schedules=[
            {"valid_from": "2000-01-01", "minutes": [525, 525, 525, 525, 0, 0, 0]}
        ],
    )
    await setup(hass, freezer, "2026-12-09 09:00")

    await move_to(hass, freezer, "2026-12-10 10:00")

    assert len(seen) == 1


async def test_a_day_off_entered_too_late_falls_back_to_friday(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-09 09:00")
    await move_to(hass, freezer, "2026-12-09 10:00")
    await move_to(hass, freezer, "2026-12-10 14:00")
    await call(
        hass, "add_absence", start_date="2026-12-10", end_date=FRIDAY, kind="urlaub"
    )
    assert seen == []

    await move_to(hass, freezer, f"{FRIDAY} 09:59")
    assert seen == []
    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert len(seen) == 1


async def test_a_friday_off_entered_on_friday_morning_still_reminds_that_morning(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-10 09:00")
    await move_to(hass, freezer, "2026-12-10 10:00")
    await move_to(hass, freezer, f"{FRIDAY} 07:00")
    await call(hass, "add_absence", start_date=FRIDAY, end_date=FRIDAY, kind="urlaub")
    assert seen == []

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert len(seen) == 1


async def test_a_week_without_working_days_has_no_reminder(hass, hass_storage, freezer):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-07 09:00")
    await call(hass, "add_absence", start_date=MONDAY, end_date=FRIDAY, kind="urlaub")

    for day in ("08", "09", "10", "11", "12", "13"):
        await move_to(hass, freezer, f"2026-12-{day} 12:00")

    assert seen == []


async def test_the_reminder_comes_once_a_week_also_across_a_restart(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    entry = await setup(hass, freezer, "2026-12-10 09:00")
    await move_to(hass, freezer, f"{FRIDAY} 10:00")
    assert len(seen) == 1

    await restart_at(hass, freezer, entry, f"{FRIDAY} 11:00")
    await move_to(hass, freezer, f"{FRIDAY} 15:00")
    await move_to(hass, freezer, "2026-12-12 10:00")

    assert len(seen) == 1


async def test_a_reminder_missed_while_ha_was_down_is_sent_on_the_same_day(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    entry = await setup(hass, freezer, "2026-12-10 09:00")

    await restart_at(hass, freezer, entry, f"{FRIDAY} 14:00")

    assert len(seen) == 1


async def test_a_reminder_missed_over_the_day_is_skipped(hass, hass_storage, freezer):
    seen = reminders(hass)
    entry = await setup(hass, freezer, "2026-12-10 09:00")

    await restart_at(hass, freezer, entry, "2026-12-12 09:00")
    assert seen == []
    await move_to(hass, freezer, "2026-12-18 10:00")

    assert len(seen) == 1


async def test_the_reminder_lists_the_days_and_the_week_summary(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    phone = phone_of(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-10 09:00", options=ON)
    await work(hass, freezer, MONDAY, "08:00", "15:00")
    await work(hass, freezer, "2026-12-08", "08:00", "14:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="urlaub",
    )
    await work(hass, freezer, "2026-12-10", "08:00", "09:00")
    await call(hass, "set_booking", date=MONDAY, hours="6:30")
    phone.clear()

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    data = reminder.data
    assert data["week"] == "2026-W50"
    days = {d["datum"]: d for d in data["days"]}
    assert days[MONDAY]["erfasst_h"] == pytest.approx(7.0)
    assert days[MONDAY]["gebucht_h"] == pytest.approx(6.5)
    assert days["2026-12-08"]["gebucht_h"] is None
    assert days["2026-12-08"]["buerotag"] is False
    assert "2026-12-09" not in days
    assert data["week_h"] == pytest.approx(14.0)
    assert data["week_target_h"] == pytest.approx(28.0)
    assert data["balance_h"] == pytest.approx(-1.0 - 6.0 + 0.0)
    assert data["booked_diff_h"] == pytest.approx(-0.5)
    assert data["days_without_booking"] == 3
    (pushed,) = phone
    assert "✓" in pushed.data["message"]
    assert "-0:30" in pushed.data["message"].replace("\N{MINUS SIGN}", "-")


async def test_an_office_day_is_marked_in_the_reminder(hass, hass_storage, freezer):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-10 09:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="buerotag",
    )
    await work(hass, freezer, "2026-12-09", "09:00", "13:00")

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    day = next(d for d in reminder.data["days"] if d["datum"] == "2026-12-09")
    assert day["buerotag"] is True
    assert day["erfasst_h"] == pytest.approx(4.0)


async def test_the_reminder_is_done_with_a_tap_and_opens_the_panel(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, "2026-12-10 09:00", options=ON)
    await move_to(hass, freezer, f"{FRIDAY} 10:00")
    (sent,) = phone
    actions = sent.data["data"]["actions"]
    done = next(a for a in actions if "uri" not in a)
    opens = next(a for a in actions if "uri" in a)
    assert opens["uri"] == "/arbeitszeit"
    phone.clear()

    hass.bus.async_fire(TAP, {"action": done["action"]})
    await hass.async_block_till_done()

    (cleared,) = phone
    assert cleared.data["message"] == "clear_notification"
    assert cleared.data["data"]["tag"] == sent.data["data"]["tag"]


async def test_the_monthly_report_comes_on_the_1st_at_10_00(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    phone = phone_of(hass)
    seed(hass_storage, **base_from("2026-11-01"))
    await setup(hass, freezer, "2026-11-30 15:30", options=ON)
    await work(hass, freezer, "2026-11-30", "08:00", "15:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-11-23",
        end_date="2026-11-24",
        kind="urlaub",
    )
    await move_to(hass, freezer, "2026-11-30 20:00")
    seen.clear()
    phone.clear()

    await move_to(hass, freezer, "2026-12-01 09:59")
    monthly = [e for e in seen if e.data["type"] == "monthly"]
    assert monthly == []
    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    assert report.data["month"] == "2026-11"
    assert report.data["tracked_h"] == pytest.approx(7.0)
    assert report.data["target_h"] == pytest.approx(7.0 * 19)
    assert report.data["absences"] == {"urlaub": 2}
    assert any("November" in c.data["message"] for c in phone)

    await move_to(hass, freezer, "2026-12-01 14:00")
    await move_to(hass, freezer, "2026-12-02 10:00")
    assert len([e for e in seen if e.data["type"] == "monthly"]) == 1


async def test_the_monthly_report_in_january_is_for_december(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, "2026-12-31 09:00")
    await move_to(hass, freezer, "2027-01-01 10:00")

    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    assert report.data["month"] == "2026-12"


async def test_a_monthly_report_missed_while_ha_was_down_is_sent_on_the_same_day(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    entry = await setup(hass, freezer, "2026-11-30 20:00")

    await restart_at(hass, freezer, entry, "2026-12-01 15:00")
    await restart_at(hass, freezer, entry, "2026-12-01 16:00")

    assert len([e for e in seen if e.data["type"] == "monthly"]) == 1


async def test_a_monthly_report_missed_over_the_day_is_skipped(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    entry = await setup(hass, freezer, "2026-11-30 20:00")

    await restart_at(hass, freezer, entry, "2026-12-02 08:00")

    assert [e for e in seen if e.data["type"] == "monthly"] == []


async def test_the_times_are_options_under_behaviour_and_default_to_16_00_and_10_00(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    gone = reminders(hass)
    entry = await setup(hass, freezer, "2026-12-10 09:30")
    result = await open_step(hass, entry, "behaviour")
    assert result["type"] is FlowResultType.FORM
    keys = {str(k): k for k in result["data_schema"].schema}
    assert keys["daily_report_time"].default() == "16:00:00"
    assert keys["reminder_time"].default() == "10:00:00"

    result = await submit(
        hass,
        result,
        {"daily_report_time": "18:00:00", "reminder_time": "08:30:00"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await work(hass, freezer, "2026-12-10", "08:00", "09:00")

    await move_to(hass, freezer, "2026-12-10 16:00")
    assert seen == []
    await move_to(hass, freezer, "2026-12-10 18:00")
    assert len(seen) == 1
    await move_to(hass, freezer, f"{FRIDAY} 08:29")
    assert gone == []
    await move_to(hass, freezer, f"{FRIDAY} 08:30")
    assert len(gone) == 1


async def test_a_running_call_out_that_is_not_confirmed_holds_the_report_too(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(
        hass_storage,
        sessions=[
            {
                "id": "e1",
                "kind": "einsatz",
                "start": "2026-12-07T14:55:00+00:00",
                "end": None,
                "confirmed": False,
            }
        ],
    )
    await setup(hass, freezer, f"{MONDAY} 15:45")
    await work(hass, freezer, MONDAY, "08:00", "14:00")

    await move_to(hass, freezer, f"{MONDAY} 16:30")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 17:00")
    await call(hass, "edit_session", session_id="e1", end=f"{MONDAY} 17:00:00")
    await move_to(hass, freezer, f"{MONDAY} 17:29")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 17:30")

    assert len(seen) == 1


async def test_the_monthly_balance_is_the_one_at_the_end_of_the_month(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(
        hass_storage,
        **base_from("2026-11-30"),
        adjustments=[
            {"id": "j1", "date": "2026-12-01", "minutes": 120, "reason": "test"}
        ],
    )
    await setup(hass, freezer, "2026-11-30 20:00")

    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    assert report.data["balance_h"] == pytest.approx(-7.0)


async def test_a_session_across_midnight_counts_to_the_month_only_up_to_midnight(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(hass_storage, **base_from("2026-11-30"))
    await setup(hass, freezer, "2026-12-01 01:30")
    await call(
        hass,
        "add_session",
        date="2026-11-30",
        start="22:00:00",
        end="01:00:00",
        end_date="2026-12-01",
        kind="work",
    )

    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    assert report.data["balance_h"] == pytest.approx(2.0 - 7.0)


async def test_the_monthly_report_has_its_own_notification_tag(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seed(hass_storage, **base_from("2026-11-30"))
    await setup(hass, freezer, "2026-11-30 20:00", options=ON)
    await move_to(hass, freezer, "2026-12-01 10:00")
    await work(hass, freezer, "2026-12-01", "08:00", "09:00")
    await move_to(hass, freezer, "2026-12-01 16:00")

    tags = [c.data["data"]["tag"] for c in phone if "Saldo" in c.data["message"]]

    assert len(tags) >= 2
    assert tags[-1] != tags[-2]


async def test_a_credited_call_out_on_a_day_with_no_target_has_a_row(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-11 09:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="urlaub",
    )
    made = await call(
        hass,
        "add_session",
        date="2026-12-09",
        start="08:00:00",
        end="09:00:00",
        kind="einsatz",
    )
    await call(
        hass,
        "edit_einsatz",
        session_id=made["session_id"],
        employer_credit_hours="1",
    )

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    day = next(d for d in reminder.data["days"] if d["datum"] == "2026-12-09")
    assert day["erfasst_h"] == pytest.approx(1.0)


async def test_work_on_a_day_with_no_target_is_a_day_without_a_booking(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-11 09:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-10",
        kind="urlaub",
    )
    await work(hass, freezer, "2026-12-10", "08:00", "10:00")
    made = await call(
        hass,
        "add_session",
        date="2026-12-09",
        start="08:00:00",
        end="09:00:00",
        kind="einsatz",
    )
    await call(
        hass,
        "edit_einsatz",
        session_id=made["session_id"],
        employer_credit_hours="1",
    )
    for day in (MONDAY, "2026-12-08"):
        await call(hass, "set_booking", date=day, hours="7")

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    assert reminder.data["days_without_booking"] == 2


async def test_booked_office_days_and_a_booked_running_day_are_ticked(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    phone = phone_of(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-11 09:00", options=ON)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="buerotag",
    )
    await work(hass, freezer, "2026-12-09", "09:00", "13:00")
    await call(hass, "set_booking", date="2026-12-09", hours="4")
    await move_to(hass, freezer, f"{FRIDAY} 09:30")
    await call(hass, "start")
    await call(hass, "set_booking", date=FRIDAY, hours="5")
    phone.clear()

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert len(seen) == 1
    message = phone[-1].data["message"]
    assert "läuft" in message
    assert message.count("\N{CHECK MARK}") == 2


MONDAY_WORK = {
    "id": "w1",
    "kind": "work",
    "start": "2026-12-07T07:00:00+00:00",
    "end": "2026-12-07T11:00:00+00:00",
}


async def test_nothing_is_sent_or_recorded_while_ha_is_still_starting(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(hass_storage, sessions=[MONDAY_WORK])
    hass.set_state(CoreState.starting)
    await setup(hass, freezer, f"{MONDAY} 17:00")

    assert seen == []
    assert hass_storage[KEY]["data"].get("reports") is None

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert len(seen) == 1


async def test_a_reload_in_a_running_ha_still_reports(hass, hass_storage, freezer):
    seen = reports(hass)
    seed(hass_storage, sessions=[MONDAY_WORK])
    entry = await setup(hass, freezer, f"{MONDAY} 15:00")
    assert seen == []

    await restart_at(hass, freezer, entry, f"{MONDAY} 17:00")

    assert len(seen) == 1


async def test_an_unconfirmed_call_left_open_holds_only_the_report_of_its_own_day(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(
        hass_storage,
        sessions=[
            MONDAY_WORK,
            {
                "id": "e1",
                "kind": "einsatz",
                "start": "2026-12-06T10:00:00+00:00",
                "end": None,
                "confirmed": False,
            },
        ],
    )
    await setup(hass, freezer, f"{MONDAY} 15:45")

    await move_to(hass, freezer, f"{MONDAY} 16:00")

    assert [e.data["date"] for e in seen] == [MONDAY]


async def test_a_call_that_ended_unconfirmed_still_starts_the_30_minutes(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(
        hass_storage,
        sessions=[
            MONDAY_WORK,
            {
                "id": "e1",
                "kind": "einsatz",
                "start": "2026-12-07T13:00:00+00:00",
                "end": "2026-12-07T16:00:00+00:00",
                "confirmed": False,
            },
        ],
    )
    await setup(hass, freezer, f"{MONDAY} 17:01")
    assert seen == []

    await move_to(hass, freezer, f"{MONDAY} 17:29")
    assert seen == []
    await move_to(hass, freezer, f"{MONDAY} 17:30")

    (report,) = seen
    assert report.data["tracked_h"] == pytest.approx(4.0)


async def test_the_daily_balance_is_the_one_at_the_end_of_the_reported_day(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, f"{MONDAY} 14:00")
    await call(hass, "start")
    await move_to(hass, freezer, "2026-12-08 00:10")
    await call(hass, "stop")
    await call(hass, "adjust_balance", hours="2", reason="test", date="2026-12-08")

    await move_to(hass, freezer, "2026-12-08 00:40")

    (report,) = seen
    assert report.data["date"] == MONDAY
    assert report.data["balance_h"] == pytest.approx(3.0)


async def test_a_week_of_flex_days_has_no_reminder(hass, hass_storage, freezer):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-07 09:00")
    await call(hass, "add_absence", start_date=MONDAY, end_date=FRIDAY, kind="gleittag")

    for day in ("08", "09", "10", "11", "12"):
        await move_to(hass, freezer, f"2026-12-{day} 12:00")

    assert seen == []


async def test_a_flex_friday_moves_the_reminder_to_thursday(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-09 09:00")
    await call(hass, "add_absence", start_date=FRIDAY, end_date=FRIDAY, kind="gleittag")

    await move_to(hass, freezer, "2026-12-10 10:00")

    assert len(seen) == 1


async def test_an_unused_flex_day_has_no_report_no_row_and_no_missing_booking(
    hass, hass_storage, freezer
):
    daily = reports(hass)
    seen = reminders(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-09 09:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="gleittag",
    )
    for day in (MONDAY, "2026-12-08", "2026-12-10"):
        await call(hass, "set_booking", date=day, hours="7")

    await move_to(hass, freezer, "2026-12-09 17:00")
    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert [e.data["date"] for e in daily if e.data["date"] == "2026-12-09"] == []
    (reminder,) = seen
    assert "2026-12-09" not in [d["datum"] for d in reminder.data["days"]]
    assert reminder.data["days_without_booking"] == 1


async def test_a_flex_day_with_work_is_reported_like_a_worked_day_off(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    await setup(hass, freezer, "2026-12-09 09:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="gleittag",
    )
    await run_day(hass, freezer, "09:00", "11:00", "2026-12-09")

    await move_to(hass, freezer, "2026-12-09 16:00")

    assert len(seen) == 1


@pytest.mark.parametrize("text", ["25", "30:00", "9999999999999"])
async def test_more_than_24_hours_are_refused_before_saving(
    hass, hass_storage, freezer, text
):
    phone = phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)
    phone.clear()

    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", text)

    assert stored(hass_storage, "bookings") == []
    (error,) = phone
    assert "07.12." in error.data["message"]
    assert booking_actions(error) == [f"ARBEITSZEIT_BOOKING_{MONDAY}"]
    with pytest.raises(ServiceValidationError):
        await call(hass, "set_booking", date=MONDAY, hours=text)


async def test_exactly_24_hours_can_be_booked(hass, hass_storage, freezer):
    phone_of(hass)
    await setup(hass, freezer, f"{MONDAY} 08:00", options=ON)

    await reply(hass, f"ARBEITSZEIT_BOOKING_{MONDAY}", "24:00")

    assert [b["minutes"] for b in stored(hass_storage, "bookings")] == [1440]


async def test_the_monthly_report_counts_only_from_the_balance_start(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(hass_storage, **base_from("2026-11-13"))
    await setup(hass, freezer, "2026-11-30 20:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-11-09",
        end_date="2026-11-09",
        kind="urlaub",
    )

    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    assert report.data["target_h"] == pytest.approx(84.0)
    assert report.data["delta_h"] == pytest.approx(-84.0)
    assert report.data["balance_h"] == pytest.approx(-84.0)
    assert report.data["absences"] == {}


FIRST_OF_MONTH_WORK = {
    "id": "w1",
    "kind": "work",
    "start": "2026-12-01T07:00:00+00:00",
    "end": "2026-12-01T14:00:00+00:00",
}


async def test_a_reload_while_the_first_start_is_saving_leaves_one_reporter(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(hass_storage, sessions=[FIRST_OF_MONTH_WORK])
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(local("2026-12-01 17:00"))
    entry = MockConfigEntry(domain="arbeitszeit", title="Arbeitszeit")
    entry.add_to_hass(hass)
    gate = asyncio.Event()
    original = Runtime.set_reports

    async def gated(self, reports):
        await gate.wait()
        await original(self, reports)

    with patch.object(Runtime, "set_reports", gated):
        assert await hass.config_entries.async_setup(entry.entry_id)
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        gate.set()
        await hass.async_block_till_done()

    assert [e.data["type"] for e in seen] == ["daily"]


async def test_a_failed_first_save_neither_stops_the_reports_nor_sends_last_month(
    hass, hass_storage, freezer
):
    seen = reports(hass)
    seed(
        hass_storage,
        sessions=[FIRST_OF_MONTH_WORK],
        schedules=[{"valid_from": "2000-01-01", "minutes": [420] * 5 + [0, 0]}],
        **base_from("2026-11-01"),
    )
    with patch.object(ArbeitszeitStore, "async_save", side_effect=OSError("disk")):
        await setup(hass, freezer, "2026-12-01 17:00")
    assert seen == []

    await move_to(hass, freezer, "2026-12-01 17:01")

    assert [e.data["type"] for e in seen] == ["daily"]


def monthly_events(seen) -> list:
    return [e for e in seen if e.data["type"] == "monthly"]


async def last_month_with_work(hass, hass_storage, freezer):
    seen = reports(hass)
    phone = phone_of(hass)
    seed(hass_storage, **base_from("2026-11-01"))
    await setup(hass, freezer, "2026-11-30 15:30", options=ON)
    await work(hass, freezer, "2026-11-30", "08:00", "15:00")
    await move_to(hass, freezer, "2026-11-30 20:00")
    seen.clear()
    phone.clear()
    return seen, phone


async def test_the_monthly_report_writes_last_months_file_and_names_it_in_the_event(
    hass, hass_storage, freezer, media
):
    seen, _ = await last_month_with_work(hass, hass_storage, freezer)

    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = monthly_events(seen)
    name = "arbeitszeit_2026-11-01_2026-11-30.csv"
    assert report.data["csv_path"] == str(media / "arbeitszeit" / name)
    rows = parsed(report.data["csv_path"])
    assert len(rows) == 31
    assert rows[-1][:9] == [
        "30.11.2026",
        "Mo",
        "",
        "08:00",
        "15:00",
        "0,00",
        "7,00",
        "7,00",
        "0,00",
    ]


async def test_the_monthly_notification_has_an_action_that_opens_the_panel(
    hass, hass_storage, freezer, media
):
    _, phone = await last_month_with_work(hass, hass_storage, freezer)

    await move_to(hass, freezer, "2026-12-01 10:00")

    (message,) = [c for c in phone if "November" in c.data["message"]]
    actions = message.data["data"]["actions"]
    assert any(a["action"] == "URI" and a["uri"] == "/arbeitszeit" for a in actions)


async def test_a_failing_write_still_sends_the_monthly_report_once_without_a_path(
    hass, hass_storage, freezer, tmp_path, caplog
):
    blocker = tmp_path / "blocked"
    blocker.write_text("")
    hass.config.media_dirs = {"local": str(blocker)}
    seen, phone = await last_month_with_work(hass, hass_storage, freezer)

    await move_to(hass, freezer, "2026-12-01 10:00")
    await move_to(hass, freezer, "2026-12-01 14:00")
    await move_to(hass, freezer, "2026-12-02 10:00")

    (report,) = monthly_events(seen)
    assert "csv_path" not in report.data
    assert len([c for c in phone if "November" in c.data["message"]]) == 1
    assert "CSV" in caplog.text
    assert stored(hass_storage, "reports")["monthly"] == "2026-11"


async def test_a_month_before_the_balance_start_sends_the_report_without_a_file(
    hass, hass_storage, freezer, media
):
    seen = reports(hass)
    seed(hass_storage, **base_from("2026-12-01"))
    await setup(hass, freezer, "2026-11-30 20:00")

    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = monthly_events(seen)
    assert "csv_path" not in report.data
    assert list(media.iterdir()) == []


async def test_the_monthly_report_is_not_marked_sent_before_its_file_is_written(
    hass, hass_storage, freezer, media
):
    seen, _ = await last_month_with_work(hass, hass_storage, freezer)
    gate = asyncio.Event()
    real = Runtime.export

    async def slow(self, period, **bounds):
        await gate.wait()
        return await real(self, period, **bounds)

    with patch.object(Runtime, "export", slow):
        freezer.move_to(local("2026-12-01 10:00"))
        async_fire_time_changed(hass, local("2026-12-01 10:00"))
        for _ in range(10):
            await asyncio.sleep(0)
        assert monthly_events(seen) == []
        assert not (hass_storage[KEY]["data"].get("reports") or {}).get("monthly")
        gate.set()
        await hass.async_block_till_done()

    (report,) = monthly_events(seen)
    assert report.data["csv_path"].endswith("arbeitszeit_2026-11-01_2026-11-30.csv")
    assert stored(hass_storage, "reports")["monthly"] == "2026-11"


async def test_a_reload_during_the_csv_write_sends_one_report_and_keeps_new_data(
    hass, hass_storage, freezer, media
):
    seen, phone = await last_month_with_work(hass, hass_storage, freezer)
    entry = hass.config_entries.async_entries("arbeitszeit")[0]
    gate = asyncio.Event()
    real = Runtime.export
    calls = []

    async def held_once(self, period, **bounds):
        calls.append(period)
        if len(calls) == 1:
            await gate.wait()
        return await real(self, period, **bounds)

    real_wait = asyncio.wait

    async def unload_wait_expires(fs, **kw):
        if kw.get("timeout") == 10:
            return set(), set(fs)
        return await real_wait(fs, **kw)

    async def spin():
        for _ in range(20):
            await asyncio.sleep(0)

    with (
        patch.object(Runtime, "export", held_once),
        patch("asyncio.wait", unload_wait_expires),
    ):
        freezer.move_to(local("2026-12-01 10:00"))
        async_fire_time_changed(hass, local("2026-12-01 10:00"))
        await spin()
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await spin()
        await call(hass, "set_booking", date="2026-11-30", hours="7")
        gate.set()
        await spin()
        await hass.async_block_till_done()

    assert len(monthly_events(seen)) == 1
    assert len([c for c in phone if "November" in c.data["message"]]) == 1
    assert stored(hass_storage, "bookings") == [
        {"date": "2026-11-30", "minutes": 420, "note": ""}
    ]
    assert stored(hass_storage, "reports")["monthly"] == "2026-11"
