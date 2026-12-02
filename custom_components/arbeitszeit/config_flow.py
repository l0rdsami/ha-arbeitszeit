"""Config flow for Arbeitszeit."""

from __future__ import annotations

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class ArbeitszeitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of Arbeitszeit (single instance, see manifest)."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Confirm and create the entry; options come in later releases."""
        if user_input is not None:
            return self.async_create_entry(title="Arbeitszeit", data={})
        return self.async_show_form(step_id="user")
