"""Optional calendar view of the sessions (PLAN §5, IMPLEMENTATION §7.1).

A view on the store, never a second copy: every event is a session, and an edit
made in the calendar goes through the same runtime operations (and so the same
validation) as the services. Events are created as work sessions; a call-out is
added with the `add_session` service.
"""

from __future__ import annotations

import functools
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.components.calendar import (
    CalendarEntity,
    CalendarEntityFeature,
    CalendarEvent,
)
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .core.model import DetectionMode, ReviewStatus, Session, SessionKind
from .entity import ArbeitszeitEntity, DetectionEntity, remove_stale
from .runtime import calendar_enabled

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

KEY = "calendar"
SHADOW_KEY = "shadow_calendar"
ONE_MINUTE = timedelta(minutes=1)
# HA's calendar trigger polls 15 minutes ahead; its windows run a little longer
# when a poll is late, so anything up to twice that counts as trigger-sized.
TRIGGER_SPAN = timedelta(minutes=30)
UNCONFIRMED = "einsatz_unconfirmed"
DEFAULT_TITLES = {
    SessionKind.WORK.value: "Work",
    SessionKind.EINSATZ.value: "Call-out",
    UNCONFIRMED: "Call-out (unconfirmed)",
}


def title_of(session: Session, titles: dict[str, str]) -> str:
    """A call that was not confirmed (yet) says so in the calendar."""
    if session.kind is SessionKind.EINSATZ and not session.confirmed:
        return titles[UNCONFIRMED]
    return titles[session.kind.value]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    engine = entry.runtime_data.engine
    if engine is not None and engine.mode is DetectionMode.SHADOW:
        _fix_doubled_id(hass, entry)
        async_add_entities([ShadowCalendar(entry.runtime_data)])
    else:
        remove_stale(hass, entry, "calendar", (SHADOW_KEY,))
    if calendar_enabled(entry):
        async_add_entities([SessionCalendar(entry.runtime_data)])
        return
    # Option off: the entity goes away, the data stays.
    registry = er.async_get(hass)
    if existing := registry.async_get_entity_id(
        "calendar", DOMAIN, f"{entry.entry_id}_{KEY}"
    ):
        registry.async_remove(existing)


OLD_SHADOW_ID = "calendar.arbeitszeit_arbeitszeit_erkennung"
NEW_SHADOW_ID = "calendar.arbeitszeit_erkennung"


def _fix_doubled_id(hass: HomeAssistant, entry: ArbeitszeitConfigEntry) -> None:
    """Early installs got `calendar.arbeitszeit_arbeitszeit_erkennung`.

    HA never renames an existing entity when its name changes, so the registry
    entry is renamed here, but only if it still has the generated ID (the user did
    not choose one) and the new ID is free.
    """
    registry = er.async_get(hass)
    current = registry.async_get_entity_id(
        "calendar", DOMAIN, f"{entry.entry_id}_{SHADOW_KEY}"
    )
    if current == OLD_SHADOW_ID and registry.async_get(NEW_SHADOW_ID) is None:
        registry.async_update_entity(current, new_entity_id=NEW_SHADOW_ID)


def _unsupported() -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key="calendar_event_unsupported"
    )


def _german(method):
    """HA's calendar handlers send `str(error)`, which is English: re-raise the
    integration's validation errors with the message in the user's language."""

    @functools.wraps(method)
    async def wrapper(self, *args: Any, **kwargs: Any):
        try:
            return await method(self, *args, **kwargs)
        except ServiceValidationError as err:
            raise await self._localised(err) from err

    return wrapper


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
        self._language: str | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._language = self.hass.config.language
        self._titles = await self._load_titles()

    async def _localised(self, err: ServiceValidationError) -> HomeAssistantError:
        """`err` with its message in the user's language, placeholders filled."""
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "exceptions", [DOMAIN]
        )
        template = texts.get(
            f"component.{DOMAIN}.exceptions.{err.translation_key}.message"
        )
        if template is None:
            return HomeAssistantError(str(err))
        try:
            return HomeAssistantError(
                template.format(**(err.translation_placeholders or {}))
            )
        except KeyError, IndexError:
            return HomeAssistantError(template)

    # -- reading ---------------------------------------------------------

    async def _load_titles(self) -> dict[str, str]:
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common."
        return {
            key: texts.get(f"{prefix}event_{key}", default)
            for key, default in DEFAULT_TITLES.items()
        }

    def _event(
        self,
        session: Session,
        titles: dict[str, str],
        now: datetime,
        window: tuple[datetime, datetime],
    ) -> CalendarEvent:
        # An open session is listed up to now. For a trigger-sized window that
        # reaches into the future it is still going on, so it ends beyond the
        # window: otherwise HA's calendar trigger sees an `end` at every poll.
        # Day, week and month views keep "up to now" (no bar to the screen edge).
        end = session.end or max(now, session.start + ONE_MINUTE)
        first, last = window
        if session.end is None and last > now and last - first <= TRIGGER_SPAN:
            end = last + ONE_MINUTE
        return CalendarEvent(
            start=dt_util.as_local(session.start),
            end=dt_util.as_local(end),
            summary=title_of(session, titles),
            description=session.note or None,
            uid=session.id,
        )

    def _events(
        self, titles: dict[str, str], window: tuple[datetime, datetime]
    ) -> list[CalendarEvent]:
        now = dt_util.now()
        events = [
            self._event(s, titles, now, window) for s in self.runtime.data.sessions
        ]
        return sorted(events, key=lambda e: (e.start, e.summary))

    @property
    def event(self) -> CalendarEvent | None:
        """The session in progress, else the next one (state `on` / `off`)."""
        now = dt_util.now()
        events = self._events(self._titles, (now, now + ONE_MINUTE))
        current = [e for e in events if e.start <= now < e.end]
        if current:
            return current[0]
        upcoming = [e for e in events if e.start > now]
        return upcoming[0] if upcoming else None

    @callback
    def _refresh(self) -> None:
        if self._language != self.hass.config.language:
            # titles come in the user's language: reload them, then write
            self.hass.async_create_task(self._reload_titles())
            return
        self.async_write_ha_state()

    async def _reload_titles(self) -> None:
        self._language = self.hass.config.language
        self._titles = await self._load_titles()
        self.async_write_ha_state()

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        titles = await self._load_titles()
        return [
            e
            for e in self._events(titles, (start_date, end_date))
            if e.start < end_date and e.end > start_date
        ]

    # -- editing: the same operations as the services ---------------------

    @_german
    async def async_create_event(self, **kwargs: Any) -> None:
        if kwargs.get("rrule"):
            raise _unsupported()
        await self.runtime.add_span(
            _moment(kwargs["dtstart"]),
            _moment(kwargs["dtend"]),
            SessionKind.WORK,
            kwargs.get("description") or "",
        )

    @_german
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
        if current is not None:
            titles = await self._load_titles()
            shown = title_of(current, titles)
            if event.get("summary", shown) != shown:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="calendar_title_fixed"
                )
            if current.end is None and end is not None:
                # a live window shows a running session ending after now; an end
                # at or before now would be an attempt to stop it
                if end <= dt_util.now():
                    raise ServiceValidationError(
                        translation_domain=DOMAIN, translation_key="calendar_open_end"
                    )
                end = None
        await self.runtime.edit_session(uid, start, end, event.get("description"))

    @_german
    async def async_delete_event(
        self,
        uid: str,
        recurrence_id: str | None = None,
        recurrence_range: str | None = None,
    ) -> None:
        await self.runtime.delete_session(uid)


class ShadowCalendar(DetectionEntity, CalendarEntity):
    """The detected sessions of shadow mode, with their review result.

    A view only: a detection is changed by reviewing it, not by editing it here.
    """

    _attr_supported_features = CalendarEntityFeature(0)

    def __init__(self, runtime: Runtime) -> None:
        super().__init__(runtime, SHADOW_KEY)

    async def _texts(self) -> dict[str, str]:
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common."
        wanted = {"detected": "Detected", **{s.value: s.value for s in ReviewStatus}}
        return {
            key: texts.get(f"{prefix}shadow_{key}", default)
            for key, default in wanted.items()
        }

    def _events(self, texts: dict[str, str], now: datetime) -> list[CalendarEvent]:
        events = [
            CalendarEvent(
                start=dt_util.as_local(shadow.session.start),
                end=dt_util.as_local(
                    shadow.session.end or max(now, shadow.session.start + ONE_MINUTE)
                ),
                summary=texts["detected"],
                description=texts[shadow.review.value],
                uid=shadow.session.id,
            )
            for shadow in self.runtime.data.shadow_sessions
        ]
        return sorted(events, key=lambda e: e.start)

    @property
    def event(self) -> CalendarEvent | None:
        now = dt_util.now()
        texts = self._cached or {}
        if not texts:
            return None
        events = self._events(texts, now)
        current = [e for e in events if e.start <= now < e.end]
        upcoming = [e for e in events if e.start > now]
        return (current or upcoming or [None])[0]

    _cached: dict[str, str] | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._cached = await self._texts()

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        texts = await self._texts()
        return [
            e
            for e in self._events(texts, dt_util.now())
            if e.start < end_date and e.end > start_date
        ]
