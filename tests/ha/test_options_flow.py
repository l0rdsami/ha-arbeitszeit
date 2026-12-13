from __future__ import annotations

from copy import deepcopy

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData

from ._helpers import call, hours, move_to, serve_holidays, setup, targets
from ._store_data import KEY
from .test_holidays import DEFAULT_WEEK, PAYLOAD_2026, PAYLOAD_2027

NOW = "2026-12-09 10:00"
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def hm(h: int, m: int = 0) -> dict:
    return {"hours": h, "minutes": m, "seconds": 0}


def week(*hours_per_day: tuple[int, int]) -> dict:
    padded = [*hours_per_day, *[(0, 0)] * (7 - len(hours_per_day))]
    return {day: hm(*value) for day, value in zip(DAYS, padded, strict=True)}


FOUR_DAYS = week((8, 45), (8, 45), (8, 45), (8, 45), (0, 0))
FOUR_DAY_MINUTES = [525, 525, 525, 525, 0, 0, 0]


async def open_step(hass: HomeAssistant, entry, *path: str) -> dict:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    for choice in path:
        assert result["type"] is FlowResultType.MENU, result
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": choice}
        )
    return result


async def submit(hass: HomeAssistant, result: dict, values: dict) -> dict:
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], values
    )
    await hass.async_block_till_done()
    return result


def schedules(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["schedules"]


async def add_version(hass, entry, valid_from: str, days: dict = FOUR_DAYS) -> dict:
    result = await open_step(hass, entry, "schedule", "schedule_add")
    return await submit(hass, result, {"valid_from": valid_from, **days})


async def test_a_version_valid_from_this_weeks_monday_changes_this_weeks_targets(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    assert targets(hass, entry) == [7.0, 7.0, 7.0, 7.0, 7.0, 0.0, 0.0]

    result = await add_version(hass, entry, "2026-12-07")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert targets(hass, entry) == [8.75, 8.75, 8.75, 8.75, 0.0, 0.0, 0.0]
    assert hours(hass, entry, "target_today") == pytest.approx(8.75)
    assert schedules(hass_storage) == [
        {"valid_from": "2000-01-01", "minutes": [420, 420, 420, 420, 420, 0, 0]},
        {"valid_from": "2026-12-07", "minutes": FOUR_DAY_MINUTES},
    ]


@pytest.mark.parametrize("valid_from", ["2026-12-06", "2026-11-30", "2026-01-01"])
async def test_a_version_valid_from_before_this_week_is_rejected(
    hass, hass_storage, freezer, valid_from
):
    entry = await setup(hass, freezer, NOW)

    result = await add_version(hass, entry, valid_from)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"valid_from": "valid_from_too_early"}
    assert len(schedules(hass_storage)) == 1
    assert targets(hass, entry) == [7.0, 7.0, 7.0, 7.0, 7.0, 0.0, 0.0]


async def test_a_future_version_applies_from_its_date_on(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)

    await add_version(hass, entry, "2026-12-14")

    assert hours(hass, entry, "target_today") == pytest.approx(7.0)
    await move_to(hass, freezer, "2026-12-14 10:00")
    assert hours(hass, entry, "target_today") == pytest.approx(8.75)
    await move_to(hass, freezer, "2026-12-18 10:00")
    assert hours(hass, entry, "target_today") == pytest.approx(0.0)


async def test_adding_a_version_for_an_existing_date_replaces_it(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await add_version(hass, entry, "2026-12-14")

    await add_version(hass, entry, "2026-12-14", week((6, 0), (6, 0)))

    assert [s["valid_from"] for s in schedules(hass_storage)] == [
        "2000-01-01",
        "2026-12-14",
    ]
    assert schedules(hass_storage)[1]["minutes"] == [360, 360, 0, 0, 0, 0, 0]


async def test_a_version_can_be_edited_when_it_starts_this_week_or_later(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await add_version(hass, entry, "2026-12-14")
    result = await open_step(hass, entry, "schedule", "schedule_edit")
    with pytest.raises(InvalidData):
        await submit(hass, result, {"version": "2000-01-01"})

    result = await open_step(hass, entry, "schedule", "schedule_edit")
    result = await submit(hass, result, {"version": "2026-12-14"})
    assert result["step_id"] == "schedule_edit_values"
    result = await submit(hass, result, {"valid_from": "2026-12-06", **FOUR_DAYS})
    assert result["errors"] == {"valid_from": "valid_from_too_early"}
    result = await submit(hass, result, {"valid_from": "2026-12-21", **week((6, 30))})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert schedules(hass_storage)[1:] == [
        {"valid_from": "2026-12-21", "minutes": [390, 0, 0, 0, 0, 0, 0]}
    ]


async def test_a_version_can_be_deleted_and_the_earlier_one_applies_again(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await add_version(hass, entry, "2026-12-07")
    assert hours(hass, entry, "target_today") == pytest.approx(8.75)

    result = await open_step(hass, entry, "schedule", "schedule_delete")
    result = await submit(hass, result, {"version": "2026-12-07"})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert [s["valid_from"] for s in schedules(hass_storage)] == ["2000-01-01"]
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        (("schedule", "schedule_edit"), "no_editable_versions"),
        (("schedule", "schedule_delete"), "no_editable_versions"),
        (("holidays",), "no_holidays_yet"),
    ],
)
async def test_a_step_with_nothing_to_offer_aborts(
    hass, hass_storage, holiday_api, freezer, path, reason
):
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, *path)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


@pytest.mark.parametrize(
    ("start_date", "text", "minutes", "balance"),
    [
        ("2026-12-01", "5:30", 330, 5.5 - 42.0),
        ("2026-12-08", "-2,5", -150, -2.5 - 7.0),
    ],
)
async def test_balance_start_and_starting_balance_can_be_edited(
    hass, hass_storage, freezer, start_date, text, minutes, balance
):
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, "balance", "balance_start")
    result = await submit(
        hass, result, {"start_date": start_date, "start_balance": "abc"}
    )
    assert result["errors"] == {"start_balance": "invalid_hours"}
    result = await submit(
        hass, result, {"start_date": start_date, "start_balance": text}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hours(hass, entry, "balance") == pytest.approx(balance)
    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": start_date,
        "start_minutes": minutes,
    }


async def _worked_monday(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-07 16:30")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="16:00:00",
        kind="work",
    )
    await move_to(hass, freezer, NOW)
    return entry


async def test_a_confirmed_reset_zeroes_the_balance_and_keeps_the_sessions(
    hass, hass_storage, freezer
):
    entry = await _worked_monday(hass, freezer)
    sessions_before = deepcopy(hass_storage[KEY]["data"]["sessions"])
    await call(hass, "adjust_balance", hours="2:00", reason="synthetic")
    assert hours(hass, entry, "balance") == pytest.approx(-4.0)

    result = await open_step(hass, entry, "balance", "balance_reset")
    result = await submit(hass, result, {"confirm": False})
    assert result["errors"] == {"confirm": "confirm_required"}
    assert hours(hass, entry, "balance") == pytest.approx(-4.0)
    result = await submit(hass, result, {"confirm": True})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass_storage[KEY]["data"]["sessions"] == sessions_before
    assert hours(hass, entry, "balance") == pytest.approx(0.0)
    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": "2026-12-09",
        "start_minutes": -120,
    }
    assert hours(hass, entry, "week") == pytest.approx(8.0)
    await move_to(hass, freezer, "2026-12-10 10:00")
    assert hours(hass, entry, "balance") == pytest.approx(-7.0)


async def test_options_of_an_entry_that_is_not_loaded_abort_with_a_reason(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loaded"


async def test_crediting_can_be_switched_off(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 21:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="14:30:00",
        kind="work",
    )
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="20:00:00",
        kind="einsatz",
    )
    assert hours(hass, entry, "today") == pytest.approx(7.0)

    result = await open_step(hass, entry, "behaviour")
    result = await submit(hass, result, {"crediting": False})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["crediting"] is False
    assert hours(hass, entry, "today") == pytest.approx(6.5)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)


async def test_sensors_can_be_set_and_cleared_and_keep_the_other_options(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    result = await open_step(hass, entry, "behaviour")
    await submit(hass, result, {"crediting": False})

    result = await open_step(hass, entry, "sensors")
    await submit(
        hass,
        result,
        {"presence": "binary_sensor.test_presence", "person": "person.test"},
    )
    assert entry.options["presence"] == "binary_sensor.test_presence"
    result = await open_step(hass, entry, "sensors")
    await submit(hass, result, {"person": "person.test"})

    assert "presence" not in entry.options
    assert entry.options["person"] == "person.test"
    assert entry.options["crediting"] is False


async def test_only_days_with_a_note_are_switchable_and_show_the_defaults(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, "holidays")

    assert result["type"] is FlowResultType.FORM
    defaults = {str(k): k.default() for k in result["data_schema"].schema}
    assert defaults == {
        "Mariä Himmelfahrt": True,
        "Augsburger Friedensfest": False,
        "Buß- und Bettag": False,
    }


async def test_a_long_note_is_shortened_to_its_first_sentence(
    hass, hass_storage, holiday_api, freezer
):
    long_note = {
        "Testtag": {
            "datum": "2026-12-08",
            "hinweis": "Gilt nur in katholischen Gemeinden. Näheres beim Landratsamt.",
        }
    }
    serve_holidays(holiday_api, {2026: long_note, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, "holidays")

    assert (
        result["description_placeholders"]["notes"]
        == "Testtag: Gilt nur in katholischen Gemeinden"
    )


async def test_holiday_switches_change_the_targets(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, NOW)
    assert targets(hass, entry) == DEFAULT_WEEK

    result = await open_step(hass, entry, "holidays")
    result = await submit(
        hass,
        result,
        {
            "Mariä Himmelfahrt": False,
            "Augsburger Friedensfest": True,
            "Buß- und Bettag": False,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert targets(hass, entry) == [7.0, 7.0, 7.0, 0.0, 7.0, 0.0, 0.0]


@pytest.mark.parametrize(
    ("start", "incl_today"),
    [("2026-12-08", 0.0), ("2026-12-07", -7.0)],
)
async def test_balance_incl_today_counts_today_only_from_the_start_day_on(
    hass, hass_storage, freezer, start, incl_today
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    result = await open_step(hass, entry, "balance", "balance_start")
    await submit(hass, result, {"start_date": start, "start_balance": "0:00"})

    assert hours(hass, entry, "balance") == pytest.approx(0.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(incl_today)


@pytest.mark.parametrize(
    ("note", "shown"),
    [
        (
            "Gilt nur in Gemeinden mit überwiegend katholischer Bevölkerung "
            "(Art. 1 Abs. 1 Nr. 2 Feiertagsgesetz). Näheres beim Landratsamt.",
            "Gilt nur in Gemeinden mit überwiegend katholischer Bevölkerung "
            "(Art. 1 Abs. 1 Nr. 2 Feiertagsgesetz)",
        ),
        (
            "Nach Art. Zwei des Gesetzes nur in Augsburg. Mehr dazu im Netz.",
            "Nach Art. Zwei des Gesetzes nur in Augsburg",
        ),
        (
            "Gilt nur in Schulen, z. B. in Augsburg. Mehr dazu im Netz.",
            "Gilt nur in Schulen, z. B. in Augsburg",
        ),
        ("Nur in Augsburg", "Nur in Augsburg"),
    ],
)
async def test_a_holiday_note_is_not_cut_after_an_abbreviation(
    hass, hass_storage, holiday_api, freezer, note, shown
):
    payload = {"Testtag": {"datum": "2026-12-08", "hinweis": note}}
    serve_holidays(holiday_api, {2026: payload, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    result = await open_step(hass, entry, "holidays")

    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"]["notes"] == f"Testtag: {shown}"


async def test_the_known_regional_days_get_fixed_german_labels(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, "2026-12-07 08:00", language="de")

    result = await open_step(hass, entry, "holidays")

    assert result["description_placeholders"]["notes"] == (
        "Mariä Himmelfahrt: Gilt nur in Gemeinden mit überwiegend katholischer "
        "Bevölkerung\n"
        "Augsburger Friedensfest: Gilt nur in der Stadt Augsburg\n"
        "Buß- und Bettag: Kein gesetzlicher Feiertag, nur schulfrei"
    )
