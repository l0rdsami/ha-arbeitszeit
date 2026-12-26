from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from ._helpers import call, hours, setup
from ._store_data import KEY, file_of, stored
from .test_panel import NOW, non_admin_client, ok_week

WEEK = "2026-12-07"
DATA = {
    "balance_base": {"start_date": "2026-12-01", "start_minutes": 90},
    "adjustments": [
        {"id": "j2", "date": "2026-12-08", "minutes": 30, "reason": "Übertrag"},
        {"id": "j1", "date": "2026-12-03", "minutes": -75, "reason": "Ausgleich"},
        {"id": "j3", "date": "2026-12-08", "minutes": 15, "reason": "Rest"},
    ],
}


async def test_the_week_lists_the_start_balance_and_every_stored_correction(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of(DATA)
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client, week_start=WEEK)

    assert week["balance_start"] == {"date": "2026-12-01", "hours": 1.5}
    assert week["corrections"] == [
        {"id": "j1", "date": "2026-12-03", "hours": -1.25, "reason": "Ausgleich"},
        {"id": "j2", "date": "2026-12-08", "hours": 0.5, "reason": "Übertrag"},
        {"id": "j3", "date": "2026-12-08", "hours": 0.25, "reason": "Rest"},
    ]


async def test_the_day_of_a_correction_carries_it(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of(DATA)
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    days = (await ok_week(client, week_start=WEEK))["days"]

    assert days[0]["corrections"] == []
    assert days[1]["corrections"] == [
        {"id": "j2", "hours": 0.5, "reason": "Übertrag"},
        {"id": "j3", "hours": 0.25, "reason": "Rest"},
    ]


async def test_a_correction_can_be_deleted_and_the_balance_follows(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(DATA)
    entry = await setup(hass, freezer, NOW)
    before = hours(hass, entry, "balance")

    await call(hass, "delete_adjustment", id="j1")

    assert hours(hass, entry, "balance") == pytest.approx(before + 1.25)
    assert [a["id"] for a in stored(hass_storage, "adjustments")] == ["j2", "j3"]


async def test_deleting_an_unknown_correction_is_refused_and_changes_nothing(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(DATA)
    await setup(hass, freezer, NOW)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_adjustment", id="nope")

    assert err.value.translation_key == "adjustment_not_found"
    assert len(stored(hass_storage, "adjustments")) == 3


async def test_a_failed_save_keeps_the_correction(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(DATA)
    entry = await setup(hass, freezer, NOW)
    before = hours(hass, entry, "balance")

    with (
        patch.object(Store, "async_save", side_effect=OSError("disk full")),
        pytest.raises(HomeAssistantError) as err,
    ):
        await call(hass, "delete_adjustment", id="j1")

    assert err.value.translation_key == "save_failed"
    assert hours(hass, entry, "balance") == pytest.approx(before)
    assert len(entry.runtime_data.data.adjustments) == 3
