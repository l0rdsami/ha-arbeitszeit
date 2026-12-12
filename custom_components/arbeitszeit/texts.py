"""The integration's own texts in the language of the instance."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def translations(hass: HomeAssistant, category: str) -> dict[str, str]:
    """The texts of `category` ("common", "exceptions") by their key."""
    texts = await async_get_translations(hass, hass.config.language, category, [DOMAIN])
    prefix = f"component.{DOMAIN}.{category}."
    return {k.removeprefix(prefix): v for k, v in texts.items()}


def fill(template: str, placeholders: dict[str, Any] | None) -> str:
    """`template` with its placeholders; a missing one leaves it as it is."""
    try:
        return template.format(**(placeholders or {}))
    except KeyError, IndexError:
        return template


async def refusal(hass: HomeAssistant, err: Exception) -> str | None:
    """The message of a refusal in the user's language (None: no translation)."""
    key = getattr(err, "translation_key", None)
    template = (await translations(hass, "exceptions")).get(f"{key}.message")
    if not key or template is None:
        return None
    return fill(template, getattr(err, "translation_placeholders", None))
