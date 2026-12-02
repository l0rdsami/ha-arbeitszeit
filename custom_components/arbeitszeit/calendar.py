"""Optional calendar view of the sessions (PLAN §5, IMPLEMENTATION §7.1).

A view on the store, never a second copy: every event is a session, and an edit
made in the calendar goes through the same runtime operations (and so the same
validation) as the services. Events are created as work sessions; a call-out is
added with the `add_session` service.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.calendar import (
    CalendarEntity,
    CalendarEntityFeature,
    CalendarEvent,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from . import calendar_enabled
from .const import DOMAIN
from .core.model import Session, SessionKind
from .entity import ArbeitszeitEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

KEY = "calendar"
ONE_MINUTE = timedelta(minutes=1)
DEFAULT_TITLES = {SessionKind.WORK: "Work", SessionKind.EINSATZ: "Call-out"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    if calendar_enabled(entry):
        async_add_entities([SessionCalendar(entry.runtime_data)])
        return
    # Option off: the entity goes away, the data stays.
    registry = er.async_get(hass)
    if existing := registry.async_get_entity_id(
        "calendar", DOMAIN, f"{entry.entry_id}_{KEY}"
    ):
        registry.async_remove(existing)


def _unsupported() -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key="calendar_event_unsupported"
    )


def _moment(value: Any) -> datetime:
    """A start or end from the calendar; all-day values are no work session."""
    if isinstance(value, datetime):
        return value
    raise _unsupported()


class SessionCalendar(ArbeitszeitEntity, CalendarEntity):
    _attr_name = None  # named after the device: calendar.arbeitszeit
    _attr_supported_features = (
        CalendarEntityFeature.CREATE_EVENT
        | CalendarEntityFeature.DELETE_EVENT
        | CalendarEntityFeature.UPDATE_EVENT
    )

    def __init__(self, runtime: Runtime) -> None:
        super().__init__(runtime, KEY)
        self._titles = dict(DEFAULT_TITLES)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._titles = await self._load_titles()

    # -- reading ---------------------------------------------------------

    async def _load_titles(self) -> dict[SessionKind, str]:
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common."
        return {
            kind: texts.get(f"{prefix}event_{kind.value}", default)
            for kind, default in DEFAULT_TITLES.items()
        }

    def _event(
        self,
        session: Session,
        titles: dict[SessionKind, str],
        now: datetime,
        *,
        running: bool = False,
    ) -> CalendarEvent:
        # An open session is listed up to now (at least a minute, so it has a
        # length); as the current event it still runs, so it reaches past now.
        end = session.end or max(now, session.start + ONE_MINUTE)
        if running and session.end is None:
            end = max(end, now + ONE_MINUTE)
        return CalendarEvent(
            start=dt_util.as_local(session.start),
            end=dt_util.as_local(end),
            summary=titles[session.kind],
            description=session.note or None,
            uid=session.id,
        )

    def _events(
        self, titles: dict[SessionKind, str], *, running: bool = False
    ) -> list[CalendarEvent]:
        now = dt_util.now()
        events = [
            self._event(s, titles, now, running=running)
            for s in self.runtime.data.sessions
        ]
        return sorted(events, key=lambda e: (e.start, e.summary))

    @property
    def event(self) -> CalendarEvent | None:
        """The session in progress, else the next one (state `on` / `off`)."""
        now = dt_util.now()
        events = self._events(self._titles, running=True)
        current = [e for e in events if e.start <= now < e.end]
        if current:
            return current[0]
        upcoming = [e for e in events if e.start > now]
        return upcoming[0] if upcoming else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        return [
            e
            for e in self._events(await self._load_titles())
            if e.start < end_date and e.end > start_date
        ]

    # -- editing: the same operations as the services ---------------------

    async def async_create_event(self, **kwargs: Any) -> None:
        if kwargs.get("rrule"):
            raise _unsupported()
        await self.runtime.add_span(
            _moment(kwargs["dtstart"]),
            _moment(kwargs["dtend"]),
            SessionKind.WORK,
            kwargs.get("description") or "",
        )

    async def async_update_event(
        self,
        uid: str,
        event: dict[str, Any],
        recurrence_id: str | None = None,
        recurrence_range: str | None = None,
    ) -> None:
        if event.get("rrule"):
            raise _unsupported()
        current = next((s for s in self.runtime.data.sessions if s.id == uid), None)
        start = _moment(event["dtstart"]) if "dtstart" in event else None
        end = _moment(event["dtend"]) if "dtend" in event else None
        if current is not None and current.end is None:
            end = None  # the shown end is only "now": an open session stays open
        await self.runtime.edit_session(uid, start, end, event.get("description"))

    async def async_delete_event(
        self,
        uid: str,
        recurrence_id: str | None = None,
        recurrence_range: str | None = None,
    ) -> None:
        await self.runtime.delete_session(uid)
