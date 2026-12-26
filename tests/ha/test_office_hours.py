import pytest
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import async_capture_events

from ._export import parsed
from ._helpers import call, hours, move_to, setup, state
from ._store_data import KEY, file_of, stored
from .test_panel import admin_client, ok_week

WED = "2026-12-09"
NOW = f"{WED} 16:00"


async def buerotag(hass, day: str = WED) -> None:
    await call(hass, "add_absence", start_date=day, end_date=day, kind="buerotag")


async def work(hass, start: str, end: str, day: str = WED) -> None:
    await call(
        hass, "add_session", date=day, start=f"{start}:00", end=f"{end}:00", kind="work"
    )


def office_of(hass_storage, day: str = WED):
    (found,) = [a for a in stored(hass_storage, "absences") if a["date"] == day]
    return found["office_minutes"]


@pytest.mark.parametrize(
    ("text", "minutes"),
    [("6:00", 360), ("7,5", 450), ("7.25", 435), ("0", 0), ("0:00", 0)],
)
async def test_office_hours_are_stored_on_the_buerotag(
    hass, hass_storage, freezer, text, minutes
):
    await setup(hass, freezer, NOW)
    await buerotag(hass)

    await call(hass, "set_office_hours", date=WED, hours=text)

    assert office_of(hass_storage) == minutes


async def test_a_buerotag_without_hours_has_none_stored(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await buerotag(hass)

    assert office_of(hass_storage) is None


async def test_the_office_hours_and_home_work_count_in_the_sensors(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await buerotag(hass)
    await work(hass, "08:00", "09:00")
    assert hours(hass, entry, "today") == pytest.approx(1.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(0.0)

    await call(hass, "set_office_hours", date=WED, hours="5:00")

    assert hours(hass, entry, "today") == pytest.approx(6.0)
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)
    assert hours(hass, entry, "week") == pytest.approx(6.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(-1.0)
    (day,) = [
        d
        for d in state(hass, entry, "week_overview").attributes["tage"]
        if d["datum"] == WED
    ]
    assert day["buero_h"] == pytest.approx(5.0)
    assert day["gearbeitet_h"] == pytest.approx(6.0)


async def test_removing_the_hours_puts_the_day_back_out_of_the_balance(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await buerotag(hass)
    await call(hass, "set_office_hours", date=WED, hours="5:00")
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(-2.0)

    await call(hass, "delete_office_hours", date=WED)

    assert office_of(hass_storage) is None
    assert hours(hass, entry, "target_today") == pytest.approx(0.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(0.0)


async def test_hours_can_be_changed(hass, hass_storage, freezer):
    await setup(hass, freezer, NOW)
    await buerotag(hass)
    await call(hass, "set_office_hours", date=WED, hours="5:00")

    await call(hass, "set_office_hours", date=WED, hours="6:30")

    assert office_of(hass_storage) == 390
    assert len(stored(hass_storage, "absences")) == 1


@pytest.mark.parametrize(
    ("day", "text", "key"),
    [
        ("2026-12-08", "6:00", "not_buerotag"),
        (WED, "viel", "invalid_hours"),
        (WED, "-1", "negative_hours"),
        (WED, "24:01", "office_too_long"),
    ],
)
async def test_bad_hours_are_refused_and_change_nothing(
    hass, hass_storage, freezer, day, text, key
):
    await setup(hass, freezer, NOW)
    await buerotag(hass)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_office_hours", date=day, hours=text)

    assert err.value.translation_key == key
    assert office_of(hass_storage) is None


async def test_deleting_hours_that_were_never_entered_is_refused(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await buerotag(hass)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_office_hours", date=WED)

    assert err.value.translation_key == "office_hours_not_found"


async def test_removing_the_buerotag_takes_its_hours_with_it(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await buerotag(hass)
    await call(hass, "set_office_hours", date=WED, hours="6:00")

    await call(hass, "delete_absence", date=WED)
    await buerotag(hass)

    assert office_of(hass_storage) is None


async def test_stored_buerotage_of_older_versions_load_without_hours(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {
            "absences": [
                {
                    "id": "a1",
                    "date": WED,
                    "kind": "buerotag",
                    "source": "zone",
                    "note": "",
                }
            ],
            "balance_base": {"start_date": "2026-12-07", "start_minutes": 0},
        }
    )
    entry = await setup(hass, freezer, NOW)

    assert hours(hass, entry, "target_today") == pytest.approx(0.0)
    await call(hass, "set_office_hours", date=WED, hours="1:00")
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)


async def test_the_week_view_shows_the_office_hours_and_the_missing_ones(
    hass, hass_ws_client, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await buerotag(hass)
    await buerotag(hass, "2026-12-08")
    await call(hass, "set_office_hours", date=WED, hours="6:00")
    client = await admin_client(hass, hass_ws_client)

    days = {d["date"]: d for d in (await ok_week(client))["days"]}

    assert days[WED]["office_h"] == pytest.approx(6.0)
    assert days[WED]["target_h"] == pytest.approx(7.0)
    assert days["2026-12-08"]["office_h"] is None
    assert days["2026-12-08"]["target_h"] == pytest.approx(0.0)
    assert days["2026-12-07"].get("office_h") is None


async def test_the_csv_has_a_column_for_the_office_hours(
    hass, hass_storage, freezer, tmp_path
):
    hass.config.media_dirs = {"local": str(tmp_path)}
    await setup(hass, freezer, NOW)
    await buerotag(hass)
    await work(hass, "08:00", "09:00")
    await call(hass, "set_office_hours", date=WED, hours="6:00")

    result = await call(hass, "export", period="custom", **{"from": WED, "to": WED})

    rows = parsed(result["path"])
    row = dict(zip(rows[0], rows[1], strict=True))
    assert (row["Büro"], row["Gearbeitet"], row["Ist"], row["Differenz"]) == (
        "6,00",
        "7,00",
        "7,00",
        "0,00",
    )


async def test_the_weekly_reminder_row_of_a_buerotag_with_hours_is_the_home_part(
    hass, hass_storage, freezer
):
    seen = async_capture_events(hass, "arbeitszeit_booking_reminder")
    await setup(hass, freezer, f"{WED} 09:00")
    await buerotag(hass)
    await work(hass, "08:00", "09:00")
    await call(hass, "set_office_hours", date=WED, hours="6:00")
    await buerotag(hass, "2026-12-08")
    await call(hass, "set_office_hours", date="2026-12-08", hours="7:00")

    await move_to(hass, freezer, "2026-12-11 10:00")

    (reminder,) = seen
    days = {d["datum"]: d for d in reminder.data["days"]}
    assert days[WED]["buerotag"] is True
    assert days[WED]["erfasst_h"] == pytest.approx(1.0)
    assert "2026-12-08" not in days
    assert reminder.data["days_without_booking"] == 1
    assert reminder.data["week_h"] == pytest.approx(14.0)


async def test_the_daily_report_of_a_buerotag_with_hours_has_a_difference(
    hass, hass_storage, freezer
):
    seen = async_capture_events(hass, "arbeitszeit_report")
    await setup(hass, freezer, f"{WED} 09:00")
    await buerotag(hass)
    await work(hass, "08:00", "09:00")
    await call(hass, "set_office_hours", date=WED, hours="5:00")

    await move_to(hass, freezer, f"{WED} 17:00")

    (report,) = seen
    assert report.data["tracked_h"] == pytest.approx(6.0)
    assert report.data["delta_h"] == pytest.approx(-1.0)


async def test_entering_the_buerotag_again_with_force_keeps_its_office_hours(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, NOW)
    await buerotag(hass)
    await call(hass, "set_office_hours", date=WED, hours="6:30")

    await call(
        hass,
        "add_absence",
        start_date="2026-12-08",
        end_date="2026-12-10",
        kind="buerotag",
        force=True,
    )

    assert office_of(hass_storage) == 390
    assert office_of(hass_storage, "2026-12-08") is None
