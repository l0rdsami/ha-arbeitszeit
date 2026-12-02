"""PR 3: a delayed save that fails to serialise must not lose the pending state."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.arbeitszeit.core.model import Session, SessionKind

from ._helpers import nothing_stored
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
        start=datetime(2026, 12, 2, 8, 0),  # naive: serialising fails
        end=datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
    )
    entry.runtime_data.data.sessions.append(session)
    entry.runtime_data.schedule_save()
    # Run the delayed write's serialisation step by hand: when the timer does it,
    # the test HA instance treats the (expected) error as an uncaught failure.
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
