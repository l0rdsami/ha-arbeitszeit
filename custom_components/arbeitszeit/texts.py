from typing import TYPE_CHECKING, Any

from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN
from .core.model import AbsenceKind

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
ABSENCE_LABELS = {
    AbsenceKind.URLAUB: "Urlaub",
    AbsenceKind.KRANK: "Krank",
    AbsenceKind.GLEITTAG: "Gleittag",
    AbsenceKind.BUEROTAG: "Bürotag",
    AbsenceKind.SONSTIGES: "Sonstiges",
}


async def translations(hass: HomeAssistant, category: str) -> dict[str, str]:
    texts = await async_get_translations(hass, hass.config.language, category, [DOMAIN])
    prefix = f"component.{DOMAIN}.{category}."
    return {k.removeprefix(prefix): v for k, v in texts.items()}


def fill(template: str, placeholders: dict[str, Any] | None) -> str:
    try:
        return template.format(**(placeholders or {}))
    except KeyError, IndexError:
        return template


async def refusal(hass: HomeAssistant, err: Exception) -> str | None:
    key = getattr(err, "translation_key", None)
    template = (await translations(hass, "exceptions")).get(f"{key}.message")
    if not key or template is None:
        return None
    return fill(template, getattr(err, "translation_placeholders", None))
