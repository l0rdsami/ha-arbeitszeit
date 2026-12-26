import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from ._helpers import DOMAIN, call, entity_id, local, move_to, setup, state
from ._store_data import KEY, file_of, stored
from .test_cards import send
from .test_notifications import ON, phone_of, v
from .test_panel import non_admin_client, ok_week

TAP = "mobile_app_notification_action"
NOW = "2026-12-21 08:00"


def session(sid, start, end, kind="work"):
    return {
        "id": sid,
        "kind": kind,
        "start": f"{start}:00+00:00",
        "end": f"{end}:00+00:00",
        "source": "manual",
        "note": "kept note",
        "breaks": [
            {
                "id": f"b-{sid}",
                "start": f"{start}:00+00:00",
                "end": f"{start}:00+00:00",
                "status": "kept",
            }
        ],
        "confirmed": True,
        "no_credit": False,
        "employer_credit_minutes": None,
        "credit_next_day": None,
    }


def absence(day, kind, **more):
    return {
        "id": f"a-{day}",
        "date": day,
        "kind": kind,
        "source": "manual",
        "note": "",
        **more,
    }


def old_data():
    return {
        "sessions": [
            session("s1", "2026-12-07T07:00", "2026-12-07T15:00"),
            session("s2", "2026-12-14T07:00", "2026-12-14T09:00"),
        ],
        "absences": [
            absence("2026-12-08", "buerotag", office_minutes=390),
            absence("2026-12-15", "urlaub"),
        ],
        "bookings": [{"date": "2026-12-07", "minutes": 275, "note": "n"}],
        "adjustments": [
            {"id": "j1", "date": "2026-12-08", "minutes": 90, "reason": "carry"}
        ],
        "balance_base": {"start_date": "2026-12-07", "start_minutes": 150},
        "snapshot": {
            "zone": {
                "day": "2026-12-08",
                "seconds": 7200,
                "since": None,
                "marked_day": "2026-12-08",
                "seen_at": None,
                "ask_day": "2026-12-08",
                "left_on": "2026-12-08",
                "unseen": True,
            },
            "timers": {"office_ask": "2026-12-08T11:00:00+00:00"},
        },
    }


async def test_old_data_keeps_every_recorded_fact_through_a_save(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(old_data())
    await setup(hass, freezer, NOW)

    await call(hass, "book_week", date="2026-12-14", hours="2:00")

    old = old_data()
    assert stored(hass_storage, "sessions") == [
        {k: v for k, v in s.items() if k != "credit_next_day"}
        | {"form_handed_in": None}
        for s in old["sessions"]
    ]
    assert stored(hass_storage, "absences") == [
        absence("2026-12-08", "buerotag"),
        absence("2026-12-15", "urlaub"),
    ]
    assert stored(hass_storage, "bookings") == [
        {"date": "2026-12-07", "minutes": 275, "note": "n"},
        {"date": "2026-12-14", "minutes": 120, "note": ""},
    ]
    assert stored(hass_storage, "balance_base") == {"start_date": "2026-12-07"}
    assert "adjustments" not in hass_storage[KEY]["data"]
    assert "office_ask" not in stored(hass_storage, "snapshot")["timers"]


async def test_the_removed_saldo_sensors_leave_no_entities(hass, freezer):
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(local(NOW))
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key in ("balance", "balance_incl_today"):
        registry.async_get_or_create(
            "sensor", DOMAIN, f"{entry.entry_id}_{key}", config_entry=entry
        )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entity_id(entry, hass, "sensor", "balance") is None
    assert entity_id(entry, hass, "sensor", "balance_incl_today") is None


async def test_an_old_office_question_stores_nothing(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(old_data())
    phone_of(hass)
    await setup(hass, freezer, NOW, options=ON)
    before = hass_storage[KEY]["data"]

    hass.bus.async_fire(
        TAP, {"action": "ARBEITSZEIT_OFFICE_2026-12-08", "reply_text": "6"}
    )
    await hass.async_block_till_done()

    assert hass_storage[KEY]["data"] == before


@pytest.mark.parametrize(
    "service",
    ["adjust_balance", "delete_adjustment", "set_office_hours", "delete_office_hours"],
)
async def test_the_removed_services_are_gone(hass, freezer, service):
    await setup(hass, freezer, NOW)

    assert not hass.services.has_service(DOMAIN, service)


async def week_of_work(hass):
    for day, end in (("07", "16:00"), ("08", "12:00")):
        await call(hass, "add_session", date=f"2026-12-{day}", start="08:00", end=end)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-08",
        end_date="2026-12-08",
        kind="buerotag",
        force=True,
    )
    await call(hass, "add_session", date="2026-12-14", start="08:00", end="10:00")
    await call(
        hass,
        "add_absence",
        start_date="2026-12-15",
        end_date="2026-12-15",
        kind="gleittag",
    )


async def start_on(hass_storage, day="2026-12-07"):
    hass_storage[KEY] = file_of({"balance_base": {"start_date": day}})


async def test_the_sensors_show_hours_and_what_is_left_to_enter(
    hass, hass_storage, freezer
):
    await start_on(hass_storage)
    entry = await setup(hass, freezer, "2026-12-16 18:00")
    await week_of_work(hass)

    assert state(hass, entry, "week").state == "2.0"
    week = state(hass, entry, "week").attributes
    assert (week["worked"], week["credit"], week["target"]) == (2.0, 0.0, 28.0)
    assert "delta" not in week
    month = state(hass, entry, "month")
    assert month.state == "14.0"
    assert "target" not in month.attributes
    assert month.attributes["abwesenheiten"] == {"buerotag": 1, "gleittag": 1}
    assert month.attributes["offene_wochen"] == [
        {"week_start": "2026-12-07", "open_h": 12.0}
    ]
    assert state(hass, entry, "booked_diff_total").state == "-12.0"

    await call(hass, "book_week", date="2026-12-14", hours="3:00")

    assert state(hass, entry, "booked_diff_total").state == "-11.0"


async def test_the_month_sensor_counts_from_the_start_date(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(
        {
            "balance_base": {"start_date": "2026-12-14"},
            "sessions": [
                session("s1", "2026-12-07T07:00", "2026-12-07T15:00"),
                session("s2", "2026-12-14T07:00", "2026-12-14T09:00"),
            ],
        }
    )
    entry = await setup(hass, freezer, "2026-12-16 18:00")

    month = state(hass, entry, "month")
    assert month.state == "2.0"
    assert month.attributes["worked"] == 2.0


async def test_the_week_view_carries_what_is_left_to_enter_and_no_balance(
    hass, hass_ws_client, hass_storage, freezer
):
    await start_on(hass_storage)
    await setup(hass, freezer, "2026-12-16 18:00")
    await week_of_work(hass)
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client, week_start="2026-12-07")

    assert week["total"] == {
        "booked_h": 0.0,
        "worked_h": 12.0,
        "open_weeks": [{"week_start": "2026-12-07", "open_h": 12.0}],
        "over_weeks": [],
        "until": "2026-12-13",
    }
    assert week["totals"] == {
        "worked_h": 12.0,
        "credit_h": 0.0,
        "estimated_h": 0.0,
        "target_h": 28.0,
    }
    assert week["booking"]["recorded_h"] == 12.0
    for gone in ("balance_h", "balance_start", "corrections", "difference_h"):
        assert gone not in week
    for gone in ("office_h", "corrections"):
        assert gone not in week["days"][0]
    summary = await send(client, "arbeitszeit/summary")
    assert "balance_h" not in summary["result"]


def messages(phone):
    return [v(c)["message"] for c in phone]


async def test_the_daily_report_names_the_day_and_the_week(hass, hass_storage, freezer):
    await start_on(hass_storage)
    phone = phone_of(hass)
    events = async_capture_events(hass, "arbeitszeit_report")
    await setup(hass, freezer, "2026-12-16 09:00", options=ON)
    await call(hass, "add_session", date="2026-12-14", start="00:00", end="08:03")
    await call(hass, "add_session", date="2026-12-16", start="00:00", end="07:12")

    await move_to(hass, freezer, "2026-12-16 16:00")

    assert messages(phone)[-1] == "Heute 7:12 h · Woche 15:15 von 35:00 h"
    assert set(events[-1].data) == {
        "type",
        "date",
        "tracked_h",
        "target_h",
        "week_h",
        "week_target_h",
    }


async def test_the_reminder_has_no_saldo(hass, hass_storage, freezer):
    await start_on(hass_storage, "2026-12-14")
    phone = phone_of(hass)
    events = async_capture_events(hass, "arbeitszeit_booking_reminder")
    await setup(hass, freezer, "2026-12-18 09:00", options=ON)
    await call(hass, "add_session", date="2026-12-14", start="08:00", end="10:00")

    await move_to(hass, freezer, "2026-12-18 15:00")

    assert "Saldo" not in "".join(messages(phone))
    assert "balance_h" not in events[-1].data


async def test_the_monthly_report_names_hours_absences_and_open_weeks(
    hass, hass_storage, freezer
):
    await start_on(hass_storage)
    phone = phone_of(hass)
    events = async_capture_events(hass, "arbeitszeit_report")
    await setup(hass, freezer, "2026-12-31 09:00", options=ON)
    await week_of_work(hass)

    await move_to(hass, freezer, "2027-01-01 10:00")

    monthly = [e.data for e in events if e.data["type"] == "monthly"]
    assert monthly[0]["worked_h"] == 14.0
    assert monthly[0]["open_weeks"] == [
        {"week_start": "2026-12-07", "open_h": 12.0},
        {"week_start": "2026-12-14", "open_h": 2.0},
    ]
    assert not {"target_h", "delta_h", "balance_h"} & set(monthly[0])
    text = [v(c)["message"] for c in phone if "Dezember" in v(c)["message"]]
    assert text == [
        "Dezember 2026: 14:00 h gearbeitet\n"
        "Abwesenheiten: Bürotag 1 Tag, Gleittag 1 Tag\n"
        "Noch zu buchen: ab 07.12. 12:00 h, ab 14.12. 2:00 h"
    ]
