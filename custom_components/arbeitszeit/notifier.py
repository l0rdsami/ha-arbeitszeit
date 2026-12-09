"""The review question on the phone (IMPLEMENTATION §5.5, §7.4).

With a notification target in the options the integration asks itself after every
detected session: „Stimmt“, „Stimmt nicht“, „Korrigieren“. It answers the taps of
those buttons, tells the phone when an answer is refused and clears the question
as soon as the review has left the open list, however it was answered.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN, OPT_FORM, OPT_NOTIFY, OPT_NOTIFY_TARGETS, SIGNAL_UPDATED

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
    def targets(self) -> list[str]:
        options = self.entry.options
        if not options.get(OPT_NOTIFY, True):
            return []
        return list(options.get(OPT_NOTIFY_TARGETS) or [])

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

    async def _send(self, data: dict[str, Any]) -> None:
        for service in self.targets:
            try:
                await self.hass.services.async_call(
                    "notify", service, data, blocking=True
                )
            except HomeAssistantError as err:
                _LOGGER.warning("Notification to notify.%s failed: %s", service, err)

    def _spawn(self, data: dict[str, Any], name: str) -> None:
        self.entry.async_create_task(self.hass, self._send(data), name)

    def _clear(self, session_id: str) -> None:
        if self.targets:
            self._spawn(
                {"message": "clear_notification", "data": {"tag": _tag(session_id)}},
                "arbeitszeit clear question",
            )

    @callback
    def _on_review(self, event: Event) -> None:
        if not self.targets:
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
            {
                "title": "Arbeitszeit",
                "message": event.data["text"],
                "data": {
                    "tag": _tag(session_id),
                    "channel": "Arbeitszeit",
                    "actions": [
                        {"action": f"{PREFIX}OK_{session_id}", "title": "Stimmt"},
                        {"action": f"{PREFIX}NO_{session_id}", "title": "Stimmt nicht"},
                        fix,
                    ],
                },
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
        if not self.targets or not action.startswith(PREFIX):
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
            await self._send(
                {
                    "title": "Arbeitszeit",
                    "message": f"Nicht übernommen: {await self._reason(err)}",
                    "data": {"channel": "Arbeitszeit"},
                }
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
