"""PR 3 review follow-ups, fixed in PR 4: odd file contents, blocking calls."""

from __future__ import annotations

import asyncio
import os
from copy import deepcopy

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from ._helpers import finish_flow
from ._store_data import KEY, file_of, populated

DOMAIN = "arbeitszeit"

NOT_AN_OBJECT = [
    pytest.param(file_of([1, 2]), id="list"),
    pytest.param(file_of("text"), id="string"),
    pytest.param(file_of(42), id="number"),
]


@pytest.mark.parametrize("content", NOT_AN_OBJECT)
async def test_data_that_is_not_an_object_is_unreadable_in_setup(
    hass: HomeAssistant, hass_storage: dict, content: dict
) -> None:
    hass_storage[KEY] = deepcopy(content)
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "unreadable_data"
    assert hass_storage[KEY] == content


@pytest.mark.parametrize("content", NOT_AN_OBJECT)
async def test_data_that_is_not_an_object_aborts_the_flow_with_a_reason(
    hass: HomeAssistant, hass_storage: dict, content: dict
) -> None:
    hass_storage[KEY] = deepcopy(content)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unreadable_data"
    assert hass_storage[KEY] == content


async def test_archive_probes_the_file_system_off_the_event_loop(
    hass: HomeAssistant, hass_storage: dict, freezer, monkeypatch
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    hass_storage[KEY] = file_of(populated())
    real = os.path.exists
    probes: list[bool] = []

    def watching(path):
        if "bak-" in str(path):
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                probes.append(False)  # worker thread: no running loop
            else:
                probes.append(True)  # called on the event loop
        return real(path)

    monkeypatch.setattr(os.path, "exists", watching)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "fresh"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    assert probes == [False]
    assert "arbeitszeit.data.bak-2026-12-02" in hass_storage
