from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    OPT_FORM,
    OPT_NOTIFY,
    OPT_NOTIFY_PERSONS,
    OPT_NOTIFY_SCRIPT,
    SIGNAL_UPDATED,
)
from .core.model import TrackerState
from .core.tracker import ActionKind
from .texts import refusal

if TYPE_CHECKING:
    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

REVIEW_EVENT = "arbeitszeit_shadow_review"
TAP_EVENT = "mobile_app_notification_action"
PREFIX = "ARBEITSZEIT_REVIEW_"
ANSWERS = {"OK": "confirm", "NO": "reject"}
TESTER = "/developer-tools/action"
GENERIC = "Die Prüfung wurde abgelehnt."

LIVE_PREFIX = "ARBEITSZEIT_"
SESSION_TAG = "arbeitszeit_session"
QUESTION_TAG = "arbeitszeit_frage"
LIVE_ACTIONS = {
    "STOP_LEFT": ActionKind.STOP_LEFT,
    "STOP_NOW": ActionKind.STOP_NOW,
    "CONTINUE": ActionKind.CONTINUE,
    "STOP": ActionKind.STOP,
    "DISCARD": ActionKind.DISCARD,
    "EINSATZ_ENDED": ActionKind.EINSATZ_ENDED,
}
BREAK_ACTIONS = {
    "BREAK_DEDUCT_": ActionKind.BREAK_DEDUCT,
    "BREAK_KEEP_": ActionKind.BREAK_KEEP,
}
LIVE_EVENTS = ("started", "left_desk", "resumed", "break_question")
EINSATZ_TAG = "arbeitszeit_einsatz"
EINSATZ_EVENTS = ("einsatz_started", "einsatz_ended", "einsatz_check")
NOT_OPEN = "Die Frage ist nicht mehr offen."


def _tag(session_id: str) -> str:
    return f"arbeitszeit_review_{session_id}"


def notify_script(entry: ArbeitszeitConfigEntry) -> str | None:
    options = entry.options
    if not options.get(OPT_NOTIFY, True):
        return None
    return options.get(OPT_NOTIFY_SCRIPT) or None


def notify_persons(entry: ArbeitszeitConfigEntry) -> list[str]:
    chosen = list(entry.options.get(OPT_NOTIFY_PERSONS) or [])
    person = entry.options.get("person")
    return chosen or ([person] if person else [])


def script_service(hass: HomeAssistant, entity_id: str) -> str:
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and entry.unique_id:
        return entry.unique_id
    return entity_id.partition(".")[2]


SEND_TIMEOUT = 60
_LOCK = f"{DOMAIN}_notify_lock"


async def async_send(
    hass: HomeAssistant,
    entry: ArbeitszeitConfigEntry,
    title: str,
    message: str,
    data: dict[str, Any] | None = None,
) -> bool:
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
    entry.async_create_background_task(hass, coro, f"arbeitszeit send {name}")


def spawn_clear(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry, coro: Coroutine[Any, Any, Any]
) -> None:
    entry.async_create_task(hass, coro, "arbeitszeit send clear question")


class Notifier:
    def __init__(
        self, hass: HomeAssistant, entry: ArbeitszeitConfigEntry, runtime: Runtime
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.runtime = runtime
        self._known: set[str] = set()
        self._session_up = False
        self._question_up = False
        self._question_shows: str | None = None
        self._session_sent = False
        self._einsatz_up = False
        self._unsubs: list[Callable[[], None]] = []

    @property
    def active(self) -> bool:
        return notify_script(self.entry) is not None

    def start(self) -> None:
        self._known = self._open_ids()
        self._remember_live()
        self._unsubs = [
            self.hass.bus.async_listen(REVIEW_EVENT, self._on_review),
            self.hass.bus.async_listen(TAP_EVENT, self._on_tap),
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._on_update),
            *(
                self.hass.bus.async_listen(f"arbeitszeit_{name}", self._on_live)
                for name in (*LIVE_EVENTS, *EINSATZ_EVENTS)
            ),
        ]

    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    def _open_ids(self) -> set[str]:
        return {r["id"] for r in self.runtime.open_reviews()}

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

    @callback
    def _on_update(self) -> None:
        self._clear_settled()
        now = self._open_ids()
        gone = self._known - now
        self._known = (self._known & now) | now
        for session_id in sorted(gone):
            self._clear(session_id)

    @callback
    def _on_tap(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        if not self.active:
            return
        if not action.startswith(PREFIX):
            if action.startswith(LIVE_PREFIX):
                self._on_live_tap(action.removeprefix(LIVE_PREFIX))
            return
        kind, _, session_id = action.removeprefix(PREFIX).partition("_")
        if kind not in ANSWERS:
            return
        self.entry.async_create_task(
            self.hass, self._answer(session_id, ANSWERS[kind]), "arbeitszeit answer"
        )

    async def _answer(self, session_id: str, decision: str) -> None:
        if session_id not in self._open_ids():
            self._clear(session_id)
            return
        try:
            await self.runtime.review_shadow(session_id, decision, None, None)
        except HomeAssistantError as err:
            self._spawn(
                f"Nicht übernommen: {await self._reason(err)}",
                {"channel": "Arbeitszeit"},
                "refusal",
            )

    async def _reason(self, err: HomeAssistantError) -> str:
        if not isinstance(err, ServiceValidationError):
            return GENERIC
        return await refusal(self.hass, err) or GENERIC

    def _local(self, moment: datetime) -> str:
        return dt_util.as_local(moment).strftime("%H:%M")

    def _moment(self, value: Any) -> datetime | None:
        return dt_util.parse_datetime(value) if isinstance(value, str) else None

    @callback
    def _on_live(self, event: Event) -> None:
        if not self.active:
            return
        name = event.event_type.removeprefix("arbeitszeit_")
        if name == "started":
            self._send_session()
        elif name == "left_desk":
            since = self._moment(event.data.get("since"))
            self._send_session(away_since=since)
            if since is not None:
                self._ask_to_stop(since)
        elif name == "resumed":
            self._send_session()
        elif name == "break_question":
            self._ask_break(event.data)
        elif name == "einsatz_started":
            self._einsatz_started(event.data)
        elif name == "einsatz_check":
            self._einsatz_check()
        elif name == "einsatz_ended":
            self._einsatz_ended(event.data)

    def _einsatz(self, message: str, actions: list[dict[str, str]], name: str) -> None:
        data: dict[str, Any] = {"tag": EINSATZ_TAG, "channel": "Arbeitszeit"}
        if actions:
            data["actions"] = actions
        self._spawn(message, data, name)

    def _einsatz_started(self, data: Any) -> None:
        since = self._moment(data.get("alarm_at"))
        self._einsatz_up = True
        when = f" seit {self._local(since)}" if since is not None else ""
        self._einsatz(f"Einsatz erkannt{when}", [], "arbeitszeit einsatz started")

    def _einsatz_check(self) -> None:
        self._einsatz_up = True
        self._einsatz(
            "Einsatz läuft noch?",
            [{"action": f"{LIVE_PREFIX}EINSATZ_ENDED", "title": "Beendet (jetzt)"}],
            "arbeitszeit einsatz check",
        )

    def _einsatz_ended(self, data: Any) -> None:
        session = next(
            (s for s in self.runtime.data.sessions if s.id == data.get("session_id")),
            None,
        )
        if not self._einsatz_up and not (session is not None and session.confirmed):
            return
        self._einsatz_up = False
        end = self._moment(data.get("end"))
        span = ""
        if end is not None:
            span = f": {self._local(session.start)}\N{EN DASH}" if session else ": bis "
            span += self._local(end)
        self._einsatz(f"Einsatz beendet{span}", [], "arbeitszeit einsatz ended")

    def _send_session(self, away_since: datetime | None = None) -> None:
        session = self.runtime.open_work()
        if session is None:
            return
        text = f"Arbeitszeit läuft seit {self._local(session.start)}"
        worked = self.runtime.today_worked()
        if worked >= timedelta(minutes=1):
            minutes = int(worked.total_seconds() // 60)
            text += f" · heute bisher {minutes // 60}:{minutes % 60:02d} h"
        if away_since is not None:
            text += f" · Weg seit {self._local(away_since)}"
        self._session_up = self._session_sent = True
        self._spawn(
            text,
            {
                "tag": SESSION_TAG,
                "channel": "Arbeitszeit",
                "importance": "low",
                "sticky": True,
                "persistent": True,
                "chronometer": True,
                "when": int(session.start.timestamp()),
                "actions": [
                    {"action": f"{LIVE_PREFIX}STOP", "title": "Stoppen"},
                    {"action": f"{LIVE_PREFIX}DISCARD", "title": "Stimmt nicht"},
                ],
            },
            "arbeitszeit session",
        )

    def _ask_to_stop(self, since: datetime) -> None:
        when = self._local(since)
        self._question_up = True
        self._question_shows = "stop"
        self._spawn(
            f"Weg seit {when}. Arbeitszeit beenden?",
            {
                "tag": QUESTION_TAG,
                "channel": "Arbeitszeit",
                "actions": [
                    {
                        "action": f"{LIVE_PREFIX}STOP_LEFT",
                        "title": f"Als ich gegangen bin ({when})",
                    },
                    {"action": f"{LIVE_PREFIX}STOP_NOW", "title": "Jetzt"},
                    {"action": f"{LIVE_PREFIX}CONTINUE", "title": "Weiterarbeiten"},
                ],
            },
            "arbeitszeit ask stop",
        )

    def _ask_break(self, data: Any) -> None:
        start, end = self._moment(data.get("start")), self._moment(data.get("end"))
        if start is None or end is None:
            return
        self._ask_break_of(str(data["break_id"]), start, end)

    def _ask_break_of(self, break_id: str, start: datetime, end: datetime) -> None:
        minutes = round((end - start).total_seconds() / 60)
        self._question_up = True
        self._question_shows = break_id
        self._spawn(
            f"Pause {self._local(start)}\N{EN DASH}{self._local(end)}"
            f" ({minutes} min) abziehen?",
            {
                "tag": QUESTION_TAG,
                "channel": "Arbeitszeit",
                "actions": [
                    {
                        "action": f"{LIVE_PREFIX}BREAK_DEDUCT_{break_id}",
                        "title": "Ja, abziehen",
                    },
                    {
                        "action": f"{LIVE_PREFIX}BREAK_KEEP_{break_id}",
                        "title": "Nein, war Arbeit",
                    },
                ],
            },
            "arbeitszeit ask break",
        )

    def _remember_live(self) -> None:
        engine = self.runtime.engine
        snap = self.runtime.data.snapshot
        if engine is None or snap is None:
            return
        real = {s.id for s in self.runtime.data.sessions}
        self._einsatz_up = snap.einsatz.check_pending or any(
            c.confirmed and c.ended_at is None for c in snap.calls
        )
        self._session_up = snap.open_session_id in real
        asking = snap.state is TrackerState.ASKING and snap.open_session_id in real
        self._question_up = bool(snap.pending_breaks) or asking
        self._question_shows = (
            "stop" if asking else next(iter(snap.pending_breaks), None)
        )

    def resume_live(self) -> None:
        self._clear_settled()
        if not self.active:
            return
        if self._wanted_session() and not self._session_sent:
            self._send_session(self._away_since())
        if self._asking() and not self._question_up:
            since = self._away_since()
            if since is not None:
                self._ask_to_stop(since)

    def _away_since(self) -> datetime | None:
        engine = self.runtime.engine
        if engine is not None and engine.snapshot.state in (
            TrackerState.AWAY,
            TrackerState.ASKING,
        ):
            return engine.snapshot.away_since
        return None

    def _wanted_session(self) -> bool:
        engine = self.runtime.engine
        return engine is not None and engine.tracks_real_session

    def _asking(self) -> bool:
        engine = self.runtime.engine
        return (
            engine is not None
            and engine.snapshot.state is TrackerState.ASKING
            and engine.tracks_real_session
        )

    def _pending_breaks(self) -> list[Any]:
        engine = self.runtime.engine
        if engine is None:
            return []
        waiting = set(engine.snapshot.pending_breaks)
        found = [
            b for s in self.runtime.data.sessions for b in s.breaks if b.id in waiting
        ]
        return sorted(found, key=lambda b: b.start)

    def _clear_settled(self) -> None:
        if self._session_up and not self._wanted_session():
            self._session_up = False
            self._clear_tag(SESSION_TAG)
        elif not self._session_up and self._session_sent and self._wanted_session():
            self._send_session(self._away_since())
        if not self._question_up:
            return
        pending = self._pending_breaks()
        shows = self._question_shows
        if shows == "stop":
            if self._asking():
                return
        elif (
            shows is not None and any(b.id == shows for b in pending)
        ) or self._asking():
            return
        if pending:
            oldest = pending[0]
            self._ask_break_of(oldest.id, oldest.start, oldest.end)
        else:
            self._question_up = False
            self._question_shows = None
            self._clear_tag(QUESTION_TAG)

    def _clear_tag(self, tag: str) -> None:
        if self.active:
            spawn_clear(
                self.hass,
                self.entry,
                self._send("clear_notification", {"tag": tag}),
            )

    def _on_live_tap(self, action: str) -> None:
        engine = self.runtime.engine
        kind: ActionKind | None = LIVE_ACTIONS.get(action)
        break_id: str | None = None
        if kind is None:
            for prefix, break_kind in BREAK_ACTIONS.items():
                if action.startswith(prefix):
                    kind, break_id = break_kind, action.removeprefix(prefix)
        if kind is None or engine is None:
            return
        self.entry.async_create_task(
            self.hass, self._live_answer(kind, break_id), "arbeitszeit live answer"
        )

    async def _live_answer(self, kind: ActionKind, break_id: str | None) -> None:
        engine = self.runtime.engine
        assert engine is not None
        stale = (
            engine.shadow
            and kind is not ActionKind.EINSATZ_ENDED
            and not (engine.tracks_real_session or engine.snapshot.pending_breaks)
        )
        if stale or not engine.user_action(kind, break_id):
            self._spawn(
                f"Nicht übernommen: {NOT_OPEN}", {"channel": "Arbeitszeit"}, "refusal"
            )
            return
        try:
            await self.runtime.store.async_save()
        except HomeAssistantError:
            _LOGGER.warning("Could not save the answer to the question")
