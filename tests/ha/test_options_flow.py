"""PR 5: the options flow (IMPL §7.5): schedule versions, balance, behaviour,
sensors and the regional holiday switches.

Now = Wed 9 Dec 2026 10:00 Berlin; Monday of this week is 7 Dec. Default schedule
Mo-Fr 7:00 (from the setup), start of the balance = the day of setup.
"""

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
    """Mo..So as duration inputs; days not given are free."""
    padded = [*hours_per_day, *[(0, 0)] * (7 - len(hours_per_day))]
    return {day: hm(*value) for day, value in zip(DAYS, padded, strict=True)}


FOUR_DAYS = week((8, 45), (8, 45), (8, 45), (8, 45), (0, 0))
FOUR_DAY_MINUTES = [525, 525, 525, 525, 0, 0, 0]


async def open_step(hass: HomeAssistant, entry, *path: str) -> dict:
    """Open the options flow and follow menu choices down to a form."""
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


# -- menus --


async def test_the_options_menu_lists_the_settings(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == [
        "schedule",
        "sensors",
        "detection",
        "notifications",
        "behaviour",
        "holidays",
        "balance",
    ]


# -- schedule versions --


async def test_a_version_valid_from_this_weeks_monday_changes_this_weeks_targets(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    assert targets(hass, entry) == [7.0, 7.0, 7.0, 7.0, 7.0, 0.0, 0.0]

    result = await add_version(hass, entry, "2026-12-07")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert targets(hass, entry) == [8.75, 8.75, 8.75, 8.75, 0.0, 0.0, 0.0]
    assert hours(hass, entry, "target_today") == pytest.approx(8.75)  # Wednesday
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
    await move_to(hass, freezer, "2026-12-14 10:00")  # Monday
    assert hours(hass, entry, "target_today") == pytest.approx(8.75)
    await move_to(hass, freezer, "2026-12-18 10:00")  # Friday is free now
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
    assert result["step_id"] == "schedule_edit"
    result = await submit(hass, result, {"version": "2026-12-14"})
    assert result["step_id"] == "schedule_edit_values"
    result = await submit(hass, result, {"valid_from": "2026-12-21", **week((6, 30))})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert schedules(hass_storage)[1] == {
        "valid_from": "2026-12-21",
        "minutes": [390, 0, 0, 0, 0, 0, 0],
    }
    assert len(schedules(hass_storage)) == 2


async def test_an_edit_may_not_move_a_version_before_this_week(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await add_version(hass, entry, "2026-12-14")
    result = await open_step(hass, entry, "schedule", "schedule_edit")
    result = await submit(hass, result, {"version": "2026-12-14"})

    result = await submit(hass, result, {"valid_from": "2026-12-06", **FOUR_DAYS})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"valid_from": "valid_from_too_early"}
    assert schedules(hass_storage)[1]["valid_from"] == "2026-12-14"


async def test_a_version_from_the_past_cannot_be_chosen_for_editing(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)
    await add_version(hass, entry, "2026-12-14")
    result = await open_step(hass, entry, "schedule", "schedule_edit")

    with pytest.raises(InvalidData):
        await submit(hass, result, {"version": "2000-01-01"})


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


@pytest.mark.parametrize("step", ["schedule_edit", "schedule_delete"])
async def test_without_an_editable_version_edit_and_delete_abort(
    hass, hass_storage, freezer, step
):
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, "schedule", step)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_editable_versions"


# -- balance --


async def test_balance_start_and_starting_balance_can_be_edited(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, "balance", "balance_start")
    result = await submit(
        hass, result, {"start_date": "2026-12-01", "start_balance": "5:30"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    # closed workdays Dec 1, 2, 3, 4, 7, 8 = 6 x 7:00 = 42:00 below target
    assert hours(hass, entry, "balance") == pytest.approx(5.5 - 42.0)
    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": "2026-12-01",
        "start_minutes": 330,
    }


async def test_a_negative_starting_balance_is_allowed(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)

    result = await open_step(hass, entry, "balance", "balance_start")
    await submit(hass, result, {"start_date": "2026-12-08", "start_balance": "-2,5"})

    # only Tue 8 Dec is closed: -7:00
    assert hours(hass, entry, "balance") == pytest.approx(-2.5 - 7.0)


async def test_an_invalid_starting_balance_is_rejected(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    before = hass_storage[KEY]["data"]["balance_base"]

    result = await open_step(hass, entry, "balance", "balance_start")
    result = await submit(
        hass, result, {"start_date": "2026-12-01", "start_balance": "abc"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"start_balance": "invalid_hours"}
    assert hass_storage[KEY]["data"]["balance_base"] == before


async def _worked_monday(hass, freezer):
    # the balance starts on the day of setup: Monday evening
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
    return entry  # Mon +1:00, Tue -7:00 -> Saldo -6:00


async def test_reset_needs_the_checkbox(hass, hass_storage, freezer):
    entry = await _worked_monday(hass, freezer)
    assert hours(hass, entry, "balance") == pytest.approx(-6.0)

    result = await open_step(hass, entry, "balance", "balance_reset")
    result = await submit(hass, result, {"confirm": False})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"confirm": "confirm_required"}
    assert hours(hass, entry, "balance") == pytest.approx(-6.0)


async def test_confirmed_reset_zeroes_the_balance_and_keeps_the_sessions(
    hass, hass_storage, freezer
):
    entry = await _worked_monday(hass, freezer)
    sessions_before = deepcopy(hass_storage[KEY]["data"]["sessions"])

    result = await open_step(hass, entry, "balance", "balance_reset")
    result = await submit(hass, result, {"confirm": True})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass_storage[KEY]["data"]["sessions"] == sessions_before
    assert hours(hass, entry, "balance") == pytest.approx(0.0)
    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": "2026-12-09",
        "start_minutes": 0,
    }
    assert hours(hass, entry, "week") == pytest.approx(8.0)  # still counted


async def test_reset_gives_zero_even_with_an_adjustment_dated_today(
    hass, hass_storage, freezer
):
    entry = await _worked_monday(hass, freezer)
    await call(hass, "adjust_balance", hours="2:00", reason="synthetic")
    assert hours(hass, entry, "balance") == pytest.approx(-4.0)

    result = await open_step(hass, entry, "balance", "balance_reset")
    await submit(hass, result, {"confirm": True})

    assert hours(hass, entry, "balance") == pytest.approx(0.0)
    # from tomorrow on the adjustment is part of the new start, not counted twice:
    # Wed 9 Dec closes at -7:00 (target, nothing worked)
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


# -- behaviour --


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
    # S-L2: 6:30 + min(2:00, 7:00 - 6:30) = 7:00
    assert hours(hass, entry, "today") == pytest.approx(7.0)

    result = await open_step(hass, entry, "behaviour")
    result = await submit(hass, result, {"crediting": False})

    # S-L11: crediting off -> credit 0
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["crediting"] is False
    assert hours(hass, entry, "today") == pytest.approx(6.5)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(0.0)


# -- sensors --


async def test_sensors_can_be_set_and_cleared(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)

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


async def test_changing_sensors_keeps_the_other_options(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, NOW)
    result = await open_step(hass, entry, "behaviour")
    await submit(hass, result, {"crediting": False})

    result = await open_step(hass, entry, "sensors")
    await submit(hass, result, {"person": "person.test"})

    assert entry.options["crediting"] is False


# -- regional holidays --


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
    # Tue 8 Dec is a workday, Thu 10 Dec (Friedensfest) is a holiday
    assert targets(hass, entry) == [7.0, 7.0, 7.0, 0.0, 7.0, 0.0, 0.0]


async def test_without_any_holiday_data_the_switches_abort(
    hass, hass_storage, holiday_api, freezer
):
    entry = await setup(hass, freezer, NOW)  # every fetch fails, nothing cached

    result = await open_step(hass, entry, "holidays")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_holidays_yet"


async def test_options_steps_have_german_texts(hass, hass_storage, freezer):
    from homeassistant.helpers.translation import async_get_translations

    texts = await async_get_translations(hass, "de", "options", ["arbeitszeit"])
    prefix = "component.arbeitszeit.options"
    assert texts[f"{prefix}.step.init.menu_options.schedule"] == "Arbeitszeitmodell"
    assert texts[f"{prefix}.step.init.menu_options.balance"] == "Saldo"
    assert "gültig ab" in texts[f"{prefix}.step.schedule_add.data.valid_from"].lower()
    assert texts[f"{prefix}.error.confirm_required"]
    assert texts[f"{prefix}.error.valid_from_too_early"]
    assert texts[f"{prefix}.abort.not_loaded"]
