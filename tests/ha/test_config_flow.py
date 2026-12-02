"""PR 5: the setup flow (IMPL §7.5): schedule, then sensors, all optional.

Dec 2026: Mo 7, Fr 11.
"""

from __future__ import annotations

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from ._helpers import DOMAIN, finish_flow, hours, local
from ._store_data import KEY, file_of, populated


def hm(h: int, m: int = 0) -> dict:
    return {"hours": h, "minutes": m, "seconds": 0}


async def _start(hass: HomeAssistant, freezer: FrozenDateTimeFactory, now: str):
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(local(now))
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})


async def test_setup_with_no_sensors_works_with_the_default_schedule(
    hass, hass_storage, freezer
):
    result = await _start(hass, freezer, "2026-12-07 08:00")
    assert result["step_id"] == "schedule"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "sensors"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.state is ConfigEntryState.LOADED
    assert hours(hass, entry, "target_today") == pytest.approx(7.0)  # Monday
    assert entry.options.get("presence") is None
    assert hass_storage[KEY]["data"]["schedules"] == [
        {"valid_from": "2000-01-01", "minutes": [420, 420, 420, 420, 420, 0, 0]}
    ]
    assert hass_storage[KEY]["data"]["balance_base"] == {
        "start_date": "2026-12-07",
        "start_minutes": 0,
    }


async def test_the_schedule_chosen_at_setup_sets_the_targets(
    hass, hass_storage, freezer
):
    # 4-day week Mo-Do 8:45, Friday free
    result = await _start(hass, freezer, "2026-12-07 08:00")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "monday": hm(8, 45),
            "tuesday": hm(8, 45),
            "wednesday": hm(8, 45),
            "thursday": hm(8, 45),
            "friday": hm(0),
            "saturday": hm(0),
            "sunday": hm(0),
        },
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert hours(hass, entry, "target_today") == pytest.approx(8.75)
    assert hass_storage[KEY]["data"]["schedules"][0]["minutes"] == [
        525,
        525,
        525,
        525,
        0,
        0,
        0,
    ]


async def test_sensors_are_stored_as_options(hass, hass_storage, freezer):
    result = await _start(hass, freezer, "2026-12-07 08:00")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"presence": "binary_sensor.test_presence", "person": "person.test"},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.options["presence"] == "binary_sensor.test_presence"
    assert entry.options["person"] == "person.test"
    assert "power" not in entry.options


async def test_takeover_skips_the_schedule_when_the_old_data_has_one(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(populated())
    result = await _start(hass, freezer, "2026-12-07 08:00")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "keep"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "sensors"
    await finish_flow(hass, result)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["schedules"] == populated()["schedules"]


async def test_takeover_asks_for_a_schedule_when_the_old_data_has_none(
    hass, hass_storage, freezer
):
    old = populated()
    del old["schedules"]
    hass_storage[KEY] = file_of(old)
    result = await _start(hass, freezer, "2026-12-07 08:00")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "keep"}
    )

    assert result["step_id"] == "schedule"
    await finish_flow(hass, result)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["schedules"][0]["minutes"] == [
        420,
        420,
        420,
        420,
        420,
        0,
        0,
    ]
    # the old facts are untouched
    assert hass_storage[KEY]["data"]["balance_base"] == populated()["balance_base"]


async def test_fresh_start_asks_for_a_schedule(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(populated())
    result = await _start(hass, freezer, "2026-12-07 08:00")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "fresh"}
    )

    assert result["step_id"] == "schedule"


async def test_setup_steps_have_german_texts(hass, hass_storage, freezer):
    from homeassistant.helpers.translation import async_get_translations

    await hass.config.async_set_time_zone("Europe/Berlin")
    texts = await async_get_translations(hass, "de", "config", [DOMAIN])
    for key in ("schedule", "sensors"):
        assert texts[f"component.{DOMAIN}.config.step.{key}.title"]
    assert "Montag" in texts[f"component.{DOMAIN}.config.step.schedule.data.monday"]
