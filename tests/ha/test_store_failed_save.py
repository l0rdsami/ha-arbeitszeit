from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from ._helpers import call, hours, setup
from ._store_data import stored


async def test_a_failed_save_rolls_back_an_add_and_a_delete(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 16:30")
    session = {"date": "2026-12-07", "start": "08:00:00", "end": "15:00:00"}
    disk_full = patch.object(Store, "async_save", side_effect=OSError("disk full"))

    with disk_full, pytest.raises(HomeAssistantError) as err:
        await call(hass, "add_session", **session)
    assert err.value.translation_key == "save_failed"
    assert hours(hass, entry, "today") == pytest.approx(0.0)
    assert stored(hass_storage) == []
    created = await call(hass, "add_session", **session)
    assert hours(hass, entry, "today") == pytest.approx(7.0)

    with disk_full, pytest.raises(HomeAssistantError):
        await call(hass, "delete_session", session_id=created["session_id"])
    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert len(stored(hass_storage)) == 1
