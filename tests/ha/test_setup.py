"""PR 1: the empty integration sets up, unloads and can be added cleanly."""

import json
from pathlib import Path

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "arbeitszeit"
REPO = Path(__file__).parents[2]
INTEGRATION = REPO / "custom_components" / DOMAIN


async def test_entry_sets_up_and_unloads_cleanly(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_entry_can_be_removed_after_setup(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_user_can_add_integration_once(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1

    second = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert second["type"] is FlowResultType.ABORT
    assert second["reason"] == "single_instance_allowed"


def _leaf(tree: dict, path: str) -> str:
    for part in path.split("."):
        tree = tree[part]
    return tree


def _keys(tree: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for name, value in tree.items():
        path = f"{prefix}.{name}" if prefix else name
        if isinstance(value, dict):
            keys |= _keys(value, path)
        else:
            keys.add(path)
    return keys


def test_german_and_english_translations_cover_all_source_strings() -> None:
    source = json.loads((INTEGRATION / "strings.json").read_text())
    for language in ("de", "en"):
        translated = json.loads(
            (INTEGRATION / "translations" / f"{language}.json").read_text()
        )
        assert _keys(source) <= _keys(translated), language


def test_german_descriptions_are_actually_german() -> None:
    english = json.loads((INTEGRATION / "translations" / "en.json").read_text())
    german = json.loads((INTEGRATION / "translations" / "de.json").read_text())
    descriptions = [k for k in _keys(english) if k.endswith(".description")]
    assert descriptions
    for path in descriptions:
        assert _leaf(german, path) != _leaf(english, path), path
