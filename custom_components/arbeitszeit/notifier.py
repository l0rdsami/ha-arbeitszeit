from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from datetime import datetime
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


def _button(action: str, title: str, **extra: str) -> dict[str, str]:
    return {"action": action, "title": title, **extra}


class Notifier:
    def __init__(
        self, hass: HomeAssistant, entry: ArbeitszeitConfigEntry, runtime: Runtime
    ) -> None:
        self.hass, self.entry, self.runtime = hass, entry, runtime
        self._known: set[str] = set()
        self._session_up = self._session_sent = self._einsatz_up = False
        self._question_up = False
        self._question_shows: str | None = None
        self._unsubs: list[Callable[[], None]] = []

    @property
    def active(self) -> bool:
        return notify_script(self.entry) is not None

    @property
    def _engine(self):
        return self.runtime.engine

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

    def _push(
        self,
        name: str,
        message: str,
        tag: str | None = None,
        actions: list[dict[str, str]] | None = None,
        **extra: Any,
    ) -> None:
        data: dict[str, Any] = {"channel": "Arbeitszeit", **extra}
        if tag:
            data["tag"] = tag
        if actions:
            data["actions"] = actions
        spawn_send(self.hass, self.entry, self._send(message, data), name)

    def _clear_tag(self, tag: str) -> None:
        if self.active:
            spawn_clear(
                self.hass, self.entry, self._send("clear_notification", {"tag": tag})
            )

    def _refused(self, reason: str) -> None:
        self._push("refusal", f"Nicht übernommen: {reason}")

    @callback
    def _on_review(self, event: Event) -> None:
        if not self.active:
            return
        sid = event.data["session_id"]
        self._known.add(sid)
        form = self.entry.options.get(OPT_FORM)
        self._push(
            "arbeitszeit ask",
            event.data["text"],
            _tag(sid),
            [
                _button(f"{PREFIX}OK_{sid}", "Stimmt"),
                _button(f"{PREFIX}NO_{sid}", "Stimmt nicht"),
                _button(
                    f"{PREFIX}FIX_{sid}",
                    "Korrigieren",
                    uri=f"entityId:{form}" if form else TESTER,
                ),
            ],
        )

    @callback
    def _on_update(self) -> None:
        self._clear_settled()
        now = self._open_ids()
        gone, self._known = self._known - now, now
        for sid in sorted(gone):
            self._clear_tag(_tag(sid))

    @callback
    def _on_tap(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        if not self.active:
            return
        if not action.startswith(PREFIX):
            if action.startswith(LIVE_PREFIX):
                self._on_live_tap(action.removeprefix(LIVE_PREFIX))
            return
        kind, _, sid = action.removeprefix(PREFIX).partition("_")
        if kind in ANSWERS:
            self.entry.async_create_task(
                self.hass, self._answer(sid, ANSWERS[kind]), "arbeitszeit answer"
            )

    async def _answer(self, session_id: str, decision: str) -> None:
        if session_id not in self._open_ids():
            self._clear_tag(_tag(session_id))
            return
        try:
            await self.runtime.review_shadow(session_id, decision)
        except HomeAssistantError as err:
            reason = None
            if isinstance(err, ServiceValidationError):
                reason = await refusal(self.hass, err)
            self._refused(reason or GENERIC)

    @staticmethod
    def _local(moment: datetime) -> str:
        return dt_util.as_local(moment).strftime("%H:%M")

    @staticmethod
    def _moment(value: Any) -> datetime | None:
        return dt_util.parse_datetime(value) if isinstance(value, str) else None

    @callback
    def _on_live(self, event: Event) -> None:
        if not self.active:
            return
        data = event.data
        match event.event_type.removeprefix("arbeitszeit_"):
            case "started" | "resumed":
                self._send_session()
            case "left_desk":
                since = self._moment(data.get("since"))
                self._send_session(since)
                if since is not None:
                    self._ask_to_stop(since)
            case "break_question":
                start, end = (
                    self._moment(data.get("start")),
                    self._moment(data.get("end")),
                )
                if start is not None and end is not None:
                    self._ask_break(str(data["break_id"]), start, end)
            case "einsatz_started":
                since = self._moment(data.get("alarm_at"))
                self._einsatz_up = True
                when = f" seit {self._local(since)}" if since is not None else ""
                self._einsatz("started", f"Einsatz erkannt{when}")
            case "einsatz_check":
                self._einsatz_up = True
                self._einsatz(
                    "check",
                    "Einsatz läuft noch?",
                    [_button(f"{LIVE_PREFIX}EINSATZ_ENDED", "Beendet (jetzt)")],
                )
            case "einsatz_ended":
                self._einsatz_ended(data)

    def _einsatz(self, name: str, message: str, actions=None) -> None:
        self._push(f"arbeitszeit einsatz {name}", message, EINSATZ_TAG, actions)

    def _einsatz_ended(self, data: Any) -> None:
        sid = data.get("session_id")
        session = next((s for s in self.runtime.data.sessions if s.id == sid), None)
        if not self._einsatz_up and not (session is not None and session.confirmed):
            return
        self._einsatz_up = False
        end = self._moment(data.get("end"))
        span = ""
        if end is not None:
            span = f": {self._local(session.start)}\N{EN DASH}" if session else ": bis "
            span += self._local(end)
        self._einsatz("ended", f"Einsatz beendet{span}")

    def _send_session(self, away_since: datetime | None = None) -> None:
        session = self.runtime.open_work()
        if session is None:
            return
        text = f"Arbeitszeit läuft seit {self._local(session.start)}"
        minutes = int(self.runtime.today_worked().total_seconds() // 60)
        if minutes >= 1:
            text += f" · heute bisher {minutes // 60}:{minutes % 60:02d} h"
        if away_since is not None:
            text += f" · Weg seit {self._local(away_since)}"
        self._session_up = self._session_sent = True
        self._push(
            "arbeitszeit session",
            text,
            SESSION_TAG,
            [
                _button(f"{LIVE_PREFIX}STOP", "Stoppen"),
                _button(f"{LIVE_PREFIX}DISCARD", "Stimmt nicht"),
            ],
            importance="low",
            sticky=True,
            persistent=True,
            chronometer=True,
            when=int(session.start.timestamp()),
        )

    def _question(self, name: str, shows: str, message: str, actions: list) -> None:
        self._question_up, self._question_shows = True, shows
        self._push(f"arbeitszeit ask {name}", message, QUESTION_TAG, actions)

    def _ask_to_stop(self, since: datetime) -> None:
        when = self._local(since)
        self._question(
            "stop",
            "stop",
            f"Weg seit {when}. Arbeitszeit beenden?",
            [
                _button(f"{LIVE_PREFIX}STOP_LEFT", f"Als ich gegangen bin ({when})"),
                _button(f"{LIVE_PREFIX}STOP_NOW", "Jetzt"),
                _button(f"{LIVE_PREFIX}CONTINUE", "Weiterarbeiten"),
            ],
        )

    def _ask_break(self, break_id: str, start: datetime, end: datetime) -> None:
        minutes = round((end - start).total_seconds() / 60)
        self._question(
            "break",
            break_id,
            f"Pause {self._local(start)}\N{EN DASH}{self._local(end)}"
            f" ({minutes} min) abziehen?",
            [
                _button(f"{LIVE_PREFIX}BREAK_DEDUCT_{break_id}", "Ja, abziehen"),
                _button(f"{LIVE_PREFIX}BREAK_KEEP_{break_id}", "Nein, war Arbeit"),
            ],
        )

    def _remember_live(self) -> None:
        snap = self.runtime.data.snapshot
        if self._engine is None or snap is None:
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
        since = self._away_since()
        if self._asking() and not self._question_up and since is not None:
            self._ask_to_stop(since)

    def _away_since(self) -> datetime | None:
        engine = self._engine
        away = (TrackerState.AWAY, TrackerState.ASKING)
        if engine is not None and engine.snapshot.state in away:
            return engine.snapshot.away_since
        return None

    def _wanted_session(self) -> bool:
        return self._engine is not None and self._engine.tracks_real_session

    def _asking(self) -> bool:
        return (
            self._wanted_session()
            and self._engine.snapshot.state is TrackerState.ASKING
        )

    def _clear_settled(self) -> None:
        wanted = self._wanted_session()
        if self._session_up and not wanted:
            self._session_up = False
            self._clear_tag(SESSION_TAG)
        elif not self._session_up and self._session_sent and wanted:
            self._send_session(self._away_since())
        if not self._question_up or self._asking():
            return
        waiting = set(self._engine.snapshot.pending_breaks) if self._engine else set()
        pending = sorted(
            (
                b
                for s in self.runtime.data.sessions
                for b in s.breaks
                if b.id in waiting
            ),
            key=lambda b: b.start,
        )
        shows = self._question_shows
        if shows not in (None, "stop") and any(b.id == shows for b in pending):
            return
        if pending:
            self._ask_break(pending[0].id, pending[0].start, pending[0].end)
        else:
            self._question_up, self._question_shows = False, None
            self._clear_tag(QUESTION_TAG)

    def _on_live_tap(self, action: str) -> None:
        kind, break_id = LIVE_ACTIONS.get(action), None
        for prefix, break_kind in BREAK_ACTIONS.items():
            if kind is None and action.startswith(prefix):
                kind, break_id = break_kind, action.removeprefix(prefix)
        if kind is not None and self._engine is not None:
            self.entry.async_create_task(
                self.hass, self._live_answer(kind, break_id), "arbeitszeit live answer"
            )

    async def _live_answer(self, kind: ActionKind, break_id: str | None) -> None:
        engine = self._engine
        stale = (
            engine.shadow
            and kind is not ActionKind.EINSATZ_ENDED
            and not (engine.tracks_real_session or engine.snapshot.pending_breaks)
        )
        if stale or not engine.user_action(kind, break_id):
            self._refused(NOT_OPEN)
            return
        try:
            await self.runtime.store.async_save()
        except HomeAssistantError:
            _LOGGER.warning("Could not save the answer to the question")
