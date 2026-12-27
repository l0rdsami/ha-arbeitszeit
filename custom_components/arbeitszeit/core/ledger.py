from calendar import monthrange
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING

from .entries import TOLERANCE, Workday, balance_day, day_entries, joined
from .model import AbsenceKind, BreakStatus, SessionKind
from .schedule import target_minutes, week_start

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from zoneinfo import ZoneInfo

    from .entries import Entry
    from .model import (
        Absence,
        BalanceBase,
        Booking,
        Schedule,
        Session,
    )

_EINSATZ_CUTOFF = time(22, 0)
ZERO = timedelta(0)
_MINUTE = timedelta(minutes=1)
_CREDIT_DAYS = 14
_WORKING_ABSENCES = (AbsenceKind.BUEROTAG, AbsenceKind.GLEITTAG)


@dataclass(frozen=True)
class PeriodFigures:
    worked: timedelta
    credit: timedelta
    target: timedelta
    estimated: timedelta

    @property
    def credited(self) -> timedelta:
        return self.worked + self.credit


@dataclass(frozen=True)
class DayFigures(PeriodFigures):
    day: date
    einsatz: timedelta
    buerotag: bool = False


@dataclass(frozen=True)
class ExportDay:
    figures: DayFigures
    holiday: bool
    absence: AbsenceKind | None
    begin: datetime | None
    end: datetime | None
    breaks: timedelta | None


def _overlap(
    a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime
) -> timedelta:
    start = max(a_start.astimezone(UTC), b_start.astimezone(UTC))
    end = min(a_end.astimezone(UTC), b_end.astimezone(UTC))
    return max(end - start, ZERO)


def _minutes(span: timedelta) -> int:
    return int(span / _MINUTE + 0.5)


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
        self._bookings = {b.date: timedelta(minutes=b.minutes) for b in bookings}
        self._crediting = crediting
        self._work_days: defaultdict[date, list[Session]] = defaultdict(list)
        self._call_days: defaultdict[date, list[Session]] = defaultdict(list)
        for s in self._sessions:
            for day in self._touched(s):
                (self._work_days if s.kind is SessionKind.WORK else self._call_days)[
                    day
                ].append(s)
        self._entered: dict[date, dict[date, tuple[str, int]]] = {}

    def _local_date(self, moment: datetime) -> date:
        return moment.astimezone(self._tz).date()

    def _touched(self, s: Session) -> Iterator[date]:
        first, last = s.start, max(self._end(s), s.start)
        if s.kind is SessionKind.WORK:
            low, high = self._local_date(first), self._local_date(last)
        else:
            low, high = self._einsatz_day(first), self.einsatz_date(s)
        for i in range((high - low).days + 1):
            yield low + timedelta(days=i)

    @property
    def today(self) -> date:
        return self._now.astimezone(self._tz).date()

    def _at(self, day: date, at: time = time(0)) -> datetime:
        return datetime.combine(day, at, tzinfo=self._tz)

    def _end(self, session: Session) -> datetime:
        return session.end if session.end is not None else self._now

    def _target(self, day: date) -> int:
        return target_minutes(
            day, self._schedules, self._holidays, self._absences.get(day)
        )

    def _room(self, day: date) -> timedelta:
        absence = self._absences.get(day)
        if absence is AbsenceKind.GLEITTAG:
            absence = None
        return timedelta(
            minutes=target_minutes(day, self._schedules, self._holidays, absence)
        )

    def _work(
        self, day: date, until: datetime | None = None
    ) -> tuple[timedelta, datetime | None, datetime | None, timedelta]:
        lo, hi = self._at(day), self._at(day + timedelta(days=1))
        hi = min(hi, until or hi)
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

    def einsatz_date(self, s: Session) -> date:
        end = self._end(s)
        last = end - timedelta(microseconds=1) if end > s.start else end
        return self._einsatz_day(last)

    def _free(self, day: date) -> bool:
        return (
            self._target(day) == 0 and self._absences.get(day) not in _WORKING_ABSENCES
        )

    def on_free_days(self, s: Session) -> bool:
        first = self._local_date(s.start)
        days = (
            first,
            first + timedelta(days=1),
            self.einsatz_date(s),
        )
        return all(self._free(day) for day in days)

    def credit_date(self, s: Session) -> date | None:
        end = self.einsatz_date(s)
        split = s.employer_credit_minutes is None and self._einsatz_day(s.start) != end
        return None if split else end

    def carried(self, day: date) -> list[tuple[Session, timedelta]]:
        return [
            (s, part)
            for s, part in self._shares(day)
            if part > ZERO and self._local_date(s.start) != day
        ]

    def estimated(self, s: Session) -> bool:
        return (
            self._crediting
            and s.confirmed
            and not s.no_credit
            and s.employer_credit_minutes is None
        )

    def open_calls(self) -> list[Session]:
        return [
            s
            for s in self._sessions
            if s.kind is SessionKind.EINSATZ
            and s.end is not None
            and self.estimated(s)
            and self.einsatz_date(s) >= self.start_date
        ]

    def credited(self, s: Session) -> timedelta:
        return sum(
            (
                part
                for day in self._touched(s)
                for other, part in self._shares(day)
                if other is s
            ),
            ZERO,
        )

    def _calls(self, day: date) -> list[tuple[Session, timedelta]]:
        lo, hi = self._einsatz_window(day)
        return [
            (s, _overlap(s.start, self._end(s), lo, hi))
            for s in sorted(self._call_days.get(day, ()), key=lambda s: s.start)
        ]

    def _counted_calls(self, day: date) -> list[tuple[Session, timedelta]]:
        if not self._crediting:
            return []
        return [(s, d) for s, d in self._calls(day) if s.confirmed and not s.no_credit]

    def _workday(self, day: date) -> Workday:
        absence = self._absences.get(day)
        office = absence is AbsenceKind.BUEROTAG
        calls = self._counted_calls(day)
        alarms = [s.start for s, _ in calls if self._local_date(s.start) == day]
        evening = [d for s, d in calls if self._local_date(s.start) < day]
        before = self._work(day, min(alarms))[0] if alarms else ZERO
        return Workday(
            day=day,
            work=_minutes(self._work(day)[0]),
            target=self._target(day),
            normal=target_minutes(day, self._schedules, frozenset(), None),
            free=day in self._holidays or (absence is not None and not office),
            office=office,
            called=sum((d for _, d in calls), ZERO) / _MINUTE,
            before=before / _MINUTE,
            evening=sum(evening, ZERO) / _MINUTE,
        )

    def _workdays(self, monday: date) -> list[Workday]:
        return [self._workday(monday + timedelta(days=i)) for i in range(5)]

    def _day_entries(self, monday: date) -> dict[date, tuple[str, int]]:
        if monday not in self._entered:
            days = self._workdays(monday)
            total = _minutes(self.week_booking(monday)[0])
            self._entered[monday] = day_entries(days, total)
        return self._entered[monday]

    def entries(self, monday: date) -> list[Entry]:
        return joined(self._day_entries(monday))

    def booking_day(self, monday: date) -> date | None:
        day = balance_day(self._workdays(monday))
        return None if day.free else day.day

    def shown_entries(self, monday: date) -> list[Entry]:
        counted = monday >= week_start(self.start_date) and self.left(monday) != ZERO
        if not counted or self.today < balance_day(self._workdays(monday)).day:
            return []
        return self.entries(monday)

    def _shares(self, day: date) -> list[tuple[Session, timedelta]]:
        calls = self._counted_calls(day)
        entered = self._day_entries(week_start(day)).get(day) if calls else None
        stated = {
            s.id: timedelta(minutes=s.employer_credit_minutes)
            for s, _ in calls
            if s.employer_credit_minutes is not None and self.einsatz_date(s) == day
        }
        used = timedelta(minutes=entered[1] if entered else 0)
        room = max(ZERO, self._room(day) - used - sum(stated.values(), ZERO))
        office = self._absences.get(day) is AbsenceKind.BUEROTAG
        shares = []
        for s, duration in calls:
            if s.employer_credit_minutes is not None:
                part = stated.get(s.id, ZERO)
            elif office:
                part = duration
            else:
                part = min(duration, room)
                room -= part
            shares.append((s, part))
        return shares

    def day(self, day: date) -> DayFigures:
        worked = self._work(day)[0]
        shares = self._shares(day)
        return DayFigures(
            day=day,
            target=timedelta(minutes=self._target(day)),
            worked=worked,
            einsatz=sum((d for _, d in self._calls(day)), ZERO),
            credit=sum((part for _, part in shares), ZERO),
            estimated=sum(
                (part for s, part in shares if s.employer_credit_minutes is None), ZERO
            ),
            buerotag=self._absences.get(day) is AbsenceKind.BUEROTAG,
        )

    def days(self, first: date, count: int) -> list[DayFigures]:
        return [self.day(first + timedelta(days=i)) for i in range(count)]

    def week_days(self, day: date) -> list[DayFigures]:
        return self.days(week_start(day), 7)

    @staticmethod
    def period(days: Iterable[DayFigures]) -> PeriodFigures:
        figures = list(days)
        return PeriodFigures(
            worked=sum((f.worked for f in figures), ZERO),
            credit=sum((f.credit for f in figures), ZERO),
            target=sum((f.target for f in figures), ZERO),
            estimated=sum((f.estimated for f in figures), ZERO),
        )

    @property
    def start_date(self) -> date:
        return self._base.start_date

    def month(self, day: date, counted_from: date | None = None) -> PeriodFigures:
        first = day.replace(day=1)
        begin = max(first, counted_from) if counted_from else first
        length = monthrange(day.year, day.month)[1] - (begin - first).days
        return self.period(self.days(begin, max(length, 0)))

    def export_days(self, first: date, last: date) -> list[ExportDay]:
        rows = []
        for figures in self.days(first, (last - first).days + 1):
            day = figures.day
            _, begin, end, breaks = self._work(day)
            rows.append(
                ExportDay(
                    figures=figures,
                    holiday=day in self._holidays,
                    absence=self._absences.get(day),
                    begin=begin,
                    end=end,
                    breaks=None if begin is None else breaks,
                )
            )
        return rows

    def weeks(self) -> list[date]:
        first, last = week_start(self.start_date), week_start(self.today)
        return [first + timedelta(weeks=i) for i in range((last - first).days // 7 + 1)]

    def missing_calls(self) -> Counter[date]:
        return Counter(
            max(week_start(self._local_date(s.start)), week_start(self.start_date))
            for s in self.open_calls()
            if s.form_handed_in is None
            or (self.today - s.form_handed_in).days > _CREDIT_DAYS
        )

    def off(self, monday: date) -> str | None:
        days = [
            day
            for day in (monday + timedelta(days=i) for i in range(7))
            if target_minutes(day, self._schedules, frozenset(), None)
        ]
        if not days or any(
            d not in self._holidays and d not in self._absences for d in days
        ):
            return None
        kinds = {self._absences[d] for d in days if d in self._absences}
        return kinds.pop().value if len(kinds) == 1 else "frei"

    def week_booking(self, monday: date) -> tuple[timedelta, timedelta | None]:
        recorded = sum(
            (self._work(monday + timedelta(days=i))[0] for i in range(7)), ZERO
        )
        return timedelta(minutes=_minutes(recorded)), self._bookings.get(monday)

    def booked_diff(self, monday: date) -> timedelta | None:
        recorded, booked = self.week_booking(monday)
        return None if booked is None else booked - recorded

    def left(self, monday: date) -> timedelta:
        recorded, booked = self.week_booking(monday)
        if booked is None:
            return recorded
        open_ = recorded - booked
        return ZERO if abs(open_) <= timedelta(minutes=TOLERANCE) else open_

    def _finished_weeks(self, first: date, last: date) -> Iterator[date]:
        monday = week_start(max(first, self._base.start_date))
        while monday <= last and monday < week_start(self.today):
            yield monday
            monday += timedelta(days=7)

    def counted_weeks(self) -> list[date]:
        weeks = list(self._finished_weeks(self.start_date, self.today))
        current = week_start(self.today)
        if current >= week_start(self.start_date) and current in self._bookings:
            weeks.append(current)
        return weeks

    def over(self, weeks: Iterable[date]) -> list[tuple[date, timedelta]]:
        return [(m, -left) for m in weeks if (left := self.left(m)) < ZERO]

    def totals(
        self, weeks: list[date] | None = None
    ) -> tuple[timedelta, timedelta, list[tuple[date, timedelta]]]:
        weeks = self.counted_weeks() if weeks is None else weeks
        booked = sum((self._bookings.get(monday, ZERO) for monday in weeks), ZERO)
        worked = sum((self.week_booking(monday)[0] for monday in weeks), ZERO)
        return booked, worked, self._under(weeks)

    def booked_diff_total(self) -> timedelta:
        booked, worked, _ = self.totals()
        return booked - worked

    def _under(self, weeks: Iterable[date]) -> list[tuple[date, timedelta]]:
        return [(m, short) for m in weeks if (short := self.left(m)) > ZERO]

    def open_weeks(self, month: date) -> list[tuple[date, timedelta]]:
        first = month.replace(day=1)
        last = first.replace(day=monthrange(first.year, first.month)[1])
        return self._under(self._finished_weeks(first, last))
