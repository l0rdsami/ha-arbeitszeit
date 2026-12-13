from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.arbeitszeit.core.model import Session, SessionKind

from ._helpers import call, hours, nothing_stored, setup
from ._store_data import KEY

DOMAIN = "arbeitszeit"


async def test_failed_delayed_save_stays_pending_and_is_flushed_on_unload(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    session = Session(
        id="late",
        kind=SessionKind.WORK,
        start=datetime(2026, 12, 2, 8, 0),
        end=datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
    )
    entry.runtime_data.data.sessions.append(session)
    entry.runtime_data.store.schedule_save()
    with pytest.raises(ValueError, match="timezone"):
        entry.runtime_data.store._serialise_pending()
    nothing_stored(hass_storage)

    entry.runtime_data.data.sessions[0] = Session(
        id="late",
        kind=SessionKind.WORK,
        start=datetime(2026, 12, 2, 8, 0, tzinfo=UTC),
        end=datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert hass_storage[KEY]["data"]["sessions"][0]["id"] == "late"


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
    assert hass_storage[KEY]["data"]["sessions"] == []
    created = await call(hass, "add_session", **session)
    assert hours(hass, entry, "today") == pytest.approx(7.0)

    with disk_full, pytest.raises(HomeAssistantError):
        await call(hass, "delete_session", session_id=created["session_id"])
    assert hours(hass, entry, "today") == pytest.approx(7.0)
    assert len(hass_storage[KEY]["data"]["sessions"]) == 1
