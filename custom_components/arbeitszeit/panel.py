"""The sidebar panel „Arbeitszeit“ (a custom panel served from the integration).

The bundle in `frontend/` is built from the repository's `frontend/` sources and
committed, so a Marketplace install needs no build step.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.loader import async_get_integration

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

PANEL_PATH = "arbeitszeit"
STATIC_URL = f"/{DOMAIN}_static"
BUNDLE = "arbeitszeit.js"
FRONTEND_DIR = Path(__file__).parent / "frontend"
_STATIC_DONE = f"{DOMAIN}_static_registered"
_CARDS_URL = f"{DOMAIN}_cards_url"


async def _module_url(hass: HomeAssistant) -> str:
    integration = await async_get_integration(hass, DOMAIN)
    return f"{STATIC_URL}/{BUNDLE}?v={integration.version}"


async def _serve_bundle(hass: HomeAssistant) -> None:
    if getattr(hass, "http", None) is not None and not hass.data.get(_STATIC_DONE):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=False)]
        )
        hass.data[_STATIC_DONE] = True


async def async_register_cards(hass: HomeAssistant) -> None:
    """Serve the bundle and load it (it also defines the Lovelace cards) in every
    frontend session, once per HA run with the integration (not per entry), so a
    cards shows its own "not loaded" text while the entry is failed or disabled."""
    await _serve_bundle(hass)
    if frontend.DATA_EXTRA_MODULE_URL in hass.data and not hass.data.get(_CARDS_URL):
        url = await _module_url(hass)
        frontend.add_extra_js_url(hass, url)
        hass.data[_CARDS_URL] = url


async def async_register_panel(hass: HomeAssistant) -> None:
    """Serve the bundle (once per HA run) and add the sidebar entry."""
    await _serve_bundle(hass)
    module_url = await _module_url(hass)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_PATH,
        webcomponent_name="arbeitszeit-panel",
        sidebar_title="Arbeitszeit",
        sidebar_icon="mdi:briefcase-clock-outline",
        module_url=module_url,
        require_admin=False,
    )


def async_remove_panel(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False)
