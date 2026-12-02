"""Config flow for Arbeitszeit."""

from __future__ import annotations

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN
from .store import async_archive, async_has_data


class ArbeitszeitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of Arbeitszeit (single instance, see manifest)."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Offer takeover if old data exists, otherwise confirm and create."""
        if user_input is None and await async_has_data(self.hass):
            return await self.async_step_reinstall()
        if user_input is not None:
            return self.async_create_entry(title="Arbeitszeit", data={})
        return self.async_show_form(step_id="user")

    async def async_step_reinstall(self, user_input=None) -> ConfigFlowResult:
        """Old data found: take it over or start fresh (archiving it)."""
        return self.async_show_menu(step_id="reinstall", menu_options=["keep", "fresh"])

    async def async_step_keep(self, user_input=None) -> ConfigFlowResult:
        """Take over the old data (nothing to do: the key is fixed)."""
        return self.async_create_entry(title="Arbeitszeit", data={})

    async def async_step_fresh(self, user_input=None) -> ConfigFlowResult:
        """Archive the old data as a backup and begin empty."""
        await async_archive(self.hass)
        return self.async_create_entry(title="Arbeitszeit", data={})
