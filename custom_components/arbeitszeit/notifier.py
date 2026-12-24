import asyncio
import logging
from collections.abc import Callable
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from . import report_texts
from .const import (
    DOMAIN,
    OPT_NOTIFY,
    OPT_NOTIFY_PERSONS,
    OPT_NOTIFY_SCRIPT,
    SIGNAL_UPDATED,
)
from .core.model import SessionKind, TrackerState
from .core.tracker import ActionKind
from .panel import PANEL_PATH
from .texts import WEEKDAYS

if TYPE_CHECKING:
    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

TAP_EVENT = "mobile_app_notification_action"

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
REPORT_TAG = "arbeitszeit_bericht"
MONTHLY_TAG = "arbeitszeit_monatsbericht"
REMINDER_TAG = "arbeitszeit_erinnerung"
REPORT_EVENTS = ("report", "booking_reminder")
BOOKING_PREFIX = "BOOKING_"
REMINDER_DONE = "REMINDER_DONE"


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
    if message != "clear_notification":
        panel = f"/{PANEL_PATH}"
        data = {**(data or {}), "clickAction": panel, "url": panel}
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
    name: str,
    message: str,
    data: dict[str, Any],
    title: str = "Arbeitszeit",
) -> None:
    entry.async_create_background_task(
        hass,
        async_send(hass, entry, title, message, data),
        f"arbeitszeit send {name}",
    )


def _button(action: str, title: str, **extra: str) -> dict[str, str]:
    return {"action": action, "title": title, **extra}


class Notifier:
    def __init__(
        self, hass: HomeAssistant, entry: ArbeitszeitConfigEntry, runtime: Runtime
    ) -> None:
        self.hass, self.entry, self.runtime = hass, entry, runtime
        self._session_up = self._session_sent = self._einsatz_up = False
        self._question_shows: str | None = None
        self._running_calls: set[str] = set()
        self._unsubs: list[Callable[[], None]] = []

    @property
    def active(self) -> bool:
        return notify_script(self.entry) is not None

    @property
    def _engine(self):
        return self.runtime.engine

    def start(self) -> None:
        self._remember_live()
        self._unsubs = [
            self.hass.bus.async_listen(TAP_EVENT, self._on_tap),
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._clear_settled),
            *(
                self.hass.bus.async_listen(f"arbeitszeit_{name}", self._on_live)
                for name in (*LIVE_EVENTS, *EINSATZ_EVENTS, *REPORT_EVENTS)
            ),
        ]

    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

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
        spawn_send(self.hass, self.entry, name, message, data)

    def _clear_tag(self, tag: str) -> None:
        if self.active:
            self.entry.async_create_task(
                self.hass,
                async_send(
                    self.hass,
                    self.entry,
                    "Arbeitszeit",
                    "clear_notification",
                    {"tag": tag},
                ),
                "arbeitszeit send clear question",
            )

    def _refused(self, reason: str) -> None:
        self._push("refusal", f"Nicht übernommen: {reason}")

    @callback
    def _on_tap(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        if self.active and action.startswith(LIVE_PREFIX):
            self._on_live_tap(
                action.removeprefix(LIVE_PREFIX), str(event.data.get("reply_text", ""))
            )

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
            case "report":
                self._report(data)
            case "booking_reminder":
                self._remind(data)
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
                    sticky=True,
                )
            case "einsatz_ended":
                self._einsatz_ended(data)

    def _report(self, data: Any) -> None:
        if data.get("type") == "monthly":
            self._push(
                "report monthly",
                report_texts.monthly(data),
                MONTHLY_TAG,
                [_button("URI", "CSV im Panel", uri=f"/{PANEL_PATH}")],
            )
            return
        today = dt_util.now().date()
        self._push(
            "report daily",
            report_texts.daily(data, today),
            REPORT_TAG,
            [self._reply_button(data["date"])],
        )

    @staticmethod
    def _reply_button(day: str) -> dict[str, str]:
        return _button(
            f"{LIVE_PREFIX}{BOOKING_PREFIX}{day}",
            "Gebuchte Stunden eintragen",
            behavior="textInput",
        )

    def _remind(self, data: Any) -> None:
        self._push(
            "reminder",
            report_texts.reminder(data),
            REMINDER_TAG,
            [
                _button(f"{LIVE_PREFIX}{REMINDER_DONE}", "Erledigt"),
                _button("URI", "Öffnen", uri=f"/{PANEL_PATH}"),
            ],
            sticky=True,
        )

    @staticmethod
    def _label(day: str) -> str:
        moment = date.fromisoformat(day)
        return f"{WEEKDAYS[moment.weekday()]} {moment:%d.%m.}"

    async def _book(self, day: str, text: str) -> None:
        try:
            moment = date.fromisoformat(day)
        except ValueError:
            return
        try:
            await self.runtime.set_booking(moment, text)
        except ServiceValidationError:
            self._push(
                "booking refused",
                f"Nicht übernommen für {self._label(day)}: \u201e{text}\u201c ist keine"
                " Stundenangabe (z. B. 7:30 oder 7,5, höchstens 24:00).",
                REPORT_TAG,
                [self._reply_button(day)],
            )
        except HomeAssistantError:
            _LOGGER.warning("Could not save the booked hours")

    def _einsatz(self, name: str, message: str, actions=None, **extra: Any) -> None:
        self._push(
            f"arbeitszeit einsatz {name}", message, EINSATZ_TAG, actions, **extra
        )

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
        self._question_shows = shows
        self._push(
            f"arbeitszeit ask {name}", message, QUESTION_TAG, actions, sticky=True
        )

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

    @staticmethod
    def _einsatz_shown(snap) -> bool:
        return snap.einsatz.check_pending or any(
            c.confirmed and c.ended_at is None for c in snap.calls
        )

    def _remember_live(self) -> None:
        snap = self.runtime.data.snapshot
        if self._engine is None or snap is None:
            return
        real = {s.id for s in self.runtime.data.sessions}
        self._einsatz_up = self._einsatz_shown(snap)
        self._session_up = snap.open_session_id in real
        asking = snap.state is TrackerState.ASKING and snap.open_session_id in real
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
        if self._asking() and self._question_shows is None and since is not None:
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

    @callback
    def _clear_settled(self) -> None:
        snap = self.runtime.data.snapshot
        sessions = self.runtime.data.sessions
        existing = {s.id for s in sessions}
        deleted = self._running_calls - existing
        self._running_calls = {
            s.id for s in sessions if s.kind is SessionKind.EINSATZ and s.end is None
        }
        if (
            self._einsatz_up
            and deleted
            and snap is not None
            and not self._einsatz_shown(snap)
        ):
            self._einsatz_up = False
            self._clear_tag(EINSATZ_TAG)
        wanted = self._wanted_session()
        if self._session_up and not wanted:
            self._session_up = False
            self._clear_tag(SESSION_TAG)
        elif not self._session_up and self._session_sent and wanted:
            self._send_session(self._away_since())
        if self._question_shows is None or self._asking():
            return
        pending = sorted(
            (b for _, b in self.runtime.waiting_breaks()), key=lambda b: b.start
        )
        shows = self._question_shows
        if any(b.id == shows for b in pending):
            return
        if pending:
            self._ask_break(pending[0].id, pending[0].start, pending[0].end)
        else:
            self._question_shows = None
            self._clear_tag(QUESTION_TAG)

    def _on_live_tap(self, action: str, reply: str) -> None:
        if action == REMINDER_DONE:
            self._clear_tag(REMINDER_TAG)
            return
        if action.startswith(BOOKING_PREFIX):
            day = action.removeprefix(BOOKING_PREFIX)
            self.entry.async_create_task(
                self.hass, self._book(day, reply), "arbeitszeit booking reply"
            )
            return
        kind, break_id = LIVE_ACTIONS.get(action), None
        for prefix, break_kind in BREAK_ACTIONS.items():
            if kind is None and action.startswith(prefix):
                kind, break_id = break_kind, action.removeprefix(prefix)
        if kind is not None and self._engine is not None:
            self.entry.async_create_task(
                self.hass, self._live_answer(kind, break_id), "arbeitszeit live answer"
            )

    async def _live_answer(self, kind: ActionKind, break_id: str | None) -> None:
        try:
            accepted = await self.runtime.run_action(
                lambda e: e.user_action(kind, break_id)
            )
        except HomeAssistantError:
            _LOGGER.warning("Could not save the answer to the question")
            return
        if not accepted:
            self._refused(NOT_OPEN)
