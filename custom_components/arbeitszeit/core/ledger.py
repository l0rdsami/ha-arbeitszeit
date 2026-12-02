"""Per-day, week and month figures, Einsatz credit and balance.

Only facts are stored; everything here is recomputed from them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING

from .model import AbsenceKind, BreakStatus, SessionKind
from .schedule import target_minutes

if TYPE_CHECKING:
    from collections.abc import Iterable
    from zoneinfo import ZoneInfo

    from .model import (
        Absence,
        Adjustment,
        BalanceBase,
        Booking,
        Schedule,
        Session,
    )

_EINSATZ_CUTOFF = time(22, 0)
ZERO = timedelta(0)


@dataclass(frozen=True)
class DayFigures:
    day: date
    target: timedelta
    worked: timedelta
    einsatz: timedelta
    credit: timedelta
    excluded: bool

    @property
    def credited(self) -> timedelta:
        return self.worked + self.credit

    @property
    def delta(self) -> timedelta:
        return self.credited - self.target


@dataclass(frozen=True)
class PeriodFigures:
    worked: timedelta
    credit: timedelta
    target: timedelta

    @property
    def credited(self) -> timedelta:
        return self.worked + self.credit

    @property
    def delta(self) -> timedelta:
        return self.credited - self.target


def _overlap(
    a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime
) -> timedelta:
    # Convert to UTC: aware datetimes sharing a tzinfo would subtract wall time.
    start = max(a_start.astimezone(UTC), b_start.astimezone(UTC))
    end = min(a_end.astimezone(UTC), b_end.astimezone(UTC))
    return max(end - start, ZERO)


class Ledger:
    """Read-only view over the stored facts at a given moment `now`."""

    def __init__(
        self,
        *,
        sessions: Iterable[Session],
        schedules: Iterable[Schedule],
        tz: ZoneInfo,
        now: datetime,
        base: BalanceBase,
        holidays: frozenset[date] = frozenset(),
        absences: Iterable[Absence] = (),
        adjustments: Iterable[Adjustment] = (),
        bookings: Iterable[Booking] = (),
        crediting: bool = True,
    ) -> None:
        self._sessions = list(sessions)
        self._schedules = list(schedules)
        self._tz = tz
        self._now = now
        self._base = base
        self._holidays = holidays
        self._absences = {a.date: a.kind for a in absences}
        self._adjustments = list(adjustments)
        self._bookings = {b.date: b.minutes for b in bookings}
        self._crediting = crediting

    # -- helpers -------------------------------------------------------

    @property
    def today(self) -> date:
        return self._now.astimezone(self._tz).date()

    def _at(self, day: date, at: time = time(0)) -> datetime:
        return datetime.combine(day, at, tzinfo=self._tz)

    def _end(self, session: Session) -> datetime:
        return session.end if session.end is not None else self._now

    def _target(self, day: date) -> int:
        return target_minutes(
            day,
            self._schedules,
            self._holidays,
            self._absences.get(day),
        )

    def _worked(self, day: date) -> timedelta:
        lo, hi = self._at(day), self._at(day + timedelta(days=1))
        total = ZERO
        for s in self._sessions:
            if s.kind is not SessionKind.WORK:
                continue
            total += _overlap(s.start, self._end(s), lo, hi)
            for b in s.breaks:
                if b.status is BreakStatus.DEDUCTED:
                    total -= _overlap(b.start, b.end, lo, hi)
        return total

    def _einsatz_window(self, day: date) -> tuple[datetime, datetime]:
        return (
            self._at(day - timedelta(days=1), _EINSATZ_CUTOFF),
            self._at(day, _EINSATZ_CUTOFF),
        )

    def _einsatz_day(self, moment: datetime) -> date:
        local = moment.astimezone(self._tz)
        if local.time() >= _EINSATZ_CUTOFF:
            return local.date() + timedelta(days=1)
        return local.date()

    def _credit_day(self, s: Session) -> date:
        """The calendar day the call started, or the one after."""
        first = s.start.astimezone(self._tz).date()
        return first + timedelta(days=1) if s.credit_next_day else first

    def _last_instant(self, s: Session) -> datetime:
        end = self._end(s)
        return end - timedelta(microseconds=1) if end > s.start else end

    def crosses_cutoff(self, s: Session) -> bool:
        last = self._last_instant(s)
        return self._einsatz_day(s.start) != self._einsatz_day(last)

    def needs_manual(self, s: Session) -> bool:
        """Longer than the flag can place: >2 calendar days or >1 22:00 marks."""
        last = self._last_instant(s)
        calendar = (
            last.astimezone(self._tz).date() - s.start.astimezone(self._tz).date()
        )
        marks = self._einsatz_day(last) - self._einsatz_day(s.start)
        return calendar > timedelta(days=1) or marks > timedelta(days=1)

    def _creditable_call(self, s: Session) -> bool:
        return s.kind is SessionKind.EINSATZ and s.confirmed and not s.no_credit

    def needs_credit_day(self) -> list[Session]:
        """Credited calls over the 22:00 mark whose day the user has not chosen."""
        return [
            s
            for s in self._sessions
            if self._creditable_call(s)
            and s.credit_next_day is None
            and self.crosses_cutoff(s)
            and not self.needs_manual(s)
        ]

    def needs_manual_handling(self) -> list[Session]:
        """Credited calls too long for the next-day flag to place."""
        return [
            s
            for s in self._sessions
            if self._creditable_call(s) and self.needs_manual(s)
        ]

    def _einsatz_sessions(self, day: date) -> list[tuple[Session, timedelta, bool]]:
        """(call, duration on `day`, creditable) for the calls touching `day`."""
        lo, hi = self._einsatz_window(day)
        found = []
        for s in self._sessions:
            if s.kind is not SessionKind.EINSATZ:
                continue
            if not self.crosses_cutoff(s):
                part, creditable = _overlap(s.start, self._end(s), lo, hi), True
            elif s.credit_next_day is None or self.needs_manual(s):
                # shown split by the 22:00 rule, but credited nowhere yet
                part, creditable = _overlap(s.start, self._end(s), lo, hi), False
            elif day == self._credit_day(s):
                part, creditable = self._end(s) - s.start, True
            else:
                continue
            if part > ZERO:
                found.append((s, part, creditable))
        return found

    def _credit(
        self,
        calls: list[tuple[Session, timedelta, bool]],
        target: timedelta,
        worked: timedelta,
    ) -> timedelta:
        if not self._crediting:
            return ZERO
        eligible = [
            (s, d) for s, d, ok in calls if ok and s.confirmed and not s.no_credit
        ]
        employer = sum(
            (
                timedelta(minutes=s.employer_credit_minutes)
                for s, _ in eligible
                if s.employer_credit_minutes is not None
            ),
            ZERO,
        )
        rest = sum((d for s, d in eligible if s.employer_credit_minutes is None), ZERO)
        room = max(ZERO, target - worked - employer)
        return employer + min(rest, room)

    # -- per day -------------------------------------------------------

    def day(self, day: date) -> DayFigures:
        target = timedelta(minutes=self._target(day))
        worked = self._worked(day)
        calls = self._einsatz_sessions(day)
        return DayFigures(
            day=day,
            target=target,
            worked=worked,
            einsatz=sum((d for _, d, _ in calls), ZERO),
            credit=self._credit(calls, target, worked),
            excluded=self._absences.get(day) is AbsenceKind.BUEROTAG,
        )

    def _period(self, days: Iterable[date]) -> PeriodFigures:
        figures = [f for f in map(self.day, days) if not f.excluded]
        return PeriodFigures(
            worked=sum((f.worked for f in figures), ZERO),
            credit=sum((f.credit for f in figures), ZERO),
            target=sum((f.target for f in figures), ZERO),
        )

    def week(self, day: date) -> PeriodFigures:
        monday = day - timedelta(days=day.weekday())
        return self._period(monday + timedelta(days=i) for i in range(7))

    def month(self, day: date) -> PeriodFigures:
        first = day.replace(day=1)
        days = []
        current = first
        while current.month == first.month:
            days.append(current)
            current += timedelta(days=1)
        return self._period(days)

    # -- balance -------------------------------------------------------

    def balance(self) -> timedelta:
        """Start balance + closed days + adjustments up to and including today."""
        start, today = self._base.start_date, self.today
        total = timedelta(minutes=self._base.start_minutes)
        day = start
        while day < today:
            figures = self.day(day)
            if not figures.excluded:
                total += figures.delta
            day += timedelta(days=1)
        total += sum(
            (
                timedelta(minutes=a.minutes)
                for a in self._adjustments
                if start <= a.date <= today
            ),
            ZERO,
        )
        return total

    def balance_incl_today(self) -> timedelta:
        if self.today < self._base.start_date:
            return self.balance()  # the balance has not started: today is not in it
        today = self.day(self.today)
        return self.balance() + (ZERO if today.excluded else today.delta)

    # -- booked hours (comparison only, never part of the balance) ------

    def booked_diff(self, day: date) -> timedelta | None:
        if day not in self._bookings:
            return None
        figures = self.day(day)
        # On a Bürotag only the tracked home-office time is compared; an
        # employer credit override must not leak into it.
        tracked = figures.worked if figures.excluded else figures.credited
        return timedelta(minutes=self._bookings[day]) - tracked

    def booked_diff_week(self, day: date) -> timedelta:
        monday = day - timedelta(days=day.weekday())
        return self._sum_diffs(monday + timedelta(days=i) for i in range(7))

    def booked_diff_total(self) -> timedelta:
        start, today = self._base.start_date, self.today
        return self._sum_diffs(d for d in self._bookings if start <= d <= today)

    def _sum_diffs(self, days: Iterable[date]) -> timedelta:
        return sum(
            (diff for d in days if (diff := self.booked_diff(d)) is not None), ZERO
        )
