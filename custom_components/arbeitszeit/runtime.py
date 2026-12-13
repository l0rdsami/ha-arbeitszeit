from __future__ import annotations

import functools
import hashlib
import logging
import uuid
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import DOMAIN, HOLIDAY_REFRESH_DAYS, SIGNAL_UPDATED
from .core import mail_import
from .core import shadow as shadow_rules
from .core import validation as check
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
from .texts import fill, translations

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .store import ArbeitszeitStore

_LOGGER = logging.getLogger(__name__)

DEFAULT_SCHEDULE = Schedule(date(2000, 1, 1), (420, 420, 420, 420, 420, 0, 0))
PICKER_DAYS = 14
WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
KIND_LABELS = {SessionKind.WORK: "Arbeit", SessionKind.EINSATZ: "Einsatz"}
NOTHING = {"created": 0, "removed": 0}


def _hours(value: timedelta | None) -> float | None:
    return None if value is None else round(value.total_seconds() / 3600, 4)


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
    einsatz_running: bool = False
    away_since: datetime | None = None


def _translated(func):
    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any):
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
    return entry.options.get("calendar_view", True)


def _save_failed() -> HomeAssistantError:
    return HomeAssistantError(translation_domain=DOMAIN, translation_key="save_failed")


class Runtime:
    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, store: ArbeitszeitStore
    ) -> None:
        self.hass, self.entry, self.store = hass, entry, store
        self.calendar_view = calendar_enabled(entry)
        self.selected_session_id: str | None = None
        self.engine: Engine | None = None
        self.detection_signature = detection_signature(entry.options)
        self.summary = self._summarise()
        if engine_wanted(entry.options):
            self.engine = Engine(self)

    @property
    def data(self):
        return self.store.data

    @property
    def tz(self):
        return dt_util.get_default_time_zone()

    @property
    def today(self) -> date:
        return dt_util.now().date()

    @property
    def _schedules(self) -> list[Schedule]:
        return self.data.schedules or [DEFAULT_SCHEDULE]

    def _local(self, moment: datetime) -> datetime:
        return moment.astimezone(self.tz)

    def _clock(self, moment: datetime) -> str:
        return self._local(moment).strftime("%H:%M")

    def _day_of(self, moment: datetime) -> str:
        return self._local(moment).date().isoformat()

    def _aware(self, value: datetime | None) -> datetime | None:
        if value is None or value.tzinfo:
            return value
        return value.replace(tzinfo=self.tz)

    def refresh(self) -> None:
        self.summary = self._summarise()
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)

    async def _commit(self, **changes: Any) -> None:
        before = {name: getattr(self.data, name) for name in changes}
        vars(self.data).update(changes)
        try:
            await self.store.async_save()
        except Exception as err:
            vars(self.data).update(before)
            raise _save_failed() from err
        self.refresh()

    async def _persist(self, mark: tuple[Any, ...]) -> None:
        try:
            await self.store.async_save()
        except Exception as err:
            if self.engine is not None:
                self.engine.rollback(mark)
            self.refresh()
            raise _save_failed() from err
        self.refresh()

    def _created(self) -> date:
        return self._local(self.entry.created_at).date()

    async def async_initialise(self) -> None:
        changes: dict[str, Any] = {}
        if self.data.balance_base is None:
            changes["balance_base"] = BalanceBase(self._created())
        if not self.data.schedules:
            chosen = self.entry.data.get("schedule")
            minutes = tuple(chosen) if chosen else DEFAULT_SCHEDULE.minutes
            changes["schedules"] = [Schedule(DEFAULT_SCHEDULE.valid_from, minutes)]
        if changes:
            await self._commit(**changes)

    def editable_schedules(self) -> list[Schedule]:
        monday = week_start(self.today)
        return [s for s in self.data.schedules if s.valid_from >= monday]

    def current_minutes(self) -> tuple[int, ...]:
        valid = [s for s in self.data.schedules if s.valid_from <= self.today]
        return max(valid or [DEFAULT_SCHEDULE], key=lambda s: s.valid_from).minutes

    async def set_schedules(self, schedules: list[Schedule]) -> None:
        await self._commit(schedules=schedules)

    async def set_balance_base(self, base: BalanceBase) -> None:
        await self._commit(balance_base=base)

    async def reset_balance(self) -> None:
        today = self.today
        counted = sum(a.minutes for a in self.data.adjustments if a.date == today)
        await self._commit(balance_base=BalanceBase(today, -counted))

    def _holidays(self) -> frozenset[date]:
        switches = self.entry.options.get("holidays")
        return resolve_holidays(None, self.data.holidays, switches)

    def _ledger(self, now: datetime) -> Ledger:
        data = self.data
        return Ledger(
            sessions=data.sessions,
            schedules=self._schedules,
            tz=self.tz,
            now=now,
            base=data.balance_base or BalanceBase(self._created()),
            holidays=self._holidays(),
            absences=data.absences,
            adjustments=data.adjustments,
            bookings=data.bookings,
            crediting=self.entry.options.get("crediting", True),
        )

    async def async_refresh_holidays(self) -> None:
        now, year = dt_util.utcnow(), dt_util.now().year
        years = [year, year + 1]
        fetched = self.data.holidays_fetched_at
        recent = fetched and now - fetched < timedelta(days=HOLIDAY_REFRESH_DAYS)
        if recent and all(y in self.data.holidays for y in years):
            return
        fresh = {}
        for y in years:
            if (payload := await async_fetch_year(self.hass, y)) is not None:
                fresh[y] = payload
        if not fresh:
            return
        try:
            await self._commit(
                holidays={**self.data.holidays, **fresh}, holidays_fetched_at=now
            )
        except HomeAssistantError:
            _LOGGER.warning("Could not save the fetched holidays")

    def today_worked(self) -> timedelta:
        now = dt_util.now()
        return self._ledger(now).day(now.date()).worked

    def open_work(self) -> Session | None:
        return next(
            (s for s in self.data.sessions if s.kind is SessionKind.WORK and not s.end),
            None,
        )

    def _summarise(self) -> Summary:
        now = dt_util.now()
        ledger = self._ledger(now)
        today = ledger.today
        bookings = {b.date: timedelta(minutes=b.minutes) for b in self.data.bookings}
        week_days, missing = [], 0
        for offset in range(7):
            day = today + timedelta(days=offset - today.weekday())
            fig = ledger.day(day)
            booked = bookings.get(day)
            week_days.append(
                WeekDay(
                    day,
                    fig.worked,
                    fig.credit,
                    fig.target,
                    booked,
                    ledger.booked_diff(day),
                )
            )
            expected = fig.target or (fig.excluded and fig.worked)
            missing += bool(day <= today and expected and booked is None)
        engine = self.engine
        reports = engine is not None and engine.reports_state
        return Summary(
            now=now,
            today=ledger.day(today),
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
            tracker_state=engine.snapshot.state if reports else TrackerState.IDLE,
            away_since=engine.snapshot.away_since if reports else None,
        )

    def week_view(self, any_day: date) -> dict[str, Any]:
        monday = week_start(any_day)
        ledger = self._ledger(dt_util.now())
        bookings = {b.date: timedelta(minutes=b.minutes) for b in self.data.bookings}
        absences = {a.date: a.kind.value for a in self.data.absences}
        sessions = sorted(self.data.sessions, key=lambda s: s.start)
        days = []
        for offset in range(7):
            day = monday + timedelta(days=offset)
            fig = ledger.day(day)
            days.append(
                {
                    "date": day.isoformat(),
                    "target_h": _hours(fig.target),
                    "worked_h": _hours(fig.worked),
                    "einsatz_credit_h": _hours(fig.credit),
                    "booked_h": _hours(bookings.get(day)),
                    "diff_h": _hours(ledger.booked_diff(day)),
                    "absence": absences.get(day),
                    "sessions": [
                        self._session_view(s)
                        for s in sessions
                        if self._local(s.start).date() == day
                    ],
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

    def _session_view(self, s: Session) -> dict[str, Any]:
        return {
            "id": s.id,
            "kind": s.kind.value,
            "date": self._day_of(s.start),
            "start_time": self._clock(s.start),
            "end_date": self._day_of(s.end) if s.end else None,
            "end_time": self._clock(s.end) if s.end else None,
            "note": s.note,
            "source": s.source.value,
            "confirmed": s.confirmed,
            "running": s.end is None,
            "breaks": [
                {
                    "id": b.id,
                    "start_time": self._clock(b.start),
                    "end_time": self._clock(b.end),
                    "status": b.status.value,
                }
                for b in s.breaks
            ],
        }

    def pending_breaks(self) -> list[dict[str, Any]]:
        waiting = set(self.engine.snapshot.pending_breaks) if self.engine else set()
        return [
            {
                "id": b.id,
                "session_id": s.id,
                "date": self._day_of(b.start),
                "start_time": self._clock(b.start),
                "end_time": self._clock(b.end),
            }
            for s in sorted(self.data.sessions, key=lambda s: s.start)
            for b in s.breaks
            if b.id in waiting
        ]

    def open_reviews(self) -> list[dict[str, Any]]:
        return [
            {
                "id": s.session.id,
                "start": s.session.start.astimezone(dt_util.UTC).isoformat(),
                "end": s.session.end.astimezone(dt_util.UTC).isoformat(),
                "text": shadow_rules.review_text(s, self.tz),
                "date": self._day_of(s.session.start),
                "start_time": self._clock(s.session.start),
                "end_date": self._day_of(s.session.end),
                "end_time": self._clock(s.session.end),
            }
            for s in self.data.shadow_sessions
            if s.review is ReviewStatus.PENDING and s.session.end is not None
        ]

    async def shadow_report(self, **span: date) -> dict[str, Any]:
        data = self.data
        return asdict(
            shadow_rules.report(
                data.shadow_sessions,
                data.missed_detections,
                span["from"],
                span["to"],
                self.tz,
            )
        )

    def _session(self, session_id: str) -> Session:
        found = next((s for s in self.data.sessions if s.id == session_id), None)
        if found is None:
            raise ValidationError("session_not_found")
        return found

    def _label(self, s: Session) -> str:
        start = self._local(s.start)
        end = self._clock(s.end) if s.end else "läuft"
        return (
            f"{WEEKDAYS[start.weekday()]} {start:%d.%m. %H:%M}\N{EN DASH}{end}"
            f" ({KIND_LABELS[s.kind]})"
        )

    def session_choices(self) -> dict[str, str]:
        first = self.today - timedelta(days=PICKER_DAYS - 1)
        recent = sorted(
            (s for s in self.data.sessions if self._local(s.start).date() >= first),
            key=lambda s: s.start,
            reverse=True,
        )
        labels = {s.id: self._label(s) for s in recent}
        counts = Counter(labels.values())
        for s in recent:
            if counts[labels[s.id]] > 1:
                labels[s.id] = f"{labels[s.id][:-1]}, {self._local(s.start).tzname()})"
        counts, seen = Counter(labels.values()), Counter[str]()
        for s in recent:
            if counts[label := labels[s.id]] > 1:
                seen[label] += 1
                labels[s.id] = f"{label} ({seen[label]})"
        return {labels[s.id]: s.id for s in recent}

    def _labels_by_id(self) -> dict[str, str]:
        return {sid: label for label, sid in self.session_choices().items()}

    def label_of(self, session_id: str) -> str:
        return self._labels_by_id().get(session_id) or self._label(
            self._session(session_id)
        )

    def selected_label(self) -> str | None:
        return self._labels_by_id().get(self.selected_session_id)

    def select_session(self, label: str) -> None:
        self.selected_session_id = self.session_choices()[label]
        self.refresh()

    def _target(self, session_id: str | None) -> Session:
        if not session_id:
            if self.selected_label() is None:
                raise ValidationError("no_session_selected")
            session_id = self.selected_session_id
        return self._session(session_id)

    def _replaced(self, new: Session) -> list[Session]:
        return [new if s.id == new.id else s for s in self.data.sessions]

    def _tracker_runs(self, session: Session) -> bool:
        engine = self.engine
        return (
            engine is not None
            and engine.snapshot.open_session_id == session.id
            and engine.tracks_real_session
        )

    async def _through_tracker(self, act) -> None:
        mark = self.engine.checkpoint()
        if not act(self.engine):
            raise ValidationError("no_open_session")
        await self._persist(mark)

    @_translated
    async def start(self, start_time: datetime | None = None) -> dict[str, Any]:
        if self.open_work() is not None:
            raise ValidationError("session_already_open")
        now = dt_util.now()
        begin = self._aware(start_time) or now
        check.check_not_future(begin, now)
        check.check_no_overlap(self.data.sessions, SessionKind.WORK, begin, None)
        if self.engine is not None and self.engine.live:
            mark = self.engine.checkpoint()
            if (session_id := self.engine.manual_start(begin)) is None:
                raise ValidationError("session_already_open")
            await self._persist(mark)
            return {"session_id": session_id}
        session = Session(uuid.uuid4().hex, SessionKind.WORK, begin)
        await self._commit(sessions=[*self.data.sessions, session])
        return {"session_id": session.id}

    @_translated
    async def stop(self, end_time: datetime | None = None) -> dict[str, Any]:
        current = self.open_work()
        if current is None:
            raise ValidationError("no_open_session")
        now = dt_util.now()
        finish = self._aware(end_time) or now
        check.check_not_future(finish, now)
        check.check_times(current.start, finish)
        check.check_no_overlap(
            self.data.sessions, SessionKind.WORK, current.start, finish, current.id
        )
        if self._tracker_runs(current):
            await self._through_tracker(lambda e: e.manual_stop(finish))
        else:
            await self._commit(sessions=self._replaced(replace(current, end=finish)))
        return {}

    async def _drop(self, current: Session) -> None:
        if self._tracker_runs(current):
            await self._through_tracker(lambda e: e.user_action(ActionKind.DISCARD))
        else:
            sessions = [s for s in self.data.sessions if s.id != current.id]
            await self._commit(sessions=sessions)

    @_translated
    async def discard_current(self) -> dict[str, Any]:
        if (current := self.open_work()) is None:
            raise ValidationError("no_open_session")
        await self._drop(current)
        return {}

    @_translated
    async def delete_session(self, session_id: str | None = None) -> dict[str, Any]:
        current = self._target(session_id)
        label = self.label_of(current.id)
        await self._drop(current)
        return {"session": label}

    @_translated
    async def add_session(
        self,
        date: date,
        start: time,
        end: time,
        kind: SessionKind = SessionKind.WORK,
        note: str = "",
        end_date: date | None = None,
    ) -> dict[str, Any]:
        begin = datetime.combine(date, start, tzinfo=self.tz)
        finish = datetime.combine(end_date or date, end, tzinfo=self.tz)
        return {"session_id": await self._insert(begin, finish, kind, note)}

    @_translated
    async def add_span(
        self, start: datetime, end: datetime, kind: SessionKind, note: str
    ) -> str:
        return await self._insert(self._aware(start), self._aware(end), kind, note)

    async def _insert(
        self, begin: datetime, finish: datetime, kind: SessionKind, note: str
    ) -> str:
        check.check_times(begin, finish)
        check.check_not_future(finish, dt_util.now())
        check.check_no_overlap(self.data.sessions, kind, begin, finish)
        session = Session(uuid.uuid4().hex, kind, begin, finish, note=note)
        changes: dict[str, Any] = {"sessions": [*self.data.sessions, session]}
        if self._is_missed_detection(kind, begin, finish):
            changes["missed_detections"] = [*self.data.missed_detections, begin]
        await self._commit(**changes)
        return session.id

    def _is_missed_detection(
        self, kind: SessionKind, start: datetime, end: datetime
    ) -> bool:
        if (
            self.engine is None
            or self.engine.mode is not DetectionMode.SHADOW
            or kind is not SessionKind.WORK
        ):
            return False
        now = dt_util.utcnow()
        return not any(
            s.session.start < end and (s.session.end or now) > start
            for s in self.data.shadow_sessions
        )

    def _not_future(self, *moments: datetime | None) -> None:
        now = dt_util.now()
        for moment in moments:
            if moment is not None:
                check.check_not_future(moment, now)

    @_translated
    async def edit_session(
        self,
        session_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        current = self._target(session_id)
        if start is None and end is None and note is None:
            raise ValidationError("nothing_to_change")
        begin = self._aware(start) or current.start
        finish = self._aware(end) or current.end
        check.check_times(begin, finish)
        self._not_future(begin, finish)
        check.check_no_overlap(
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
        return {"session": self.label_of(edited.id)}

    @_translated
    async def review_shadow(
        self,
        session_id: str,
        decision: str,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict[str, Any]:
        shadows = list(self.data.shadow_sessions)
        index = next(
            (i for i, s in enumerate(shadows) if s.session.id == session_id), None
        )
        if index is None:
            raise ValidationError("shadow_not_found")
        shadow, now = shadows[index], dt_util.utcnow()
        changes: dict[str, Any] = {}
        real_id = None
        if decision == "reject":
            shadows[index] = shadow_rules.reject(shadow, now)
            entry = DetectionLogEntry(
                now,
                "false_positive",
                {"session_id": session_id, "cause": shadow.cause},
                DetectionMode.SHADOW,
            )
            changes["detection_log"] = [*self.data.detection_log, entry]
        else:
            real_id = uuid.uuid4().hex
            begin, finish = self._aware(start), self._aware(end)
            self._not_future(begin, finish)
            if decision == "confirm":
                shadows[index], session = shadow_rules.confirm(shadow, real_id, now)
            else:
                shadows[index], session = shadow_rules.correct(
                    shadow, real_id, now, begin, finish
                )
            check.check_no_overlap(
                self.data.sessions, SessionKind.WORK, session.start, session.end
            )
            changes["sessions"] = [*self.data.sessions, session]
        await self._commit(shadow_sessions=shadows, **changes)
        return {"session_id": real_id}

    def _split(self, first: date, last: date, kind: AbsenceKind):
        return check.split_absence_days(
            first, last, self._schedules, self._holidays(), kind
        )

    def _check_absence(self, days, kind, absences, force: bool) -> None:
        check.check_absence(
            days,
            kind,
            self.data.sessions,
            absences,
            self.tz,
            dt_util.now(),
            force=force,
        )

    async def _book(self, keep: list[Absence], new: list[Absence], **more) -> None:
        await self._commit(absences=sorted([*keep, *new], key=lambda a: a.date), **more)

    @_translated
    async def add_absence(
        self,
        start_date: date,
        end_date: date,
        kind: AbsenceKind,
        note: str = "",
        force: bool = False,
    ) -> dict[str, Any]:
        days, skipped = self._split(start_date, end_date, kind)
        if not days:
            raise ValidationError("no_days_to_book")
        self._check_absence(days, kind, self.data.absences, force)
        created = [
            Absence(uuid.uuid4().hex, day, kind, AbsenceSource.MANUAL, note)
            for day in days
        ]
        await self._book([a for a in self.data.absences if a.date not in days], created)
        holidays = self._holidays()
        return {
            "created": len(created),
            "skipped": [d.isoformat() for d in skipped],
            "holidays": [
                d.isoformat()
                for d in skipped
                if d in holidays and scheduled_minutes(d, self._schedules) > 0
            ],
        }

    @_translated
    async def delete_absence(self, date: date) -> dict[str, Any]:
        if all(a.date != date for a in self.data.absences):
            raise ValidationError("absence_not_found")
        await self._commit(absences=[a for a in self.data.absences if a.date != date])
        return {}

    async def import_absence_mail(self, calendar: str) -> dict[str, Any]:
        try:
            uid = mail_import.uid_of(calendar)
            known = next((m for m in self.data.mail_imports if m.uid == uid), None)
            decision = mail_import.evaluate(calendar, known.sequence if known else None)
        except mail_import.MailError as err:
            _LOGGER.warning("Vacation mail not imported: %s", err.reason)
            await self._mail_notice("mail_invalid", "invalid")
            return {"result": "invalid", **NOTHING}
        own = set(known.absence_ids) if known else set()
        others = [a for a in self.data.absences if a.id not in own]
        removed = len(self.data.absences) - len(others)
        match decision:
            case mail_import.Ignore():
                return {"result": "ignored", **NOTHING}
            case mail_import.Ask():
                await self._mail_notice(
                    f"mail_ask_{decision.reason}",
                    decision.uid,
                    summary=decision.summary or "?",
                )
                return {"result": "asked", **NOTHING}
            case mail_import.Remove():
                await self._commit(
                    absences=others,
                    mail_imports=self._mail_record(uid, decision.sequence, ()),
                )
                await self._mail_dismiss(uid)
                result = "removed" if known is not None else "ignored"
                return {"result": result, "created": 0, "removed": removed}
        uid = decision.uid
        days, _ = self._split(decision.first, decision.last, decision.kind)
        try:
            self._check_absence(days, decision.kind, others, False)
        except ValidationError as err:
            days_text = str(err.placeholders.get("days", ""))
            await self._mail_notice("mail_conflict", uid, days=days_text)
            return {"result": "conflict", **NOTHING}
        created = [
            Absence(uuid.uuid4().hex, day, decision.kind, AbsenceSource.MANUAL)
            for day in days
        ]
        ids = tuple(a.id for a in created)
        await self._book(
            others, created, mail_imports=self._mail_record(uid, decision.sequence, ids)
        )
        await self._mail_dismiss(uid)
        if not created:
            key = "mail_no_days_removed" if removed else "mail_no_days"
            await self._mail_notice(key, uid)
        return {"result": "imported", "created": len(created), "removed": removed}

    def _mail_record(
        self, uid: str, sequence: int, ids: tuple[str, ...]
    ) -> list[MailImport]:
        rest = [m for m in self.data.mail_imports if m.uid != uid]
        return [*rest, MailImport(uid, sequence, ids)]

    async def _mail_service(self, service: str, uid: str, **data: Any) -> None:
        notice = "arbeitszeit_mail_" + hashlib.sha256(uid.encode()).hexdigest()[:12]
        await self.hass.services.async_call(
            "persistent_notification", service, {**data, "notification_id": notice}
        )

    async def _mail_notice(self, key: str, uid: str, **placeholders: str) -> None:
        texts = await translations(self.hass, "common")
        await self._mail_service(
            "create",
            uid,
            title=texts.get("mail_title", "Arbeitszeit"),
            message=fill(texts.get(key, key), placeholders),
        )

    async def _mail_dismiss(self, uid: str) -> None:
        await self._mail_service("dismiss", uid)

    @_translated
    async def adjust_balance(
        self, hours: str, reason: str, date: date | None = None
    ) -> dict[str, Any]:
        minutes = check.parse_hours(hours, allow_negative=True)
        adjustment = Adjustment(uuid.uuid4().hex, date or self.today, minutes, reason)
        await self._commit(adjustments=[*self.data.adjustments, adjustment])
        return {}

    @_translated
    async def set_booking(
        self, date: date, hours: str, note: str = ""
    ) -> dict[str, Any]:
        booking = Booking(date, check.parse_hours(hours), note)
        kept = [b for b in self.data.bookings if b.date != date]
        await self._commit(bookings=sorted([*kept, booking], key=lambda b: b.date))
        return {}

    @_translated
    async def delete_booking(self, date: date) -> dict[str, Any]:
        if all(b.date != date for b in self.data.bookings):
            raise ValidationError("booking_not_found")
        await self._commit(bookings=[b for b in self.data.bookings if b.date != date])
        return {}

    @_translated
    async def confirm_einsatz(self, alarm_time: datetime) -> dict[str, Any]:
        if self.engine is None:
            raise ValidationError("einsatz_no_match")
        mark = self.engine.checkpoint()
        outcome = self.engine.confirm_einsatz(self._aware(alarm_time))
        if outcome == "no_match":
            raise ValidationError("einsatz_no_match")
        if outcome == "confirmed":
            await self._persist(mark)
        return {}

    @_translated
    async def edit_einsatz(
        self,
        session_id: str | None = None,
        no_credit: bool | None = None,
        employer_credit_hours: str | None = None,
        credit_next_day: bool | None = None,
        clear_employer_credit: bool = False,
    ) -> dict[str, Any]:
        current = self._target(session_id)
        if current.kind is not SessionKind.EINSATZ:
            raise ValidationError("not_einsatz")
        if clear_employer_credit and employer_credit_hours is not None:
            raise ValidationError("employer_credit_conflict")
        changes: dict[str, Any] = {}
        if no_credit is not None:
            changes["no_credit"] = no_credit
        if clear_employer_credit:
            changes["employer_credit_minutes"] = None
        elif employer_credit_hours is not None:
            text = employer_credit_hours.strip()
            changes["employer_credit_minutes"] = (
                check.parse_hours(text) if text else None
            )
        if credit_next_day is None and not changes:
            raise ValidationError("nothing_to_change")
        if credit_next_day is not None:
            ledger = self._ledger(dt_util.now())
            check.check_credit_day(
                ledger.crosses_cutoff(current), too_long=ledger.needs_manual(current)
            )
            changes["credit_next_day"] = credit_next_day
        await self._commit(sessions=self._replaced(replace(current, **changes)))
        return {"session": self.label_of(current.id)}
