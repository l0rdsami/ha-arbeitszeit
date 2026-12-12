"""Wires the store and the pure core to Home Assistant: operations and figures.

Every operation validates first, changes the in-memory data, saves at once and
then tells the entities to update. Totals are never stored; `summary` is
recomputed from the facts after each change and once a minute.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import uuid
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .const import DOMAIN, HOLIDAY_REFRESH_DAYS, SIGNAL_UPDATED
from .core import mail_import, validation
from .core import shadow as shadow_rules
from .core.ledger import DayFigures, Ledger, PeriodFigures
from .core.model import (
    Absence,
    AbsenceKind,
    AbsenceSource,
    Adjustment,
    BalanceBase,
    Booking,
    DetectionLogEntry,
    DetectionMode,
    MailImport,
    ReviewStatus,
    Schedule,
    Session,
    SessionKind,
    SessionSource,
    TrackerState,
)
from .core.schedule import resolve_holidays, scheduled_minutes, week_start
from .core.tracker import ActionKind
from .core.validation import ValidationError
from .engine import Engine, detection_signature, engine_wanted
from .holidays import async_fetch_year

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from zoneinfo import ZoneInfo

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .core.model import StoreData
    from .store import ArbeitszeitStore

_LOGGER = logging.getLogger(__name__)

# Until the options flow exists: Mo-Fr 7 h from the beginning of time.
DEFAULT_SCHEDULE = Schedule(date(2000, 1, 1), (420, 420, 420, 420, 420, 0, 0))
ZERO = timedelta(0)
PICKER_DAYS = 14  # today and the 13 days before it
WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
KIND_LABELS = {SessionKind.WORK: "Arbeit", SessionKind.EINSATZ: "Einsatz"}


def _hours(value: timedelta) -> float:
    """Hours rounded like the sensors' (4 decimals)."""
    return round(value.total_seconds() / 3600, 4)


@dataclass(frozen=True)
class WeekDay:
    day: date
    worked: timedelta
    credit: timedelta
    target: timedelta
    booked: timedelta | None
    diff: timedelta | None


@dataclass(frozen=True)
class Summary:
    """Everything the entities show, computed once per refresh."""

    now: datetime
    today: DayFigures
    week: PeriodFigures
    month: PeriodFigures
    balance: timedelta
    balance_incl_today: timedelta
    booked_diff_week: timedelta
    booked_diff_total: timedelta
    days_without_booking: int
    week_days: list[WeekDay]
    open_session: Session | None
    needs_credit_day: list[Session]
    needs_manual: list[Session]
    tracker_state: TrackerState = TrackerState.IDLE
    einsatz_running: bool = False  # a confirmed call is going on
    away_since: datetime | None = None


def _translated[R](
    func: Callable[..., Awaitable[R]],
) -> Callable[..., Awaitable[R]]:
    """Turn a core `ValidationError` into a German `ServiceValidationError`."""

    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> R:
        try:
            return await func(*args, **kwargs)
        except ValidationError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=err.key,
                translation_placeholders={
                    k: str(v) for k, v in err.placeholders.items()
                },
            ) from err

    return wrapper


def calendar_enabled(entry: ConfigEntry) -> bool:
    """The calendar view is on unless the option says otherwise."""
    return entry.options.get("calendar_view", True)


class Runtime:
    """Operations on the data and the figures derived from it."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, store: ArbeitszeitStore
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.store = store
        # what the entities were set up with; a change needs a reload
        self.calendar_view: bool = calendar_enabled(entry)
        # the session the edit forms act on by default (the select entity)
        self.selected_session_id: str | None = None
        # the detection, if any sensor is set up (else manual use only)
        self.engine: Engine | None = None
        self.detection_signature = detection_signature(entry.options)
        self.summary = self._summarise()
        if engine_wanted(entry.options):
            self.engine = Engine(self)

    # -- plumbing ------------------------------------------------------

    @property
    def data(self) -> StoreData:
        return self.store.data

    async def async_save(self) -> None:
        await self.store.async_save()

    def schedule_save(self) -> None:
        self.store.schedule_save()

    async def async_flush(self) -> None:
        await self.store.async_flush()

    @property
    def tz(self) -> ZoneInfo:
        return dt_util.get_default_time_zone()

    def refresh(self) -> None:
        """Recompute the figures and let every entity update."""
        self.summary = self._summarise()
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)

    async def _commit(self, **changes: Any) -> None:
        """Apply `changes` to the data and save; a failed save undoes them."""
        before = {name: getattr(self.data, name) for name in changes}
        for name, value in changes.items():
            setattr(self.data, name, value)
        try:
            await self.store.async_save()
        except Exception as err:
            for name, value in before.items():
                setattr(self.data, name, value)
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="save_failed"
            ) from err
        self.refresh()

    async def async_initialise(self) -> None:
        """First setup: store the schedule and the balance start.

        The balance starts on the day the entry was created and the schedule is
        the one chosen in the setup flow (default Mo-Fr 7 h), valid from the
        beginning of time. Both are stored once, so a reinstall that takes the
        old data over keeps them.
        """
        changes: dict[str, Any] = {}
        if self.data.balance_base is None:
            created = self.entry.created_at.astimezone(self.tz).date()
            changes["balance_base"] = BalanceBase(created, 0)
        if not self.data.schedules:
            chosen = self.entry.data.get("schedule")
            minutes = tuple(chosen) if chosen else DEFAULT_SCHEDULE.minutes
            changes["schedules"] = [Schedule(DEFAULT_SCHEDULE.valid_from, minutes)]
        if changes:
            await self._commit(**changes)

    # -- settings (options flow) ---------------------------------------

    @property
    def today(self) -> date:
        return dt_util.now().date()

    def editable_schedules(self) -> list[Schedule]:
        """Versions starting in the current week or later."""
        monday = week_start(self.today)
        return [s for s in self.data.schedules if s.valid_from >= monday]

    def current_minutes(self) -> tuple[int, ...]:
        """The weekly minutes in force today (to prefill forms)."""
        valid = [s for s in self.data.schedules if s.valid_from <= self.today]
        return (
            max(valid, key=lambda s: s.valid_from) if valid else DEFAULT_SCHEDULE
        ).minutes

    async def set_schedules(self, schedules: list[Schedule]) -> None:
        await self._commit(schedules=schedules)

    async def set_balance_base(self, base: BalanceBase) -> None:
        await self._commit(balance_base=base)

    async def reset_balance(self) -> None:
        """Balance 0 from today on; sessions and everything else stay.

        Adjustments dated today count at once, so the start takes them out again.
        """
        today = self.today
        counted = sum(a.minutes for a in self.data.adjustments if a.date == today)
        await self._commit(balance_base=BalanceBase(today, -counted))

    def _ledger(self, now: datetime) -> Ledger:
        data = self.data
        base = data.balance_base or BalanceBase(
            self.entry.created_at.astimezone(self.tz).date()
        )  # only until `async_initialise` has stored it
        return Ledger(
            sessions=data.sessions,
            schedules=data.schedules or [DEFAULT_SCHEDULE],
            tz=self.tz,
            now=now,
            base=base,
            holidays=self._holidays(),
            absences=data.absences,
            adjustments=data.adjustments,
            bookings=data.bookings,
            crediting=self.entry.options.get("crediting", True),
        )

    def _holidays(self) -> frozenset[date]:
        switches = self.entry.options.get("holidays")
        return resolve_holidays(None, self.data.holidays, switches)

    async def async_refresh_holidays(self) -> None:
        """Fetch this and next year if the cache is stale or incomplete (weekly).

        A year that cannot be fetched keeps its cached payload.
        """
        now = dt_util.utcnow()
        this_year = dt_util.now().year
        years = [this_year, this_year + 1]
        fetched_at = self.data.holidays_fetched_at
        stale = fetched_at is None or now - fetched_at >= timedelta(
            days=HOLIDAY_REFRESH_DAYS
        )
        if not stale and all(year in self.data.holidays for year in years):
            return
        fresh = {}
        for year in years:
            if (payload := await async_fetch_year(self.hass, year)) is not None:
                fresh[year] = payload
        if not fresh:
            return
        try:
            await self._commit(
                holidays={**self.data.holidays, **fresh}, holidays_fetched_at=now
            )
        except HomeAssistantError:
            _LOGGER.warning("Could not save the fetched holidays")

    def _aware(self, value: datetime) -> datetime:
        """A naive datetime from a form is local wall time."""
        return value if value.tzinfo else value.replace(tzinfo=self.tz)

    def today_worked(self) -> timedelta:
        """Worked time of today so far (a running session counts up to now)."""
        now = dt_util.now()
        return self._ledger(now).day(now.date()).worked

    def open_work(self) -> Session | None:
        return next(
            (
                s
                for s in self.data.sessions
                if s.kind is SessionKind.WORK and s.end is None
            ),
            None,
        )

    def _session(self, session_id: str) -> Session:
        for session in self.data.sessions:
            if session.id == session_id:
                return session
        raise ValidationError("session_not_found")

    def _label(self, session: Session) -> str:
        """Wall-clock label of a session in the picker.

        Like `Mo 01.12. 08:12\N{EN DASH}12:30 (Arbeit)`; a running session ends in
        `läuft`.
        """
        start = session.start.astimezone(self.tz)
        end = (
            session.end.astimezone(self.tz).strftime("%H:%M")
            if session.end
            else "läuft"
        )
        return (
            f"{WEEKDAYS[start.weekday()]} {start:%d.%m. %H:%M}\N{EN DASH}{end}"
            f" ({KIND_LABELS[session.kind]})"
        )

    def _recent(self) -> list[Session]:
        """Sessions of the last 14 days, newest first."""
        first = self.today - timedelta(days=PICKER_DAYS - 1)
        recent = [
            s for s in self.data.sessions if s.start.astimezone(self.tz).date() >= first
        ]
        return sorted(recent, key=lambda s: s.start, reverse=True)

    def _labels(self, sessions: list[Session]) -> dict[str, str]:
        """id -> unique label; equal labels (the fall-back hour) get the zone."""
        labels = {s.id: self._label(s) for s in sessions}
        counts = Counter(labels.values())
        for s in sessions:
            if counts[labels[s.id]] > 1:
                zone = s.start.astimezone(self.tz).tzname()
                labels[s.id] = f"{labels[s.id][:-1]}, {zone})"
        counts = Counter(labels.values())
        seen: Counter[str] = Counter()
        for s in sessions:  # still equal (cannot happen for real data): number them
            if counts[labels[s.id]] > 1:
                seen[labels[s.id]] += 1
                labels[s.id] = f"{labels[s.id]} ({seen[labels[s.id]]})"
        return labels

    def session_choices(self) -> dict[str, str]:
        """label -> session id of the last 14 days, newest first."""
        recent = self._recent()
        labels = self._labels(recent)
        return {labels[s.id]: s.id for s in recent}

    def label_of(self, session_id: str) -> str:
        """The picker label of a session (a plain one if it is out of the list)."""
        for label, sid in self.session_choices().items():
            if sid == session_id:
                return label
        return self._label(self._session(session_id))

    def selected_label(self) -> str | None:
        """The label of the selected session; None if it is gone or too old."""
        return next(
            (
                label
                for label, sid in self.session_choices().items()
                if sid == self.selected_session_id
            ),
            None,
        )

    def select_session(self, label: str) -> None:
        self.selected_session_id = self.session_choices()[label]
        self.refresh()

    def _target_session(self, session_id: str | None) -> str:
        """An explicit id wins; otherwise the session picked in the select."""
        if session_id:
            return session_id
        if self.selected_label() is None:
            raise ValidationError("no_session_selected")
        assert self.selected_session_id is not None
        return self.selected_session_id

    def _replaced(self, new: Session) -> list[Session]:
        return [new if s.id == new.id else s for s in self.data.sessions]

    # -- figures -------------------------------------------------------

    def _summarise(self) -> Summary:
        now = dt_util.now()
        ledger = self._ledger(now)
        today = ledger.today
        monday = today - timedelta(days=today.weekday())
        bookings = {b.date: b.minutes for b in self.data.bookings}
        week_days: list[WeekDay] = []
        missing = 0
        for offset in range(7):
            day = monday + timedelta(days=offset)
            fig = ledger.day(day)
            booked = timedelta(minutes=bookings[day]) if day in bookings else None
            week_days.append(
                WeekDay(
                    day=day,
                    worked=fig.worked,
                    credit=fig.credit,
                    target=fig.target,
                    booked=booked,
                    diff=ledger.booked_diff(day),
                )
            )
            expects_booking = fig.target > ZERO or (fig.excluded and fig.worked > ZERO)
            if day <= today and expects_booking and booked is None:
                missing += 1
        today_fig = ledger.day(today)
        return Summary(
            now=now,
            today=today_fig,
            week=ledger.week(today),
            month=ledger.month(today),
            balance=ledger.balance(),
            balance_incl_today=ledger.balance_incl_today(),
            booked_diff_week=ledger.booked_diff_week(today),
            booked_diff_total=ledger.booked_diff_total(),
            days_without_booking=missing,
            week_days=week_days,
            open_session=self.open_work(),
            needs_credit_day=ledger.needs_credit_day(),
            needs_manual=ledger.needs_manual_handling(),
            einsatz_running=any(
                s.kind is SessionKind.EINSATZ and s.end is None and s.confirmed
                for s in self.data.sessions
            ),
            # in shadow mode nothing is booked: Status follows the real sessions
            tracker_state=self.engine.snapshot.state
            if self.engine and self.engine.reports_state
            else TrackerState.IDLE,
            away_since=self.engine.snapshot.away_since
            if self.engine and self.engine.reports_state
            else None,
        )

    def week_view(self, any_day: date) -> dict[str, Any]:
        """The week of `any_day` for the sidebar panel.

        Figures come from the same ledger as the sensors; the sessions are shown
        in local wall-clock time on the day they started.
        """
        monday = week_start(any_day)
        ledger = self._ledger(dt_util.now())
        bookings = {b.date: b.minutes for b in self.data.bookings}
        absences = {a.date: a.kind.value for a in self.data.absences}
        by_day: dict[date, list[Session]] = {}
        for session in sorted(self.data.sessions, key=lambda s: s.start):
            by_day.setdefault(session.start.astimezone(self.tz).date(), []).append(
                session
            )
        days = []
        for offset in range(7):
            day = monday + timedelta(days=offset)
            fig = ledger.day(day)
            diff = ledger.booked_diff(day)
            days.append(
                {
                    "date": day.isoformat(),
                    "target_h": _hours(fig.target),
                    "worked_h": _hours(fig.worked),
                    "einsatz_credit_h": _hours(fig.credit),
                    "booked_h": _hours(timedelta(minutes=bookings[day]))
                    if day in bookings
                    else None,
                    "diff_h": None if diff is None else _hours(diff),
                    "absence": absences.get(day),
                    "sessions": [self._session_view(s) for s in by_day.get(day, [])],
                }
            )
        total = ledger.week(monday)
        return {
            "week_start": monday.isoformat(),
            "week_end": (monday + timedelta(days=6)).isoformat(),
            "today": self.today.isoformat(),
            "totals": {
                "worked_h": _hours(total.worked),
                "credit_h": _hours(total.credit),
                "target_h": _hours(total.target),
                "delta_h": _hours(total.delta),
            },
            "days": days,
            "open_reviews": self.open_reviews(),
            "pending_breaks": self.pending_breaks(),
            "detection_mode": self.engine.mode.value if self.engine else None,
        }

    def _session_view(self, session: Session) -> dict[str, Any]:
        def clock(moment: datetime) -> str:
            return moment.astimezone(self.tz).strftime("%H:%M")

        return {
            "id": session.id,
            "kind": session.kind.value,
            "date": session.start.astimezone(self.tz).date().isoformat(),
            "start_time": clock(session.start),
            "end_date": session.end.astimezone(self.tz).date().isoformat()
            if session.end
            else None,
            "end_time": clock(session.end) if session.end else None,
            "note": session.note,
            "source": session.source.value,
            "confirmed": session.confirmed,
            "running": session.end is None,
            "breaks": [
                {
                    "id": b.id,
                    "start_time": clock(b.start),
                    "end_time": clock(b.end),
                    "status": b.status.value,
                }
                for b in session.breaks
            ],
        }

    def pending_breaks(self) -> list[dict[str, Any]]:
        """Breaks of real sessions that still wait for „abziehen?“."""
        if self.engine is None:
            return []
        waiting = set(self.engine.snapshot.pending_breaks)
        return [
            {
                "id": b.id,
                "session_id": s.id,
                "date": b.start.astimezone(self.tz).date().isoformat(),
                "start_time": b.start.astimezone(self.tz).strftime("%H:%M"),
                "end_time": b.end.astimezone(self.tz).strftime("%H:%M"),
            }
            for s in sorted(self.data.sessions, key=lambda s: s.start)
            for b in s.breaks
            if b.id in waiting
        ]

    # -- work sessions -------------------------------------------------

    @_translated
    async def start(self, start: datetime | None = None) -> str:
        """Open a work session at `start` (default now)."""
        if self.open_work() is not None:
            raise ValidationError("session_already_open")
        now = dt_util.now()
        begin = self._aware(start) if start else now
        validation.check_not_future(begin, now)
        validation.check_no_overlap(self.data.sessions, SessionKind.WORK, begin, None)
        session = Session(
            id=uuid.uuid4().hex,
            kind=SessionKind.WORK,
            start=begin,
            source=SessionSource.MANUAL,
        )
        if self.engine is not None and self.engine.live:
            # live: the tracker runs this session, so its automatic stops apply
            # and its re-arm block holds after the stop
            mark = self.engine.checkpoint()
            session_id = self.engine.manual_start(begin)
            if session_id is None:
                raise ValidationError("session_already_open")
            await self._persist(mark)
            return session_id
        await self._commit(sessions=[*self.data.sessions, session])
        return session.id

    @_translated
    async def stop(self, end: datetime | None = None) -> None:
        """Close the open work session at `end` (default now)."""
        current = self.open_work()
        if current is None:
            raise ValidationError("no_open_session")
        now = dt_util.now()
        finish = self._aware(end) if end else now
        validation.check_not_future(finish, now)
        validation.check_times(current.start, finish)
        validation.check_no_overlap(
            self.data.sessions, SessionKind.WORK, current.start, finish, current.id
        )
        if self._tracker_runs(current):
            engine = self.engine
            assert engine is not None
            mark = engine.checkpoint()
            if not engine.manual_stop(finish):
                raise ValidationError("no_open_session")
            await self._persist(mark)
            return
        await self._commit(sessions=self._replaced(replace(current, end=finish)))

    @_translated
    async def discard_current(self) -> None:
        current = self.open_work()
        if current is None:
            raise ValidationError("no_open_session")
        if self._tracker_runs(current):
            await self._discard_by_tracker()
            return
        await self._commit(
            sessions=[s for s in self.data.sessions if s.id != current.id]
        )

    def _tracker_runs(self, session: Session) -> bool:
        """Is this the real session the tracker is running?

        Then it, and not the data, closes or discards it: a tracker that did not
        hear of the stop would close it again later and move its end.
        """
        return (
            self.engine is not None
            and self.engine.snapshot.open_session_id == session.id
            and self.engine.tracks_real_session
        )

    async def _discard_by_tracker(self) -> None:
        assert self.engine is not None
        mark = self.engine.checkpoint()
        if not self.engine.user_action(ActionKind.DISCARD):
            raise ValidationError("no_open_session")
        await self._persist(mark)

    async def _persist(self, mark: tuple[Any, ...]) -> None:
        """Save what the engine changed in memory, then update the entities.

        A failed save puts the engine's change back, like every other operation.
        """
        try:
            await self.store.async_save()
        except Exception as err:
            if self.engine is not None:
                self.engine.rollback(mark)
            self.refresh()
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="save_failed"
            ) from err
        self.refresh()

    @_translated
    async def add_session(
        self,
        day: date,
        start: time,
        end: time,
        kind: SessionKind,
        note: str,
        end_day: date | None = None,
    ) -> str:
        return await self._insert(
            datetime.combine(day, start, tzinfo=self.tz),
            datetime.combine(end_day or day, end, tzinfo=self.tz),
            kind,
            note,
        )

    @_translated
    async def add_span(
        self, start: datetime, end: datetime, kind: SessionKind, note: str
    ) -> str:
        """Like `add_session`, for a span that may cross midnight (calendar)."""
        return await self._insert(self._aware(start), self._aware(end), kind, note)

    async def _insert(
        self, begin: datetime, finish: datetime, kind: SessionKind, note: str
    ) -> str:
        validation.check_times(begin, finish)
        validation.check_not_future(finish, dt_util.now())
        validation.check_no_overlap(self.data.sessions, kind, begin, finish)
        session = Session(
            id=uuid.uuid4().hex,
            kind=kind,
            start=begin,
            end=finish,
            source=SessionSource.MANUAL,
            note=note,
        )
        changes: dict[str, Any] = {"sessions": [*self.data.sessions, session]}
        if self._is_missed_detection(kind, begin, finish):
            changes["missed_detections"] = [*self.data.missed_detections, begin]
        await self._commit(**changes)
        return session.id

    @_translated
    async def edit_session(
        self,
        session_id: str | None,
        start: datetime | None,
        end: datetime | None,
        note: str | None,
    ) -> str:
        """Returns the picker label of the edited session."""
        current = self._session(self._target_session(session_id))
        if start is None and end is None and note is None:
            raise ValidationError("nothing_to_change")
        begin = self._aware(start) if start else current.start
        finish = self._aware(end) if end else current.end
        validation.check_times(begin, finish)
        now = dt_util.now()
        validation.check_not_future(begin, now)
        if finish is not None:
            validation.check_not_future(finish, now)
        validation.check_no_overlap(
            self.data.sessions, current.kind, begin, finish, current.id
        )
        edited = replace(
            current,
            start=begin,
            end=finish,
            note=current.note if note is None else note,
            source=SessionSource.EDITED,
        )
        await self._commit(sessions=self._replaced(edited))
        return self.label_of(edited.id)

    @_translated
    async def delete_session(self, session_id: str | None) -> str:
        """Returns the picker label the deleted session had."""
        current = self._session(self._target_session(session_id))
        label = self.label_of(current.id)
        if self._tracker_runs(current):
            await self._discard_by_tracker()
            return label
        await self._commit(
            sessions=[s for s in self.data.sessions if s.id != current.id]
        )
        return label

    # -- shadow mode ---------------------------------------------------

    def _is_missed_detection(
        self, kind: SessionKind, start: datetime, end: datetime
    ) -> bool:
        """Work added by hand in shadow mode that no detected session covers."""
        if (
            self.engine is None
            or self.engine.mode is not DetectionMode.SHADOW
            or kind is not SessionKind.WORK
        ):
            return False
        now = dt_util.utcnow()
        return not any(
            shadow.session.start < end and (shadow.session.end or now) > start
            for shadow in self.data.shadow_sessions
        )

    def _shadow(self, session_id: str) -> int:
        for index, shadow in enumerate(self.data.shadow_sessions):
            if shadow.session.id == session_id:
                return index
        raise ValidationError("shadow_not_found")

    @_translated
    async def review_shadow(
        self,
        session_id: str,
        decision: str,
        start: datetime | None,
        end: datetime | None,
    ) -> dict[str, Any]:
        """„Stimmt“ / „Korrigieren“ / „Stimmt nicht“ for a detected session."""
        index = self._shadow(session_id)
        shadow = self.data.shadow_sessions[index]
        now = dt_util.utcnow()
        changes: dict[str, Any] = {}
        real_id: str | None = None
        if decision == "reject":
            reviewed = shadow_rules.reject(shadow, now)
            changes["detection_log"] = [
                *self.data.detection_log,
                DetectionLogEntry(
                    at=now,
                    verdict="false_positive",
                    signals={"session_id": session_id, "cause": shadow.cause},
                    mode=DetectionMode.SHADOW,
                ),
            ]
        else:
            real_id = uuid.uuid4().hex
            now_local = dt_util.now()
            for moment in (start, end):
                if moment is not None:
                    validation.check_not_future(self._aware(moment), now_local)
            if decision == "confirm":
                reviewed, session = shadow_rules.confirm(shadow, real_id, now)
            else:
                reviewed, session = shadow_rules.correct(
                    shadow,
                    real_id,
                    now,
                    self._aware(start) if start else None,
                    self._aware(end) if end else None,
                )
            validation.check_no_overlap(
                self.data.sessions, SessionKind.WORK, session.start, session.end
            )
            changes["sessions"] = [*self.data.sessions, session]
        updated = list(self.data.shadow_sessions)
        updated[index] = reviewed
        changes["shadow_sessions"] = updated
        await self._commit(**changes)
        return {"session_id": real_id}

    def shadow_report(self, first: date, last: date) -> dict[str, Any]:
        result = shadow_rules.report(
            self.data.shadow_sessions, self.data.missed_detections, first, last, self.tz
        )
        return {
            "confirmed": result.confirmed,
            "corrected": result.corrected,
            "rejected": result.rejected,
            "pending": result.pending,
            "missed": result.missed,
            "average_start_deviation_min": result.average_start_deviation_min,
            "average_end_deviation_min": result.average_end_deviation_min,
            "false_positive_causes": result.false_positive_causes,
        }

    def open_reviews(self) -> list[dict[str, Any]]:
        """Finished detections still waiting for „Stimmt“ / „Stimmt nicht“."""
        return [
            {
                "id": s.session.id,
                "start": s.session.start.astimezone(dt_util.UTC).isoformat(),
                "end": s.session.end.astimezone(dt_util.UTC).isoformat()
                if s.session.end
                else None,
                "text": shadow_rules.review_text(s, self.tz),
                # local wall-clock fields, for correcting it in the panel
                "date": s.session.start.astimezone(self.tz).date().isoformat(),
                "start_time": s.session.start.astimezone(self.tz).strftime("%H:%M"),
                "end_date": s.session.end.astimezone(self.tz).date().isoformat(),
                "end_time": s.session.end.astimezone(self.tz).strftime("%H:%M"),
            }
            for s in self.data.shadow_sessions
            if s.review is ReviewStatus.PENDING and s.session.end is not None
        ]

    # -- absences ------------------------------------------------------

    @_translated
    async def add_absence(
        self, first: date, last: date, kind: AbsenceKind, note: str, force: bool
    ) -> dict[str, Any]:
        holidays = self._holidays()
        days, skipped = validation.split_absence_days(
            first, last, self.data.schedules or [DEFAULT_SCHEDULE], holidays, kind
        )
        if not days:
            raise ValidationError("no_days_to_book")
        validation.check_absence(
            days,
            kind,
            self.data.sessions,
            self.data.absences,
            self.tz,
            dt_util.now(),
            force=force,
        )
        kept = [a for a in self.data.absences if a.date not in days]
        created = [
            Absence(uuid.uuid4().hex, day, kind, AbsenceSource.MANUAL, note)
            for day in days
        ]
        await self._commit(absences=sorted([*kept, *created], key=lambda a: a.date))
        schedules = self.data.schedules or [DEFAULT_SCHEDULE]
        return {
            "created": len(created),
            "skipped": [d.isoformat() for d in skipped],
            # the skipped days that would normally have been working days
            "holidays": [
                d.isoformat()
                for d in skipped
                if d in holidays and scheduled_minutes(d, schedules) > 0
            ],
        }

    async def import_absence_mail(self, payload: str) -> dict[str, Any]:
        """Book, update or remove the absences of a forwarded vacation invite.

        A mail that cannot be used (broken, kind unclear, clashes with another
        absence or a work day) changes nothing and leaves a persistent notice.
        """
        try:
            uid = mail_import.uid_of(payload)
            known = next((m for m in self.data.mail_imports if m.uid == uid), None)
            decision = mail_import.evaluate(payload, known.sequence if known else None)
        except mail_import.MailError as err:
            _LOGGER.warning("Vacation mail not imported: %s", err.reason)
            await self._mail_notice("mail_invalid", "invalid")
            return {"result": "invalid", "created": 0, "removed": 0}
        match decision:
            case mail_import.Ignore():
                return {"result": "ignored", "created": 0, "removed": 0}
            case mail_import.Ask():
                key = f"mail_ask_{decision.reason}"
                await self._mail_notice(
                    key, decision.uid, summary=decision.summary or "?"
                )
                return {"result": "asked", "created": 0, "removed": 0}
            case mail_import.Remove():
                gone = set(known.absence_ids) if known else set()
                kept = [a for a in self.data.absences if a.id not in gone]
                removed = len(self.data.absences) - len(kept)
                await self._commit(
                    absences=kept,
                    mail_imports=self._mail_record(uid, decision.sequence, ()),
                )
                await self._mail_dismiss(uid)
                # a cancel that came before its request is only remembered
                result = "removed" if known is not None else "ignored"
                return {"result": result, "created": 0, "removed": removed}
        return await self._import_days(decision, known)

    async def _import_days(
        self, decision: mail_import.Import, known: MailImport | None
    ) -> dict[str, Any]:
        own = set(known.absence_ids) if known else set()
        others = [a for a in self.data.absences if a.id not in own]
        schedules = self.data.schedules or [DEFAULT_SCHEDULE]
        days, _skipped = validation.split_absence_days(
            decision.first, decision.last, schedules, self._holidays(), decision.kind
        )
        try:
            validation.check_absence(
                days,
                decision.kind,
                self.data.sessions,
                others,
                self.tz,
                dt_util.now(),
                force=False,
            )
        except ValidationError as err:
            await self._mail_notice(
                "mail_conflict",
                decision.uid,
                days=str(err.placeholders.get("days", "")),
            )
            return {"result": "conflict", "created": 0, "removed": 0}
        created = [
            Absence(uuid.uuid4().hex, day, decision.kind, AbsenceSource.MANUAL)
            for day in days
        ]
        removed = len(self.data.absences) - len(others)
        await self._commit(
            absences=sorted([*others, *created], key=lambda a: a.date),
            mail_imports=self._mail_record(
                decision.uid, decision.sequence, tuple(a.id for a in created)
            ),
        )
        await self._mail_dismiss(decision.uid)
        if not created:
            key = "mail_no_days_removed" if removed else "mail_no_days"
            await self._mail_notice(key, decision.uid)
        return {"result": "imported", "created": len(created), "removed": removed}

    def _mail_record(
        self, uid: str, sequence: int, ids: tuple[str, ...]
    ) -> list[MailImport]:
        rest = [m for m in self.data.mail_imports if m.uid != uid]
        return [*rest, MailImport(uid, sequence, ids)]

    @staticmethod
    def _mail_notice_id(uid: str) -> str:
        return "arbeitszeit_mail_" + hashlib.sha256(uid.encode()).hexdigest()[:12]

    async def _mail_notice(self, key: str, uid: str, **placeholders: str) -> None:
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "common", [DOMAIN]
        )
        template = texts.get(f"component.{DOMAIN}.common.{key}", key)
        title = texts.get(f"component.{DOMAIN}.common.mail_title", "Arbeitszeit")
        try:
            message = template.format(**placeholders)
        except KeyError, IndexError:
            message = template
        await self.hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "title": title,
                "message": message,
                "notification_id": self._mail_notice_id(uid),
            },
        )

    async def _mail_dismiss(self, uid: str) -> None:
        await self.hass.services.async_call(
            "persistent_notification",
            "dismiss",
            {"notification_id": self._mail_notice_id(uid)},
        )

    @_translated
    async def delete_absence(self, day: date) -> None:
        if all(a.date != day for a in self.data.absences):
            raise ValidationError("absence_not_found")
        await self._commit(absences=[a for a in self.data.absences if a.date != day])

    # -- balance, bookings ---------------------------------------------

    @_translated
    async def adjust_balance(self, hours: str, reason: str, day: date | None) -> None:
        minutes = validation.parse_hours(hours, allow_negative=True)
        when = day or dt_util.now().date()
        adjustment = Adjustment(uuid.uuid4().hex, when, minutes, reason)
        await self._commit(adjustments=[*self.data.adjustments, adjustment])

    @_translated
    async def set_booking(self, day: date, hours: str, note: str) -> None:
        minutes = validation.parse_hours(hours)
        kept = [b for b in self.data.bookings if b.date != day]
        await self._commit(
            bookings=sorted([*kept, Booking(day, minutes, note)], key=lambda b: b.date)
        )

    @_translated
    async def delete_booking(self, day: date) -> None:
        if all(b.date != day for b in self.data.bookings):
            raise ValidationError("booking_not_found")
        await self._commit(bookings=[b for b in self.data.bookings if b.date != day])

    # -- Einsatz -------------------------------------------------------

    @_translated
    async def confirm_einsatz(self, alarm_time: datetime) -> None:
        """Late confirmation („zugesagt“) of the call that began at `alarm_time`."""
        if self.engine is None:
            raise ValidationError("einsatz_no_match")
        mark = self.engine.checkpoint()
        outcome = self.engine.confirm_einsatz(self._aware(alarm_time))
        if outcome == "no_match":
            raise ValidationError("einsatz_no_match")
        if outcome == "confirmed":
            await self._persist(mark)

    @_translated
    async def edit_einsatz(
        self,
        session_id: str | None,
        no_credit: bool | None,
        employer_credit_hours: str | None,
        credit_next_day: bool | None,
        clear_employer_credit: bool = False,
    ) -> str:
        """Returns the picker label of the edited call."""
        current = self._session(self._target_session(session_id))
        if current.kind is not SessionKind.EINSATZ:
            raise ValidationError("not_einsatz")
        if clear_employer_credit and employer_credit_hours is not None:
            raise ValidationError("employer_credit_conflict")
        if (
            no_credit is None
            and employer_credit_hours is None
            and credit_next_day is None
            and not clear_employer_credit
        ):
            raise ValidationError("nothing_to_change")
        changes: dict[str, Any] = {}
        if no_credit is not None:
            changes["no_credit"] = no_credit
        if clear_employer_credit:
            changes["employer_credit_minutes"] = None
        elif employer_credit_hours is not None:
            changes["employer_credit_minutes"] = (
                None
                if not employer_credit_hours.strip()
                else validation.parse_hours(employer_credit_hours)
            )
        if credit_next_day is not None:
            ledger = self._ledger(dt_util.now())
            validation.check_credit_day(
                ledger.crosses_cutoff(current), too_long=ledger.needs_manual(current)
            )
            changes["credit_next_day"] = credit_next_day
        await self._commit(sessions=self._replaced(replace(current, **changes)))
        return self.label_of(current.id)
