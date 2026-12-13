from __future__ import annotations

import pytest

from ._helpers import call, hours, setup, state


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
