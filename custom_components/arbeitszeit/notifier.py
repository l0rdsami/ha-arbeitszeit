import asyncio
import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from . import report_texts
from .const import (
    DOMAIN,
    OPT_NOTIFY,
    OPT_NOTIFY_PERSONS,
    OPT_NOTIFY_SCRIPT,
    SIGNAL_UPDATED,
    UNDO_KEPT,
)
from .core.model import TrackerState
from .core.tracker import ActionKind, stamp
from .panel import PANEL_PATH
from .texts import refusal

if TYPE_CHECKING:
    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

TAP_EVENT = "mobile_app_notification_action"

LIVE_PREFIX = "ARBEITSZEIT_"
SESSION_TAG = "arbeitszeit_session"
QUESTION_TAG = "arbeitszeit_frage"
DISCARD_TAG = "arbeitszeit_verworfen"
LIVE_ACTIONS = {
    "STOP_LEFT": ActionKind.STOP_LEFT,
    "STOP_NOW": ActionKind.STOP_NOW,
    "CONTINUE": ActionKind.CONTINUE,
    "STOP": ActionKind.STOP,
    "DISCARD": ActionKind.DISCARD,
    "EINSATZ_ENDED": ActionKind.EINSATZ_ENDED,
}
ANSWER_ACTIONS = ("STOP_LEFT", "STOP_NOW", "CONTINUE")
BREAK_ACTIONS = {
    "BREAK_DEDUCT_": ActionKind.BREAK_DEDUCT,
    "BREAK_KEEP_": ActionKind.BREAK_KEEP,
}
LIVE_EVENTS = ("started", "left_desk", "resumed", "break_question", "check_question")
EINSATZ_TAG = "arbeitszeit_einsatz"
REPORT_TAG = "arbeitszeit_bericht"
MONTHLY_TAG = "arbeitszeit_monatsbericht"
REMINDER_TAG = "arbeitszeit_erinnerung"
OFFICE_TAG = "arbeitszeit_buerozeit"
OFFICE_PREFIX = "OFFICE_"
REPORT_EVENTS = ("report", "booking_reminder")
BOOKING_PREFIX = "BOOKING_"
UNDO = "UNDO"
REMINDER_DONE = "REMINDER_DONE"
WEEK_PREFIX = "WEEK_"
TIMER_SLACK = timedelta(seconds=2)


def _open_week_button() -> dict[str, str]:
    return _button("URI", "Öffnen", uri=f"/{PANEL_PATH}?book=1")


def _week_part(week: dict[str, Any]) -> str:
    booked = week["booked_h"]
    shown = "" if booked is None else round(booked * 60)
    return f"{week['week_start']}/{round(week['recorded_h'] * 60)}/{shown}"


def _week_item(part: str) -> dict[str, Any]:
    day, minutes, shown = part.split("/")
    total = int(minutes)
    return {
        "date": date.fromisoformat(day),
        "hours": f"{total // 60}:{total % 60:02d}",
        "shown": int(shown) if shown else None,
    }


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


def _bound(name: str, *parts: object) -> str:
    return ":".join((f"{LIVE_PREFIX}{name}", *map(str, parts)))


class Notifier:
    def __init__(
        self, hass: HomeAssistant, entry: ArbeitszeitConfigEntry, runtime: Runtime
    ) -> None:
        self.hass, self.entry, self.runtime = hass, entry, runtime
        self._session_up = self._session_sent = self._check_up = False
        self._question_shows: str | None = None
        self._question_span: tuple[datetime, datetime] | None = None
        self._unsubs: list[Callable[[], None]] = []
        self._timer_from = dt_util.utcnow()
        self._discard_up = self._away_shown = False
        self._office_up: date | None = self._last_office_gap()
        self._discard_expiry: Callable[[], None] | None = None

    def _last_office_gap(self) -> date | None:
        today, runtime = dt_util.now().date(), self.runtime
        days = (a.date for a in runtime.data.absences if a.date <= today)
        return max(filter(runtime.office_missing, days), default=None)

    @property
    def active(self) -> bool:
        return notify_script(self.entry) is not None

    @property
    def _engine(self):
        return self.runtime.engine

    def start(self) -> None:
        self._remember_live()
        self._watch_discard()
        self._unsubs = [
            self.hass.bus.async_listen(TAP_EVENT, self._on_tap),
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._clear_settled),
            *(
                self.hass.bus.async_listen(f"arbeitszeit_{name}", self._on_live)
                for name in (
                    *LIVE_EVENTS,
                    "einsatz_check",
                    "office_hours_question",
                    *REPORT_EVENTS,
                )
            ),
        ]

    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._discard_expiry is not None:
            self._discard_expiry()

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

    @callback
    def _on_tap(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        if self.active and action.startswith(LIVE_PREFIX):
            self._on_live_tap(
                action.removeprefix(LIVE_PREFIX), str(event.data.get("reply_text", ""))
            )

    def _watch_discard(self) -> None:
        record = self.runtime.data.last_discard
        self._discard_up = record is not None
        if self._discard_expiry is not None:
            self._discard_expiry()
            self._discard_expiry = None
        if record is not None:
            self._discard_expiry = async_track_point_in_utc_time(
                self.hass, self._expire_discard, record.at + UNDO_KEPT
            )

    @callback
    def _expire_discard(self, _when: datetime) -> None:
        self._discard_expiry = None
        self.entry.async_create_task(
            self.hass, self.runtime.drop_discard(), "arbeitszeit drop discard"
        )

    def _announce_discard(self) -> None:
        record = self.runtime.data.last_discard
        if record is None:
            return
        self._watch_discard()
        span = f"{self._local(record.session.start)}\N{EN DASH}{self._local(record.at)}"
        self._push(
            "discard",
            f"Verworfen: {span}",
            DISCARD_TAG,
            [_button(_bound(UNDO, record.session.id), "Rückgängig")],
            sticky=True,
        )

    async def _undo(self, session_id: str) -> None:
        try:
            await self.runtime.undo_discard(session_id)
            self.resume_live()
        except ServiceValidationError as err:
            reason = await refusal(self.hass, err) or "Es hat sich etwas geändert."
            self._push("refusal", f"Nicht rückgängig gemacht: {reason}")
        except HomeAssistantError:
            _LOGGER.warning("Could not save the restored session")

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
                asked = self._moment(data.get("asked_at"))
                sid = data.get("session_id")
                if since is not None and asked is not None and sid:
                    self._ask_to_stop(since, str(sid), asked)
            case "check_question":
                start = self._moment(data.get("start"))
                asked = self._moment(data.get("asked_at"))
                sid = data.get("session_id")
                if start is not None and asked is not None and sid:
                    self._ask_to_continue(start, str(sid), asked)
            case "break_question":
                start, end = (
                    self._moment(data.get("start")),
                    self._moment(data.get("end")),
                )
                shown = (
                    self._question_shows == str(data["break_id"])
                    and (start, end) == self._question_span
                )
                if start is not None and end is not None and not shown:
                    self._ask_break(str(data["break_id"]), start, end)
            case "einsatz_check":
                self._check_up = True
                self._push(
                    "arbeitszeit einsatz check",
                    "Einsatz läuft noch?",
                    EINSATZ_TAG,
                    [
                        _button(
                            _bound("EINSATZ_ENDED", data.get("session_id")),
                            "Beendet (jetzt)",
                        )
                    ],
                    sticky=True,
                )
            case "office_hours_question":
                day = dt_util.parse_date(str(data.get("day")))
                if day is not None and self.runtime.office_missing(day):
                    self._ask_office(day)
            case "report":
                self._report(data)
            case "booking_reminder":
                self._remind(data)

    def _report(self, data: Any) -> None:
        if data.get("type") == "monthly":
            self._push(
                "report monthly",
                report_texts.monthly(data),
                MONTHLY_TAG,
                [
                    _button(
                        "URI",
                        "CSV im Panel",
                        uri=f"/{PANEL_PATH}?csv={data['month']}",
                    )
                ],
            )
            return
        today = dt_util.now().date()
        self._push(
            "report daily",
            report_texts.daily(data, today),
            REPORT_TAG,
        )

    def _remind(self, data: Any) -> None:
        weeks = ",".join(_week_part(w) for w in (data, data["before"]) if w is not None)
        self._push(
            "reminder",
            report_texts.reminder(data),
            REMINDER_TAG,
            [
                _button(f"{LIVE_PREFIX}{WEEK_PREFIX}{weeks}", "Woche gebucht"),
                _open_week_button(),
            ],
            sticky=True,
        )

    async def _book_weeks(self, weeks: str) -> None:
        try:
            items = [_week_item(part) for part in weeks.split(",")]
            clashes = await self.runtime.save_weeks(items)
        except ValueError, ServiceValidationError:
            self._refuse()
            return
        except HomeAssistantError:
            _LOGGER.warning("Could not save the booked week")
            return
        if not clashes:
            self._clear_tag(REMINDER_TAG)
            return
        self._push(
            "week refused",
            "Nicht übernommen: " + " ".join(map(report_texts.clash, clashes)),
            REMINDER_TAG,
            [_open_week_button()],
        )

    def _ask_office(self, day: date, refused: str | None = None) -> None:
        self._office_up = day
        text = refused or "Wie viele Stunden netto im Büro?"
        self._push(
            "office hours",
            f"Bürotag {report_texts.day_label(day)}: {text}",
            OFFICE_TAG,
            [
                _button(
                    f"{LIVE_PREFIX}{OFFICE_PREFIX}{day}",
                    "Bürozeit eintragen",
                    behavior="textInput",
                )
            ],
            sticky=True,
        )

    def _refuse_office(self, day: date, reason: str) -> None:
        self._push(
            "office refused",
            f"Bürotag {report_texts.day_label(day)}: Nicht übernommen: {reason}",
            f"{OFFICE_TAG}_{day}",
        )

    async def _office(self, day: str, text: str) -> None:
        try:
            moment = date.fromisoformat(day)
        except ValueError:
            return
        if (stored := self.runtime.office_minutes(moment)) is not None:
            self._refuse_office(
                moment,
                f"Es sind schon {report_texts.clock(stored / 60)} h eingetragen.",
            )
            return
        try:
            await self.runtime.set_office_hours(moment, text, new=False)
        except ServiceValidationError as err:
            reason = await refusal(self.hass, err) or "Es hat sich etwas geändert."
            missing = self.runtime.office_missing(moment)
            if missing and self._office_up in (None, moment):
                self._ask_office(moment, f"Nicht übernommen: {reason}")
            else:
                self._refuse_office(moment, reason)
        except HomeAssistantError:
            _LOGGER.warning("Could not save the office hours")

    def _send_session(self, away_since: datetime | None = None) -> None:
        session = self.runtime.open_work()
        if session is None:
            return
        text = f"Arbeitszeit läuft seit {self._local(session.start)}"
        self._timer_from = self._timer_start()
        self._away_shown = away_since is not None
        if away_since is not None:
            text += f" · Weg seit {self._local(away_since)}"
        self._session_up = self._session_sent = True
        self._push(
            "arbeitszeit session",
            text,
            SESSION_TAG,
            [
                _button(_bound("STOP", session.id), "Stoppen"),
                _button(_bound("DISCARD", session.id), "Sitzung verwerfen"),
            ],
            importance="low",
            sticky=True,
            persistent=True,
            chronometer=True,
            alert_once=True,
            when=int(self._timer_from.timestamp()),
        )

    def _timer_start(self) -> datetime:
        return dt_util.utcnow() - self.runtime.today_worked()

    def _timer_moved(self) -> bool:
        moved = abs(self._timer_start() - self._timer_from)
        return moved > TIMER_SLACK

    def _question(
        self,
        name: str,
        shows: str,
        message: str,
        actions: list,
        span: tuple[datetime, datetime] | None = None,
    ) -> None:
        self._question_shows = shows
        self._question_span = span
        self._push(
            f"arbeitszeit ask {name}", message, QUESTION_TAG, actions, sticky=True
        )

    def _ask_to_stop(self, since: datetime, session_id: str, asked: datetime) -> None:
        when = self._local(since)
        token = (session_id, stamp(asked))
        self._question(
            "stop",
            "stop",
            f"Weg seit {when}. Arbeitszeit beenden?",
            [
                _button(_bound("STOP_LEFT", *token), f"Als ich gegangen bin ({when})"),
                _button(_bound("STOP_NOW", *token), "Jetzt"),
                _button(_bound("CONTINUE", *token), "Weiterarbeiten"),
            ],
        )

    def _ask_to_continue(
        self, start: datetime, session_id: str, asked: datetime
    ) -> None:
        token = (session_id, stamp(asked))
        self._question(
            "continue",
            "stop",
            f"Arbeitszeit läuft seit {self._local(start)}. Noch dabei?",
            [
                _button(_bound("CONTINUE", *token), "Weiterarbeiten"),
                _button(_bound("STOP_NOW", *token), "Jetzt beenden"),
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
            (start, end),
        )

    def _remember_live(self) -> None:
        snap = self.runtime.data.snapshot
        if self._engine is None or snap is None:
            return
        real = {s.id for s in self.runtime.data.sessions}
        self._check_up = snap.einsatz.check_pending
        self._session_up = snap.open_session_id in real
        asking = snap.asked_at is not None and snap.open_session_id in real
        self._question_shows = (
            "stop" if asking else next(iter(snap.pending_breaks), None)
        )
        self._question_span = next(
            (
                (b.start, b.end)
                for s in self.runtime.data.sessions
                for b in s.breaks
                if b.id == self._question_shows
            ),
            None,
        )

    def resume_live(self) -> None:
        self._clear_settled()
        if not self.active:
            return
        if self._wanted_session() and not self._session_sent:
            self._send_session(self._away_since())
        waiting = [b for _, b in self.runtime.waiting_breaks()]
        if waiting and self._question_shows is None and not self._asking():
            self._ask_break(waiting[0].id, waiting[0].start, waiting[0].end)
        since = self._away_since()
        snap = self._engine.snapshot if self._engine is not None else None
        if not (self._asking() and self._question_shows is None):
            return
        if since is not None:
            self._ask_to_stop(since, snap.open_session_id, snap.asked_at)
        elif snap.open_session_start is not None:
            self._ask_to_continue(
                snap.open_session_start, snap.open_session_id, snap.asked_at
            )

    def _away_since(self) -> datetime | None:
        engine = self._engine
        away = (TrackerState.AWAY, TrackerState.ASKING)
        if engine is not None and engine.snapshot.state in away:
            return engine.snapshot.away_since
        return None

    def _wanted_session(self) -> bool:
        return self._engine is not None and self._engine.tracks_real_session

    def _asking(self) -> bool:
        return self._wanted_session() and self._engine.snapshot.asked_at is not None

    @callback
    def _clear_settled(self) -> None:
        snap = self.runtime.data.snapshot
        if self._discard_up and self.runtime.data.last_discard is None:
            self._watch_discard()
            self._clear_tag(DISCARD_TAG)
        if self._office_up is not None and not self.runtime.office_missing(
            self._office_up
        ):
            self._office_up = None
            self._clear_tag(OFFICE_TAG)
        if self._check_up and snap is not None and not snap.einsatz.check_pending:
            self._check_up = False
            self._clear_tag(EINSATZ_TAG)
        wanted = self._wanted_session()
        if self._session_up and not wanted:
            self._session_up = False
            self._clear_tag(SESSION_TAG)
        elif (wanted and self._session_sent and not self._session_up) or (
            wanted
            and self._session_up
            and (self._timer_moved() or (self._away_shown and not self._away_since()))
        ):
            self._send_session(self._away_since())
        if self._question_shows is None or self._asking():
            return
        pending = sorted(
            (b for _, b in self.runtime.waiting_breaks()), key=lambda b: b.start
        )
        shows = self._question_shows
        if shown := next((b for b in pending if b.id == shows), None):
            if (shown.start, shown.end) != self._question_span:
                self._ask_break(shown.id, shown.start, shown.end)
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
        if action.startswith(OFFICE_PREFIX):
            day = action.removeprefix(OFFICE_PREFIX)
            self.entry.async_create_task(
                self.hass, self._office(day, reply), "arbeitszeit office reply"
            )
            return
        if action.startswith(BOOKING_PREFIX):
            self._push(
                "booking refused",
                "Nicht übernommen: Gebucht wird jetzt pro Woche,"
                " im Panel unter \u201eWoche buchen\u201c.",
                REPORT_TAG,
            )
            return
        if action.startswith(WEEK_PREFIX):
            weeks = action.removeprefix(WEEK_PREFIX)
            self.entry.async_create_task(
                self.hass, self._book_weeks(weeks), "arbeitszeit week booked"
            )
            return
        name, _, bound = action.partition(":")
        if name == UNDO:
            self.entry.async_create_task(
                self.hass, self._undo(bound), "arbeitszeit undo discard"
            )
            return
        kind, break_id = LIVE_ACTIONS.get(name), None
        for prefix, break_kind in BREAK_ACTIONS.items():
            if kind is None and name.startswith(prefix):
                kind, break_id = break_kind, name.removeprefix(prefix)
        if kind is None or self._engine is None:
            return
        session_id, _, asked = bound.partition(":")
        if break_id is None and not (
            session_id and asked.isdigit() == (name in ANSWER_ACTIONS)
        ):
            self._refuse()
            return
        self.entry.async_create_task(
            self.hass,
            self._live_answer(
                kind, break_id, session_id or None, int(asked) if asked else None
            ),
            "arbeitszeit live answer",
        )

    def _refuse(self) -> None:
        self._push("refusal", "Nicht übernommen: Die Frage ist nicht mehr offen.")

    async def _live_answer(
        self,
        kind: ActionKind,
        break_id: str | None,
        session_id: str | None = None,
        asked: int | None = None,
    ) -> None:
        discard = kind is ActionKind.DISCARD and session_id is not None
        try:
            accepted = await self.runtime.run_action(
                lambda e: (
                    e.discard_tapped(session_id)
                    if discard
                    else e.user_action(kind, break_id, session_id, asked)
                )
            )
        except HomeAssistantError:
            _LOGGER.warning("Could not save the answer to the question")
            return
        if not accepted:
            self._refuse()
        elif discard:
            self._announce_discard()
