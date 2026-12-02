"""Config flow for Arbeitszeit."""

from __future__ import annotations

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class ArbeitszeitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of Arbeitszeit (a single instance only)."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Create the entry; options come in later releases."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            return self.async_create_entry(title="Arbeitszeit", data={})
        return self.async_show_form(step_id="user")
