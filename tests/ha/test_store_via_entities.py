"""Store scenarios driven through services and entities (asked for in the PR 3 review).

Dec 2026: Mo 7, Di 8. Berlin winter time (UTC+1).
"""

from __future__ import annotations

import pytest
from homeassistant.data_entry_flow import FlowResultType

from ._helpers import DOMAIN, call, finish_flow, hours, setup, state
from ._store_data import KEY


async def _add_week(hass) -> None:
    for day, start, end in (
        ("2026-12-07", "08:00:00", "15:00:00"),
        ("2026-12-08", "08:00:00", "16:00:00"),
    ):
        await call(hass, "add_session", date=day, start=start, end=end, kind="work")
    await call(hass, "adjust_balance", hours="0:30", reason="synthetic")
    await call(hass, "set_booking", date="2026-12-07", hours="7:15")


async def test_entered_data_survives_unload_and_reload(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-08 17:00")
    await _add_week(hass)
    before = {
        key: state(hass, entry, key).state
        for key in ("today", "week", "balance", "booked_diff_total")
    }
    assert before["week"] == "15.0"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    after = {key: state(hass, entry, key).state for key in before}
    assert after == before


async def test_removing_and_re_adding_with_takeover_brings_the_numbers_back(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-08 17:00")
    await _add_week(hass)
    week = hours(hass, entry, "week")
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["sessions"]  # the file stays

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "keep"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    [new_entry] = hass.config_entries.async_entries(DOMAIN)
    assert hours(hass, new_entry, "week") == pytest.approx(week)
    assert hours(hass, new_entry, "week") == pytest.approx(15.0)


async def test_fresh_start_archives_the_data_and_the_sensors_start_at_zero(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-08 17:00")
    await _add_week(hass)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "fresh"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    [new_entry] = hass.config_entries.async_entries(DOMAIN)
    assert hours(hass, new_entry, "week") == pytest.approx(0.0)
    assert len(hass_storage["arbeitszeit.data.bak-2026-12-08"]["data"]["sessions"]) == 2


async def test_dst_end_night_session_keeps_three_hours_after_reload(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-10-25 12:00")
    await call(
        hass,
        "add_session",
        date="2026-10-25",
        start="01:30:00",
        end="03:30:00",
        kind="work",
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hours(hass, entry, "today") == pytest.approx(3.0)


async def test_a_session_open_over_a_restart_keeps_running(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-07 08:00")
    await call(hass, "start")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    freezer.move_to("2026-12-07 10:00:00+01:00")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert state(hass, entry, "status").state == "arbeitet"
    assert hours(hass, entry, "today") == pytest.approx(2.0)
