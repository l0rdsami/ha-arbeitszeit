"""PR 3: re-adding the integration offers to take over or archive old data."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.arbeitszeit.core.model import Session, SessionKind

from ._helpers import finish_flow
from ._store_data import KEY, file_of, populated
from .test_store import REFUSED

DOMAIN = "arbeitszeit"
BACKUP = "arbeitszeit.data.bak-2026-12-02"


async def _start_flow(hass: HomeAssistant) -> dict:
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})


async def test_no_old_data_goes_straight_to_the_schedule_form(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "schedule"


async def test_a_file_without_any_content_is_not_offered_for_takeover(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of({})
    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "schedule"


async def test_old_data_offers_takeover_or_fresh_start(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of(populated())
    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "reinstall"
    assert result["menu_options"] == ["keep", "fresh"]


async def test_takeover_loads_the_old_data_and_changes_nothing_on_disk(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of(populated())
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "keep"}
    )
    result = await finish_flow(hass, result)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert [s.id for s in entry.runtime_data.data.sessions] == ["s1", "s2"]
    assert hass_storage[KEY]["data"] == populated()
    assert BACKUP not in hass_storage


async def test_fresh_start_archives_the_old_data_and_begins_empty(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    hass_storage[KEY] = file_of(populated())
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "fresh"}
    )
    result = await finish_flow(hass, result)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert hass_storage[BACKUP]["data"] == populated()
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert entry.runtime_data.data.sessions == []
    # the new installation starts its balance on the day it was set up
    assert entry.runtime_data.data.balance_base.start_date.isoformat() == "2026-12-02"


def _occupy(hass: HomeAssistant, tmp_path: Path, key: str, content: dict) -> Path:
    """Put a real file into the config dir's .storage.

    Home Assistant's own storage is mocked in tests, so this is what a backup
    left on disk by an earlier run looks like to the file system.
    """
    hass.config.config_dir = str(tmp_path)
    path = tmp_path / ".storage" / key
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(content))
    return path


async def test_second_fresh_start_on_the_same_day_keeps_the_first_backup(
    hass: HomeAssistant, hass_storage: dict, tmp_path: Path, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    first = file_of(populated())
    backup = _occupy(hass, tmp_path, BACKUP, first)
    second = populated()
    second["sessions"] = second["sessions"][:1]
    hass_storage[KEY] = file_of(second)
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "fresh"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    assert json.loads(backup.read_text()) == first
    assert hass_storage[f"{BACKUP}-2"]["data"] == second
    assert BACKUP not in hass_storage
    assert hass_storage[KEY]["data"]["sessions"] == []


async def test_a_taken_backup_name_is_skipped_even_if_unreadable(
    hass: HomeAssistant, hass_storage: dict, tmp_path: Path, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    newer = file_of({"future": "format"}, version=99)
    backup = _occupy(hass, tmp_path, BACKUP, newer)
    hass_storage[KEY] = file_of(populated())
    result = await _start_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "fresh"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()

    assert json.loads(backup.read_text()) == newer
    assert hass_storage[f"{BACKUP}-2"]["data"] == populated()


HOLIDAYS_ONLY = {"holidays": populated()["holidays"]}
SNAPSHOT_ONLY = {"snapshot": populated()["snapshot"]}
LOG_ONLY = {"detection_log": populated()["detection_log"]}


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(HOLIDAYS_ONLY, id="holiday-cache"),
        pytest.param(SNAPSHOT_ONLY, id="snapshot"),
        pytest.param(LOG_ONLY, id="detection-log"),
    ],
)
async def test_files_without_user_facts_are_not_offered_for_takeover(
    hass: HomeAssistant, hass_storage: dict, content: dict
) -> None:
    hass_storage[KEY] = file_of(content)
    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "schedule"


@pytest.mark.parametrize(
    "content",
    [
        pytest.param({"bookings": populated()["bookings"]}, id="booking"),
        pytest.param({"schedules": populated()["schedules"]}, id="schedule"),
        pytest.param({"balance_base": populated()["balance_base"]}, id="balance"),
        pytest.param({"adjustments": populated()["adjustments"]}, id="adjustment"),
        pytest.param({"absences": populated()["absences"]}, id="absence"),
    ],
)
async def test_each_kind_of_user_fact_triggers_the_takeover_offer(
    hass: HomeAssistant, hass_storage: dict, content: dict
) -> None:
    hass_storage[KEY] = file_of(content)
    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.MENU


@pytest.mark.parametrize(("content", "reason"), REFUSED)
async def test_unusable_files_abort_the_flow_with_a_reason(
    hass: HomeAssistant, hass_storage: dict, content: dict, reason: str
) -> None:
    hass_storage[KEY] = deepcopy(content)
    result = await _start_flow(hass)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    assert hass_storage[KEY] == content


async def test_remove_and_re_add_offers_the_data_entered_before(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    result = await _start_flow(hass)
    await finish_flow(hass, result)
    await hass.async_block_till_done()
    [entry] = hass.config_entries.async_entries(DOMAIN)
    entry.runtime_data.data.sessions.append(
        Session(
            id="keep-me",
            kind=SessionKind.WORK,
            start=datetime(2026, 12, 1, 8, 0, tzinfo=UTC),
            end=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        )
    )
    await entry.runtime_data.async_save()
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    result = await _start_flow(hass)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "keep"}
    )
    await finish_flow(hass, result)
    await hass.async_block_till_done()
    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert [s.id for s in entry.runtime_data.data.sessions] == ["keep-me"]
