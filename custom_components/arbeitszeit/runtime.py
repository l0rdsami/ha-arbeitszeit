"""Wires the store and the pure core to Home Assistant: operations and figures.

Every operation validates first, changes the in-memory data, saves at once and
then tells the entities to update. Totals are never stored; `summary` is
recomputed from the facts after each change and once a minute.
"""

from __future__ import annotations

import functools
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_UPDATED
from .core import validation
from .core.ledger import DayFigures, Ledger, PeriodFigures
from .core.model import (
    Absence,
    AbsenceKind,
    AbsenceSource,
    Adjustment,
    BalanceBase,
    Booking,
    Schedule,
    Session,
    SessionKind,
    SessionSource,
)
from .core.schedule import resolve_holidays
from .core.validation import ValidationError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from zoneinfo import ZoneInfo

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .store import ArbeitszeitStore

# Until the options flow exists: Mo-Fr 7 h from the beginning of time.
DEFAULT_SCHEDULE = Schedule(date(2000, 1, 1), (420, 420, 420, 420, 420, 0, 0))
ZERO = timedelta(0)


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


def _fail(key: str) -> ValidationError:
    return ValidationError(key)


class Runtime:
    """Operations on the data and the figures derived from it."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, store: ArbeitszeitStore
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.store = store
        self.summary = self._summarise()

    # -- plumbing ------------------------------------------------------

    def __getattr__(self, name: str) -> Any:
        """`data`, `async_save`, `schedule_save`, `async_flush`: the store's own."""
        return getattr(self.store, name)

    @property
    def tz(self) -> ZoneInfo:
        return dt_util.get_default_time_zone()

    def refresh(self) -> None:
        """Recompute the figures and let every entity update."""
        self.summary = self._summarise()
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)

    async def _commit(self) -> None:
        await self.store.async_save()
        self.refresh()

    def _ledger(self, now: datetime) -> Ledger:
        data = self.data
        base = data.balance_base or BalanceBase(
            self.entry.created_at.astimezone(self.tz).date()
        )
        return Ledger(
            sessions=data.sessions,
            schedules=data.schedules or [DEFAULT_SCHEDULE],
            tz=self.tz,
            now=now,
            base=base,
            holidays=resolve_holidays(None, data.holidays),
            absences=data.absences,
            adjustments=data.adjustments,
            bookings=data.bookings,
        )

    def _aware(self, value: datetime) -> datetime:
        """A naive datetime from a form is local wall time."""
        return value if value.tzinfo else value.replace(tzinfo=self.tz)

    def _open_work(self) -> Session | None:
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
        raise _fail("session_not_found")

    def _put_session(self, new: Session) -> None:
        self.data.sessions = [new if s.id == new.id else s for s in self.data.sessions]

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
            open_session=self._open_work(),
            needs_credit_day=ledger.needs_credit_day(),
            needs_manual=ledger.needs_manual_handling(),
        )

    # -- work sessions -------------------------------------------------

    @_translated
    async def start(self, start: datetime | None = None) -> str:
        """Open a work session at `start` (default now)."""
        if self._open_work() is not None:
            raise _fail("session_already_open")
        begin = self._aware(start) if start else dt_util.now()
        validation.check_no_overlap(self.data.sessions, SessionKind.WORK, begin, None)
        session = Session(
            id=uuid.uuid4().hex,
            kind=SessionKind.WORK,
            start=begin,
            source=SessionSource.MANUAL,
        )
        self.data.sessions = [*self.data.sessions, session]
        await self._commit()
        return session.id

    @_translated
    async def stop(self, end: datetime | None = None) -> None:
        """Close the open work session at `end` (default now)."""
        current = self._open_work()
        if current is None:
            raise _fail("no_open_session")
        finish = self._aware(end) if end else dt_util.now()
        validation.check_times(current.start, finish)
        validation.check_no_overlap(
            self.data.sessions, SessionKind.WORK, current.start, finish, current.id
        )
        self._put_session(replace(current, end=finish))
        await self._commit()

    @_translated
    async def discard_current(self) -> None:
        current = self._open_work()
        if current is None:
            raise _fail("no_open_session")
        self.data.sessions = [s for s in self.data.sessions if s.id != current.id]
        await self._commit()

    @_translated
    async def add_session(
        self, day: date, start: time, end: time, kind: SessionKind, note: str
    ) -> str:
        begin = datetime.combine(day, start, tzinfo=self.tz)
        finish = datetime.combine(day, end, tzinfo=self.tz)
        validation.check_times(begin, finish)
        validation.check_no_overlap(self.data.sessions, kind, begin, finish)
        session = Session(
            id=uuid.uuid4().hex,
            kind=kind,
            start=begin,
            end=finish,
            source=SessionSource.MANUAL,
            note=note,
        )
        self.data.sessions = [*self.data.sessions, session]
        await self._commit()
        return session.id

    @_translated
    async def edit_session(
        self,
        session_id: str,
        start: datetime | None,
        end: datetime | None,
        note: str | None,
    ) -> None:
        current = self._session(session_id)
        if start is None and end is None and note is None:
            raise _fail("nothing_to_change")
        begin = self._aware(start) if start else current.start
        finish = self._aware(end) if end else current.end
        validation.check_times(begin, finish)
        validation.check_no_overlap(
            self.data.sessions, current.kind, begin, finish, current.id
        )
        self._put_session(
            replace(
                current,
                start=begin,
                end=finish,
                note=current.note if note is None else note,
                source=SessionSource.EDITED,
            )
        )
        await self._commit()

    @_translated
    async def delete_session(self, session_id: str) -> None:
        current = self._session(session_id)
        self.data.sessions = [s for s in self.data.sessions if s.id != current.id]
        await self._commit()

    # -- absences ------------------------------------------------------

    @_translated
    async def add_absence(
        self, first: date, last: date, kind: AbsenceKind, note: str, force: bool
    ) -> dict[str, Any]:
        holidays = resolve_holidays(None, self.data.holidays)
        days, skipped = validation.split_absence_days(
            first, last, self.data.schedules or [DEFAULT_SCHEDULE], holidays
        )
        if not days:
            raise _fail("no_days_to_book")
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
        self.data.absences = sorted([*kept, *created], key=lambda a: a.date)
        await self._commit()
        return {
            "created": len(created),
            "skipped": [d.isoformat() for d in skipped],
        }

    @_translated
    async def delete_absence(self, day: date) -> None:
        if all(a.date != day for a in self.data.absences):
            raise _fail("absence_not_found")
        self.data.absences = [a for a in self.data.absences if a.date != day]
        await self._commit()

    # -- balance, bookings ---------------------------------------------

    @_translated
    async def adjust_balance(self, hours: str, reason: str, day: date | None) -> None:
        minutes = validation.parse_hours(hours, allow_negative=True)
        when = day or dt_util.now().date()
        adjustment = Adjustment(uuid.uuid4().hex, when, minutes, reason)
        self.data.adjustments = [*self.data.adjustments, adjustment]
        await self._commit()

    @_translated
    async def set_booking(self, day: date, hours: str, note: str) -> None:
        minutes = validation.parse_hours(hours)
        kept = [b for b in self.data.bookings if b.date != day]
        self.data.bookings = sorted(
            [*kept, Booking(day, minutes, note)], key=lambda b: b.date
        )
        await self._commit()

    @_translated
    async def delete_booking(self, day: date) -> None:
        if all(b.date != day for b in self.data.bookings):
            raise _fail("booking_not_found")
        self.data.bookings = [b for b in self.data.bookings if b.date != day]
        await self._commit()

    # -- Einsatz -------------------------------------------------------

    @_translated
    async def edit_einsatz(
        self,
        session_id: str,
        no_credit: bool | None,
        employer_credit_hours: str | None,
        credit_next_day: bool | None,
    ) -> None:
        current = self._session(session_id)
        if current.kind is not SessionKind.EINSATZ:
            raise _fail("not_einsatz")
        if (no_credit, employer_credit_hours, credit_next_day) == (None, None, None):
            raise _fail("nothing_to_change")
        changes: dict[str, Any] = {}
        if no_credit is not None:
            changes["no_credit"] = no_credit
        if employer_credit_hours is not None:
            changes["employer_credit_minutes"] = (
                None
                if not employer_credit_hours.strip()
                else validation.parse_hours(employer_credit_hours)
            )
        if credit_next_day is not None:
            ledger = self._ledger(dt_util.now())
            validation.check_credit_day(ledger.crosses_cutoff(current))
            changes["credit_next_day"] = credit_next_day
        self._put_session(replace(current, **changes))
        await self._commit()
