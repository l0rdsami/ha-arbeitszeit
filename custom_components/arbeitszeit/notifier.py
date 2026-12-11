"""The review question on the phone (IMPLEMENTATION §5.5, §7.4).

With a notification script in the options the integration asks itself after every
detected session: „Stimmt“, „Stimmt nicht“, „Korrigieren“. It answers the taps of
those buttons, tells the phone when an answer is refused and clears the question
as soon as the review has left the open list, however it was answered.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.translation import async_get_translations

from .const import (
    DOMAIN,
    OPT_FORM,
    OPT_NOTIFY,
    OPT_NOTIFY_PERSONS,
    OPT_NOTIFY_SCRIPT,
    SIGNAL_UPDATED,
)

if TYPE_CHECKING:
    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

REVIEW_EVENT = "arbeitszeit_shadow_review"
TAP_EVENT = "mobile_app_notification_action"
PREFIX = "ARBEITSZEIT_REVIEW_"
ANSWERS = {"OK": "confirm", "NO": "reject"}
TESTER = "/developer-tools/action"  # without a form: run review_shadow by hand
GENERIC = "Die Prüfung wurde abgelehnt."


def _tag(session_id: str) -> str:
    return f"arbeitszeit_review_{session_id}"


def notify_script(entry: ArbeitszeitConfigEntry) -> str | None:
    """The script every notification goes through; None = notifications are off."""
    options = entry.options
    if not options.get(OPT_NOTIFY, True):
        return None
    return options.get(OPT_NOTIFY_SCRIPT) or None


def notify_persons(entry: ArbeitszeitConfigEntry) -> list[str]:
    """Who is told: the chosen persons, else the configured person."""
    chosen = list(entry.options.get(OPT_NOTIFY_PERSONS) or [])
    person = entry.options.get("person")
    return chosen or ([person] if person else [])


def script_service(hass: HomeAssistant, entity_id: str) -> str:
    """The service of a script is named after its config key, not its entity id.

    The entity id can be renamed in the UI; the registry's `unique_id` stays the
    key. An entity that is not in the registry is called by its object id.
    """
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and entry.unique_id:
        return entry.unique_id
    return entity_id.partition(".")[2]


SEND_TIMEOUT = 60  # seconds a send may wait for the end of the script's run
_LOCK = f"{DOMAIN}_notify_lock"


async def async_send(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    title: str,
    message: str,
    data: dict[str, Any] | None = None,
) -> bool:
    """Run the notify script with `persons`, `title`, `message` and `data`.

    The script is called as its own service, `script.<id>`, and the call waits for
    the end of the run (`script.turn_on` returns when it has started, and a script
    of mode `single` drops a second run that starts meanwhile). So that two sends
    never overlap, one lock serialises every send of the integration.

    False when there is no script (the caller may fall back) or it failed.
    """
    script = notify_script(entry)
    if script is None:
        return False
    lock = hass.data.setdefault(_LOCK, asyncio.Lock())
    try:
        async with lock, asyncio.timeout(SEND_TIMEOUT):
            await hass.services.async_call(
                "script",
                script_service(hass, script),
                {
                    "persons": notify_persons(entry),
                    "title": title,
                    "message": message,
                    "data": data or {},
                },
                blocking=True,
            )
    except HomeAssistantError as err:
        _LOGGER.warning("Notification through %s failed: %s", script, err)
        return False
    except TimeoutError:
        _LOGGER.warning(
            "Notification through %s did not finish within %s s", script, SEND_TIMEOUT
        )
        return False
    return True


def spawn_send(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    coro: Coroutine[Any, Any, Any],
    name: str,
) -> None:
    """A send runs in the background, so nothing waits for it, not the engine."""
    entry.async_create_background_task(hass, coro, f"arbeitszeit send {name}")


def spawn_clear(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry, coro: Coroutine[Any, Any, Any]
) -> None:
    """A clear is an entry task: an unload waits for it instead of cancelling it.

    (A cancelled clear would leave the answered question on the phone.)
    """
    entry.async_create_task(hass, coro, "arbeitszeit send clear question")


class Notifier:
    """Sends the question, answers the taps, clears what was answered."""

    def __init__(
        self, hass: HomeAssistant, entry: ArbeitszeitConfigEntry, runtime: Runtime
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.runtime = runtime
        self._known: set[str] = set()
        self._unsubs: list[Callable[[], None]] = []

    @property
    def active(self) -> bool:
        return notify_script(self.entry) is not None

    def start(self) -> None:
        # what is open now was asked before (or never will be): not again
        self._known = self._open_ids()
        self._unsubs = [
            self.hass.bus.async_listen(REVIEW_EVENT, self._on_review),
            self.hass.bus.async_listen(TAP_EVENT, self._on_tap),
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._on_update),
        ]

    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    def _open_ids(self) -> set[str]:
        return {r["id"] for r in self.runtime.open_reviews()}

    # -- sending ---------------------------------------------------------------

    async def _send(self, message: str, data: dict[str, Any]) -> None:
        await async_send(self.hass, self.entry, "Arbeitszeit", message, data)

    def _spawn(self, message: str, data: dict[str, Any], name: str) -> None:
        spawn_send(self.hass, self.entry, self._send(message, data), name)

    def _clear(self, session_id: str) -> None:
        if self.active:
            spawn_clear(
                self.hass,
                self.entry,
                self._send("clear_notification", {"tag": _tag(session_id)}),
            )

    @callback
    def _on_review(self, event: Event) -> None:
        if not self.active:
            return
        session_id = event.data["session_id"]
        self._known.add(session_id)
        form = self.entry.options.get(OPT_FORM)
        fix: dict[str, str] = {
            "action": f"{PREFIX}FIX_{session_id}",
            "title": "Korrigieren",
            "uri": f"entityId:{form}" if form else TESTER,
        }
        self._spawn(
            event.data["text"],
            {
                "tag": _tag(session_id),
                "channel": "Arbeitszeit",
                "actions": [
                    {"action": f"{PREFIX}OK_{session_id}", "title": "Stimmt"},
                    {"action": f"{PREFIX}NO_{session_id}", "title": "Stimmt nicht"},
                    fix,
                ],
            },
            "arbeitszeit ask",
        )

    # -- clearing --------------------------------------------------------------

    @callback
    def _on_update(self) -> None:
        now = self._open_ids()
        gone = self._known - now
        self._known = (self._known & now) | now
        for session_id in sorted(gone):
            self._clear(session_id)

    # -- the taps --------------------------------------------------------------

    @callback
    def _on_tap(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        if not self.active or not action.startswith(PREFIX):
            return
        kind, _, session_id = action.removeprefix(PREFIX).partition("_")
        if kind not in ANSWERS:  # „Korrigieren“ opens the form, nothing to answer
            return
        self.entry.async_create_task(
            self.hass, self._answer(session_id, ANSWERS[kind]), "arbeitszeit answer"
        )

    async def _answer(self, session_id: str, decision: str) -> None:
        if session_id not in self._open_ids():
            self._clear(session_id)  # answered elsewhere: only take the question away
            return
        try:
            await self.runtime.review_shadow(session_id, decision, None, None)
        except HomeAssistantError as err:
            self._spawn(
                f"Nicht übernommen: {await self._reason(err)}",
                {"channel": "Arbeitszeit"},
                "refusal",
            )
        # on success the open list changes and `_on_update` clears the question

    async def _reason(self, err: HomeAssistantError) -> str:
        """The text of the refusal in the language of the instance."""
        key = getattr(err, "translation_key", None)
        if not isinstance(err, ServiceValidationError) or not key:
            return GENERIC
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "exceptions", [DOMAIN]
        )
        message = texts.get(f"component.{DOMAIN}.exceptions.{key}.message")
        if not message:
            return GENERIC
        try:
            return message.format(**(err.translation_placeholders or {}))
        except KeyError, IndexError:
            return message
