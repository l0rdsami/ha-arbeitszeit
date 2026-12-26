from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING

from .model import AbsenceKind, BreakStatus, SessionKind
from .schedule import target_minutes, week_start

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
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
_WORKING_ABSENCES = (AbsenceKind.BUEROTAG, AbsenceKind.GLEITTAG)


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


@dataclass(frozen=True)
class DayFigures(PeriodFigures):
    day: date
    einsatz: timedelta
    excluded: bool
    booked: timedelta | None = None
    flex: bool = False
    buerotag: bool = False
    office: timedelta | None = None

    @property
    def home(self) -> timedelta:
        return self.worked - (self.office or ZERO)

    @property
    def diff(self) -> timedelta | None:
        if self.booked is None:
            return None
        return self.booked - (self.home if self.buerotag else self.credited)

    @property
    def recorded(self) -> timedelta:
        return self.home if self.buerotag else self.credited

    @property
    def bookable(self) -> bool:
        if self.buerotag:
            return self.home > ZERO
        return bool((self.target and not self.flex) or self.worked)

    @property
    def needs_booking(self) -> bool:
        return self.booked is None and self.recorded > ZERO


@dataclass(frozen=True)
class ExportDay:
    figures: DayFigures
    holiday: bool
    absence: AbsenceKind | None
    begin: datetime | None
    end: datetime | None
    breaks: timedelta | None
    balance: timedelta
    correction: timedelta | None = None


def _overlap(
    a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime
) -> timedelta:
    start = max(a_start.astimezone(UTC), b_start.astimezone(UTC))
    end = min(a_end.astimezone(UTC), b_end.astimezone(UTC))
    return max(end - start, ZERO)


class Ledger:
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
        absences = list(absences)
        self._absences = {a.date: a.kind for a in absences}
        self._office = {
            a.date: timedelta(minutes=a.office_minutes)
            for a in absences
            if a.kind is AbsenceKind.BUEROTAG and a.office_minutes is not None
        }
        self._adjustments = list(adjustments)
        self._bookings = {b.date: timedelta(minutes=b.minutes) for b in bookings}
        self._crediting = crediting
        self._work_days: defaultdict[date, list[Session]] = defaultdict(list)
        self._call_days: defaultdict[date, list[Session]] = defaultdict(list)
        for s in self._sessions:
            for day in self._touched(s):
                (self._work_days if s.kind is SessionKind.WORK else self._call_days)[
                    day
                ].append(s)

    def _local_date(self, moment: datetime) -> date:
        return moment.astimezone(self._tz).date()

    def _touched(self, s: Session) -> Iterator[date]:
        first, last = s.start, max(self._end(s), s.start)
        if s.kind is SessionKind.WORK:
            span = [self._local_date(first), self._local_date(last)]
        else:
            credit = self._local_date(s.start)
            span = [
                self._einsatz_day(s.start),
                self._einsatz_day(max(self._last_instant(s), s.start)),
                credit,
                credit + timedelta(days=1),
            ]
        for i in range((max(span) - min(span)).days + 1):
            yield min(span) + timedelta(days=i)

    @property
    def today(self) -> date:
        return self._now.astimezone(self._tz).date()

    def _at(self, day: date, at: time = time(0)) -> datetime:
        return datetime.combine(day, at, tzinfo=self._tz)

    def _end(self, session: Session) -> datetime:
        return session.end if session.end is not None else self._now

    def _target(self, day: date) -> int:
        absence = None if day in self._office else self._absences.get(day)
        return target_minutes(day, self._schedules, self._holidays, absence)

    def _work(
        self, day: date
    ) -> tuple[timedelta, datetime | None, datetime | None, timedelta]:
        lo, hi = self._at(day), self._at(day + timedelta(days=1))
        total = breaks = ZERO
        begin = end = None
        running = False
        for s in self._work_days.get(day, ()):
            stop = self._end(s)
            part = _overlap(s.start, stop, lo, hi)
            if part > ZERO:
                begin = min(begin or hi, max(s.start, lo))
                end = max(end or lo, min(stop, hi))
                running = running or (s.end is None and stop < hi)
            total += part
            for b in s.breaks:
                if b.status is BreakStatus.DEDUCTED:
                    breaks += _overlap(b.start, b.end, max(lo, s.start), min(hi, stop))
        return total - breaks, begin, None if running else end, breaks

    def session_worked(self, s: Session) -> timedelta:
        end = self._end(s)
        breaks = sum(
            (
                _overlap(b.start, b.end, s.start, end)
                for b in s.breaks
                if b.status is BreakStatus.DEDUCTED
            ),
            ZERO,
        )
        return _overlap(s.start, end, s.start, end) - breaks

    def _worked(self, day: date) -> timedelta:
        return self._work(day)[0] + self._office.get(day, ZERO)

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
        first = self._local_date(s.start)
        return first + timedelta(days=1) if s.credit_next_day else first

    def _last_instant(self, s: Session) -> datetime:
        end = self._end(s)
        return end - timedelta(microseconds=1) if end > s.start else end

    def crosses_cutoff(self, s: Session) -> bool:
        last = self._last_instant(s)
        return self._einsatz_day(s.start) != self._einsatz_day(last)

    def _free(self, day: date) -> bool:
        return (
            self._target(day) == 0 and self._absences.get(day) not in _WORKING_ABSENCES
        )

    def on_free_days(self, s: Session) -> bool:
        first = self._local_date(s.start)
        days = (
            first,
            first + timedelta(days=1),
            self._einsatz_day(self._last_instant(s)),
        )
        return all(self._free(day) for day in days)

    def credit_date(self, s: Session) -> date | None:
        if not self.crosses_cutoff(s):
            return self._einsatz_day(s.start)
        if s.credit_next_day is None or self.needs_manual(s):
            return None
        return self._credit_day(s)

    def carried(self, day: date) -> list[tuple[Session, timedelta]]:
        target = timedelta(minutes=self._target(day))
        calls = self._einsatz_sessions(day)
        return [
            (s, part)
            for s, part in self._shares(calls, target, self._worked(day))
            if part > ZERO and self._local_date(s.start) != day
        ]

    def needs_manual(self, s: Session) -> bool:
        last = self._last_instant(s)
        calendar = self._local_date(last) - self._local_date(s.start)
        marks = self._einsatz_day(last) - self._einsatz_day(s.start)
        return calendar > timedelta(days=1) or marks > timedelta(days=1)

    def _creditable_call(self, s: Session) -> bool:
        return s.kind is SessionKind.EINSATZ and s.confirmed and not s.no_credit

    def needs_credit_day(self) -> list[Session]:
        return [
            s
            for s in self._sessions
            if self._creditable_call(s)
            and s.credit_next_day is None
            and self.crosses_cutoff(s)
            and not self.needs_manual(s)
        ]

    def needs_manual_handling(self) -> list[Session]:
        return [
            s
            for s in self._sessions
            if self._creditable_call(s) and self.needs_manual(s)
        ]

    def _could_credit(self, s: Session, day: date) -> bool:
        if s.employer_credit_minutes is not None:
            return s.employer_credit_minutes > 0
        target, worked = timedelta(minutes=self._target(day)), self._worked(day)
        others = [call for call in self._einsatz_sessions(day) if call[0] is not s]
        taken = sum((part for _, part in self._shares(others, target, worked)), ZERO)
        return target - worked - taken > ZERO

    def credit_questions(self) -> list[Session]:
        if not self._crediting:
            return []
        return [
            s
            for s in self.needs_credit_day()
            if s.end is not None
            and self._local_date(s.start) >= self.start_date
            and any(
                self._could_credit(s, self._local_date(s.start) + timedelta(days=i))
                for i in (0, 1)
            )
        ]

    def credited(self, s: Session) -> timedelta:
        total = ZERO
        for day in self._touched(s):
            target, worked = timedelta(minutes=self._target(day)), self._worked(day)
            shares = self._shares(self._einsatz_sessions(day), target, worked)
            total += sum((part for other, part in shares if other is s), ZERO)
        return total

    def _einsatz_sessions(self, day: date) -> list[tuple[Session, timedelta, bool]]:
        lo, hi = self._einsatz_window(day)
        found = []
        for s in self._call_days.get(day, ()):
            if not self.crosses_cutoff(s):
                part, creditable = _overlap(s.start, self._end(s), lo, hi), True
            elif s.credit_next_day is None or self.needs_manual(s):
                part, creditable = _overlap(s.start, self._end(s), lo, hi), False
            elif day == self._credit_day(s):
                part, creditable = self._end(s) - s.start, True
            else:
                continue
            if part > ZERO:
                found.append((s, part, creditable))
        return found

    def _shares(
        self,
        calls: list[tuple[Session, timedelta, bool]],
        target: timedelta,
        worked: timedelta,
    ) -> list[tuple[Session, timedelta]]:
        if not self._crediting:
            return []
        eligible = sorted(
            ((s, d) for s, d, ok in calls if ok and s.confirmed and not s.no_credit),
            key=lambda call: call[0].start,
        )
        employer = {
            s.id: timedelta(minutes=s.employer_credit_minutes)
            for s, _ in eligible
            if s.employer_credit_minutes is not None
        }
        room = max(ZERO, target - worked - sum(employer.values(), ZERO))
        shares = []
        for s, duration in eligible:
            part = employer.get(s.id)
            if part is None:
                part = min(duration, room)
                room -= part
            shares.append((s, part))
        return shares

    def day(self, day: date) -> DayFigures:
        target = timedelta(minutes=self._target(day))
        worked = self._worked(day)
        calls = self._einsatz_sessions(day)
        return DayFigures(
            day=day,
            target=target,
            worked=worked,
            einsatz=sum((d for _, d, _ in calls), ZERO),
            credit=sum((c for _, c in self._shares(calls, target, worked)), ZERO),
            excluded=self._absences.get(day) is AbsenceKind.BUEROTAG
            and day not in self._office,
            booked=self._bookings.get(day),
            flex=self._absences.get(day) is AbsenceKind.GLEITTAG,
            buerotag=self._absences.get(day) is AbsenceKind.BUEROTAG,
            office=self._office.get(day),
        )

    def days(self, first: date, count: int) -> list[DayFigures]:
        return [self.day(first + timedelta(days=i)) for i in range(count)]

    def week_days(self, day: date) -> list[DayFigures]:
        return self.days(week_start(day), 7)

    @staticmethod
    def period(days: Iterable[DayFigures]) -> PeriodFigures:
        figures = [f for f in days if not f.excluded]
        return PeriodFigures(
            worked=sum((f.worked for f in figures), ZERO),
            credit=sum((f.credit for f in figures), ZERO),
            target=sum((f.target for f in figures), ZERO),
        )

    @property
    def start_date(self) -> date:
        return self._base.start_date

    def month(self, day: date, counted_from: date | None = None) -> PeriodFigures:
        first = day.replace(day=1)
        begin = max(first, counted_from) if counted_from else first
        length = monthrange(day.year, day.month)[1] - (begin - first).days
        return self.period(self.days(begin, max(length, 0)))

    def _total(self, before: date, adjusted: date) -> timedelta:
        start = self._base.start_date
        total = timedelta(minutes=self._base.start_minutes)
        total += sum(
            (
                f.delta
                for f in self.days(start, (before - start).days)
                if not f.excluded
            ),
            ZERO,
        )
        return total + sum(
            (
                timedelta(minutes=a.minutes)
                for a in self._adjustments
                if start <= a.date <= adjusted
            ),
            ZERO,
        )

    def balances(self) -> tuple[timedelta, timedelta]:
        today = self.today
        total = self._total(today, today)
        if today < self._base.start_date:
            return total, total
        now = self.day(today)
        return total, total + (ZERO if now.excluded else now.delta)

    def closing_balance(self, last: date) -> timedelta:
        return self._total(last + timedelta(days=1), last)

    def export_days(self, first: date, last: date) -> list[ExportDay]:
        balance = self.closing_balance(first - timedelta(days=1))
        rows = []
        for figures in self.days(first, (last - first).days + 1):
            day = figures.day
            if not figures.excluded:
                balance += figures.delta
            corrections = [a.minutes for a in self._adjustments if a.date == day]
            correction = timedelta(minutes=sum(corrections)) if corrections else None
            balance += correction or ZERO
            _, begin, end, breaks = self._work(day)
            rows.append(
                ExportDay(
                    figures=figures,
                    holiday=day in self._holidays,
                    absence=self._absences.get(day),
                    begin=begin,
                    end=end,
                    breaks=None if begin is None else breaks,
                    balance=balance,
                    correction=correction,
                )
            )
        return rows

    @staticmethod
    def booked_diff(days: Iterable[DayFigures]) -> timedelta:
        return sum((f.diff for f in days if f.diff is not None), ZERO)

    def booked_diff_total(self) -> timedelta:
        start, today = self._base.start_date, self.today
        return self.booked_diff(
            self.day(d) for d in self._bookings if start <= d <= today
        )
