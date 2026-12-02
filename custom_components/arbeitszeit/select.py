"""Select: picks a recent session for the edit forms (last 14 days)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity

from .entity import ArbeitszeitEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SessionSelect(entry.runtime_data)])


class SessionSelect(ArbeitszeitEntity, SelectEntity):
    """The session `edit_session`, `delete_session` and `edit_einsatz` act on."""

    def __init__(self, runtime: Runtime) -> None:
        super().__init__(runtime, "session")

    @property
    def options(self) -> list[str]:
        return list(self.runtime.session_choices())

    @property
    def current_option(self) -> str | None:
        return self.runtime.selected_label()

    async def async_select_option(self, option: str) -> None:
        self.runtime.select_session(option)
