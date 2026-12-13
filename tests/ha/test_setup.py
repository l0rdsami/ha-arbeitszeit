import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from ._helpers import DOMAIN, finish_flow

TRANSLATIONS = Path(__file__).parents[2] / "custom_components" / DOMAIN / "translations"


async def test_user_can_add_integration_once(hass: HomeAssistant) -> None:
    first = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert (await finish_flow(hass, first))["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    second = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert second["type"] is FlowResultType.ABORT
    assert second["reason"] == "single_instance_allowed"


def _keys(tree: dict, prefix: str = "") -> set[str]:
    return {
        key
        for name, value in tree.items()
        for key in (
            _keys(value, f"{prefix}{name}.")
            if isinstance(value, dict)
            else {prefix + name}
        )
    }


def test_german_translation_covers_all_english_strings() -> None:
    english, german = (
        json.loads((TRANSLATIONS / f"{lang}.json").read_text()) for lang in ("en", "de")
    )
    assert _keys(english) - _keys(german) == set()
