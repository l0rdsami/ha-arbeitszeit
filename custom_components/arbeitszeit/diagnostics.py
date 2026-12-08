"""Redacted diagnostics download. STUB."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from . import ArbeitszeitConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry
) -> dict[str, Any]:
    return {  # STUB
        "tracker": {"state": None},
        "calibration": {"base_w": None},
        "shadow": {"sessions": 0},
        "detection": {"signals": {"start_ok": None}},
        "detection_log": [],
    }
