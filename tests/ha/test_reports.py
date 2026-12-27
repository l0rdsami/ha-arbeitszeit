import asyncio
from unittest.mock import patch

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from custom_components.arbeitszeit.runtime import Runtime
from custom_components.arbeitszeit.store import ArbeitszeitStore

from ._helpers import call, local, move_to, setup, state
from ._store_data import KEY, file_of
from .test_notifications import ON, phone_of
from .test_options_flow import open_step, submit

MONDAY = "2026-12-07"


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


async def restart_at(hass, freezer, entry, moment: str) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.move_to(local(moment))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


FRIDAY = "2026-12-11"


async def monday_work(hass):
    await call(hass, "add_session", date=MONDAY, start="08:00", end="09:00")


async def test_a_normal_week_reminds_on_friday_at_10_00(hass, hass_storage, freezer):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-10 09:00")
    await monday_work(hass)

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
    await monday_work(hass)

    await move_to(hass, freezer, "2026-12-10 10:00")

    assert len(seen) == 1


async def test_thursday_and_friday_off_moves_it_to_wednesday(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-07 09:00")
    await monday_work(hass)
    await call(
        hass, "add_absence", start_date="2026-12-10", end_date=FRIDAY, kind="urlaub"
    )

    await move_to(hass, freezer, "2026-12-09 09:59")
    assert seen == []
    await move_to(hass, freezer, "2026-12-09 10:00")

    assert len(seen) == 1


async def test_a_four_day_schedule_reminds_on_friday_too(hass, hass_storage, freezer):
    seen = reminders(hass)
    seed(
        hass_storage,
        schedules=[
            {"valid_from": "2000-01-01", "minutes": [525, 525, 525, 525, 0, 0, 0]}
        ],
    )
    await setup(hass, freezer, "2026-12-09 09:00")
    await monday_work(hass)

    await move_to(hass, freezer, "2026-12-10 10:00")
    assert seen == []
    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert len(seen) == 1


async def test_a_day_off_entered_too_late_falls_back_to_friday(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    await setup(hass, freezer, "2026-12-09 09:00")
    await monday_work(hass)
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
    await monday_work(hass)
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
    await monday_work(hass)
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
    await monday_work(hass)

    await restart_at(hass, freezer, entry, f"{FRIDAY} 14:00")

    assert len(seen) == 1


async def test_a_reminder_missed_over_the_day_is_skipped(hass, hass_storage, freezer):
    seen = reminders(hass)
    entry = await setup(hass, freezer, "2026-12-10 09:00")
    await monday_work(hass)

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
    await call(hass, "book_week", date=MONDAY, hours="6:30")
    phone.clear()

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    data = reminder.data
    assert data["week"] == "2026-W50"
    days = {d["datum"]: d for d in data["days"]}
    assert days[MONDAY]["erfasst_h"] == pytest.approx(7.0)
    assert days["2026-12-08"]["buerotag"] is False
    assert "2026-12-09" not in days
    assert data["week_h"] == pytest.approx(14.0)
    assert data["week_target_h"] == pytest.approx(28.0)
    assert data["recorded_h"] == pytest.approx(14.0)
    assert data["booked_h"] == pytest.approx(6.5)
    (pushed,) = phone
    assert pushed.data["message"].startswith("Diese Woche zu buchen: 14:00 h")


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


async def test_a_credited_call_out_is_never_in_the_hours_to_book(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-11 09:00")
    await monday_work(hass)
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
    assert [d["datum"] for d in reminder.data["days"]] == [MONDAY]
    assert reminder.data["recorded_h"] == 1.0


async def test_work_on_a_day_with_no_target_is_in_the_total_to_book(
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
    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    assert reminder.data["recorded_h"] == pytest.approx(2.0)


MONDAY_WORK = {
    "id": "w1",
    "kind": "work",
    "start": "2026-12-07T07:00:00+00:00",
    "end": "2026-12-07T11:00:00+00:00",
}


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
    await monday_work(hass)
    await call(hass, "add_absence", start_date=FRIDAY, end_date=FRIDAY, kind="gleittag")

    await move_to(hass, freezer, "2026-12-10 10:00")

    assert len(seen) == 1


async def test_the_reminder_time_is_an_option_and_defaults_to_10_00(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    entry = await setup(hass, freezer, "2026-12-10 09:30")
    result = await open_step(hass, entry, "behaviour")
    keys = {str(k): k for k in result["data_schema"].schema}
    assert keys["reminder_time"].default() == "10:00:00"

    result = await submit(hass, result, {"reminder_time": "08:30:00"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await monday_work(hass)

    await move_to(hass, freezer, f"{FRIDAY} 08:29")
    assert seen == []
    await move_to(hass, freezer, f"{FRIDAY} 08:30")
    assert len(seen) == 1


@pytest.mark.parametrize("options", [{}, {**ON, "notifications": False}])
async def test_without_messages_the_reminder_event_still_fires(
    hass, hass_storage, freezer, options
):
    seen = reminders(hass)
    phone = phone_of(hass)
    await setup(hass, freezer, "2026-12-10 09:00", options=options)
    await monday_work(hass)

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    assert len(seen) == 1
    assert phone == []


async def test_nothing_is_sent_or_recorded_while_ha_is_still_starting(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, sessions=[MONDAY_WORK])
    hass.set_state(CoreState.starting)
    await setup(hass, freezer, f"{FRIDAY} 11:00")

    assert seen == []
    assert hass_storage[KEY]["data"].get("reports") is None

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()

    assert len(seen) == 1


async def test_an_unused_flex_day_has_no_row_in_the_reminder(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, **base_from(MONDAY))
    await setup(hass, freezer, "2026-12-09 09:00")
    await monday_work(hass)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="gleittag",
    )

    await move_to(hass, freezer, f"{FRIDAY} 10:00")

    (reminder,) = seen
    assert [d["datum"] for d in reminder.data["days"]] == [MONDAY]


async def test_a_reload_while_the_first_reminder_is_saving_sends_one(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, sessions=[MONDAY_WORK])
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(local(f"{FRIDAY} 11:00"))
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

    assert len(seen) == 1


async def test_a_reminder_that_could_not_be_saved_is_sent_later(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(hass_storage, sessions=[MONDAY_WORK])
    with patch.object(ArbeitszeitStore, "async_save", side_effect=OSError("disk")):
        await setup(hass, freezer, f"{FRIDAY} 11:00")
    assert seen == []

    await move_to(hass, freezer, f"{FRIDAY} 11:01")

    assert len(seen) == 1


async def test_nothing_is_sent_at_16_00_or_on_the_first_of_the_month(
    hass, hass_storage, freezer, media
):
    phone = phone_of(hass)
    seed(hass_storage, **base_from("2026-11-01"))
    await setup(
        hass,
        freezer,
        "2026-11-30 07:00",
        options={**ON, "daily_report_time": "16:00:00"},
    )
    await work(hass, freezer, "2026-11-30", "08:00", "15:00")
    old = async_capture_events(hass, "arbeitszeit_report")

    for moment in ("2026-11-30 16:00", "2026-12-01 10:00", "2026-12-01 16:00"):
        await move_to(hass, freezer, moment)

    assert (phone, old, list(media.iterdir())) == ([], [], [])


async def test_a_reminder_sent_by_an_older_version_is_not_sent_again(
    hass, hass_storage, freezer
):
    seen = reminders(hass)
    seed(
        hass_storage,
        sessions=[MONDAY_WORK],
        reports={"daily": "2026-12-10", "monthly": "2026-11", "reminder": "2026-W50"},
    )
    await setup(hass, freezer, f"{FRIDAY} 11:00")
    assert seen == []

    await monday_work_next(hass, freezer)

    assert len(seen) == 1


async def monday_work_next(hass, freezer) -> None:
    await move_to(hass, freezer, "2026-12-18 09:00")
    await work(hass, freezer, "2026-12-14", "08:00", "09:00")
    await move_to(hass, freezer, "2026-12-18 10:00")


async def test_a_session_across_midnight_counts_to_the_month_only_from_midnight(
    hass, hass_storage, freezer
):
    seed(hass_storage, **base_from("2026-11-30"))
    entry = await setup(hass, freezer, "2026-12-01 01:30")
    await call(
        hass,
        "add_session",
        date="2026-11-30",
        start="22:00:00",
        end="01:00:00",
        end_date="2026-12-01",
        kind="work",
    )

    assert float(state(hass, entry, "month").state) == pytest.approx(1.0)


async def test_the_month_counts_only_from_the_start_date(hass, hass_storage, freezer):
    seed(hass_storage, **base_from("2026-11-13"))
    entry = await setup(hass, freezer, "2026-11-30 20:00")
    for day in ("2026-11-09", "2026-11-16"):
        await call(hass, "add_absence", start_date=day, end_date=day, kind="urlaub")
    await work(hass, freezer, "2026-11-10", "08:00", "15:00")
    await work(hass, freezer, "2026-11-17", "08:00", "10:00")

    month = state(hass, entry, "month")
    assert float(month.state) == pytest.approx(2.0)
    assert month.attributes["abwesenheiten"] == {"urlaub": 1}
