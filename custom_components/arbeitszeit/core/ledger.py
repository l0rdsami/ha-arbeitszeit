from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import wraps
from typing import TYPE_CHECKING, Any

from .entries import TOLERANCE, Workday, balance_day, day_entries, joined
from .model import AbsenceKind, BreakStatus, SessionKind
from .schedule import month_span, target_minutes, week_start
from .timeline import cut, day_span, length, utc

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from zoneinfo import ZoneInfo

    from .entries import Entry
    from .model import Absence, BalanceBase, Booking, Schedule, Session
    from .timeline import Span

_EINSATZ_CUTOFF = time(22, 0)
ZERO = timedelta(0)
_DAY = timedelta(days=1)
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


def _minutes(span: timedelta) -> int:
    return int(span / _MINUTE + 0.5)


def _total(spans: Iterable[timedelta]) -> timedelta:
    return sum(spans, ZERO)


def _once(method: Callable) -> Callable:
    @wraps(method)
    def known(self: Ledger, *args: Any) -> Any:
        key = method.__name__, *args
        if key not in self._known:
            self._known[key] = method(self, *args)
        return self._known[key]

    return known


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
        self._holidays = holidays
        self._absences = {a.date: a.kind for a in absences}
        self._bookings = {b.date: timedelta(minutes=b.minutes) for b in bookings}
        self._crediting = crediting
        self.today = self._local_date(now)
        self.start_date = base.start_date
        self._known: dict[tuple, Any] = {}
        self._by_day: defaultdict[tuple[SessionKind, date], list[Session]]
        self._by_day = defaultdict(list)
        for s in self._sessions:
            for day in self._touched(s):
                self._by_day[s.kind, day].append(s)

    def _local_date(self, moment: datetime) -> date:
        return moment.astimezone(self._tz).date()

    def _touched(self, s: Session) -> list[date]:
        if s.kind is SessionKind.WORK:
            first, last = map(self._local_date, self._span(s))
        else:
            first, last = self._einsatz_day(s.start), self.einsatz_date(s)
        return [first + i * _DAY for i in range(max((last - first).days, 0) + 1)]

    def _at(self, day: date, at: time) -> datetime:
        return datetime.combine(day, at, tzinfo=self._tz).astimezone(UTC)

    def _span(self, s: Session) -> Span:
        return utc(s.start, s.end or self._now)

    def _target(self, day: date) -> int:
        return target_minutes(
            day, self._schedules, self._holidays, self._absences.get(day)
        )

    def _breaks(self, s: Session, within: Span) -> timedelta:
        return _total(
            length(cut(utc(b.start, b.end), within))
            for b in s.breaks
            if b.status is BreakStatus.DEDUCTED
        )

    @_once
    def _work(
        self, day: date, until: datetime | None = None
    ) -> tuple[timedelta, datetime | None, datetime | None, timedelta]:
        start, midnight = day_span(day, self._tz)
        window = start, min(midnight, until or midnight)
        parts = [
            (s, part)
            for s in self._by_day.get((SessionKind.WORK, day), ())
            if length(part := cut(self._span(s), window))
        ]
        breaks = _total(self._breaks(s, part) for s, part in parts)
        worked = _total(length(part) for _, part in parts) - breaks
        begin = min((part[0] for _, part in parts), default=None)
        end = max((part[1] for _, part in parts), default=None)
        if any(s.end is None and self._now < window[1] for s, _ in parts):
            end = None
        return worked, begin, end, breaks

    def session_worked(self, s: Session) -> timedelta:
        span = self._span(s)
        return length(span) - self._breaks(s, span)

    def _einsatz_day(self, moment: datetime) -> date:
        local = moment.astimezone(self._tz)
        late = local.time() >= _EINSATZ_CUTOFF
        return local.date() + _DAY if late else local.date()

    def einsatz_date(self, s: Session) -> date:
        start, end = self._span(s)
        return self._einsatz_day(max(end - timedelta(microseconds=1), start))

    def _free(self, day: date) -> bool:
        return (
            self._target(day) == 0 and self._absences.get(day) not in _WORKING_ABSENCES
        )

    def on_free_days(self, s: Session) -> bool:
        first = self._local_date(s.start)
        return all(map(self._free, (first, first + _DAY, self.einsatz_date(s))))

    def credit_date(self, s: Session) -> date | None:
        end = self.einsatz_date(s)
        split = s.employer_credit_minutes is None and self._einsatz_day(s.start) != end
        return None if split else end

    def carried(self, day: date) -> list[tuple[Session, timedelta]]:
        return [
            (s, part)
            for s, part in self._shares(day)
            if part and self._local_date(s.start) != day
        ]

    def _counts(self, s: Session) -> bool:
        return self._crediting and s.confirmed and not s.no_credit

    def estimated(self, s: Session) -> bool:
        return self._counts(s) and s.employer_credit_minutes is None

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
        return _total(
            part
            for day in self._touched(s)
            for other, part in self._shares(day)
            if other is s
        )

    @_once
    def _calls(self, day: date) -> list[tuple[Session, timedelta]]:
        window = self._at(day - _DAY, _EINSATZ_CUTOFF), self._at(day, _EINSATZ_CUTOFF)
        calls = self._by_day.get((SessionKind.EINSATZ, day), ())
        return [
            (s, length(cut(self._span(s), window)))
            for s in sorted(calls, key=lambda s: s.start)
        ]

    def _counted_calls(self, day: date) -> list[tuple[Session, timedelta]]:
        return [(s, lasted) for s, lasted in self._calls(day) if self._counts(s)]

    def _workday(self, day: date) -> Workday:
        absence = self._absences.get(day)
        office = absence is AbsenceKind.BUEROTAG
        calls = self._counted_calls(day)
        alarms = [
            self._span(s)[0] for s, _ in calls if self._local_date(s.start) == day
        ]
        evening = _total(d for s, d in calls if self._local_date(s.start) < day)
        before = self._work(day, min(alarms))[0] if alarms else ZERO
        return Workday(
            day=day,
            work=_minutes(self._work(day)[0]),
            target=self._target(day),
            normal=target_minutes(day, self._schedules),
            free=day in self._holidays or (absence is not None and not office),
            office=office,
            called=_total(lasted for _, lasted in calls) / _MINUTE,
            before=before / _MINUTE,
            evening=evening / _MINUTE,
        )

    @_once
    def _workdays(self, monday: date) -> list[Workday]:
        return [self._workday(monday + i * _DAY) for i in range(5)]

    @_once
    def _day_entries(self, monday: date) -> dict[date, tuple[str, int]]:
        total = _minutes(self.week_booking(monday)[0])
        return day_entries(self._workdays(monday), total)

    def entries(self, monday: date) -> list[Entry]:
        return joined(self._day_entries(monday))

    def booking_day(self, monday: date) -> date | None:
        day = balance_day(self._workdays(monday))
        return None if day.free else day.day

    def shown_entries(self, monday: date) -> list[Entry]:
        counted = monday >= week_start(self.start_date) and self.left(monday)
        if not counted or self.today < balance_day(self._workdays(monday)).day:
            return []
        return self.entries(monday)

    @_once
    def _shares(self, day: date) -> list[tuple[Session, timedelta]]:
        calls = self._counted_calls(day)
        if not calls:
            return []
        absence = self._absences.get(day)
        stated = {
            s.id: timedelta(minutes=s.employer_credit_minutes)
            for s, _ in calls
            if s.employer_credit_minutes is not None and self.einsatz_date(s) == day
        }
        _, entered = self._day_entries(week_start(day)).get(day, ("", 0))
        full = target_minutes(
            day,
            self._schedules,
            self._holidays,
            None if absence is AbsenceKind.GLEITTAG else absence,
        )
        room = timedelta(minutes=full - entered) - _total(stated.values())
        shares = []
        for s, lasted in calls:
            if s.employer_credit_minutes is not None:
                part = stated.get(s.id, ZERO)
            elif absence is AbsenceKind.BUEROTAG:
                part = lasted
            else:
                part = min(lasted, max(room, ZERO))
                room -= part
            shares.append((s, part))
        return shares

    @_once
    def day(self, day: date) -> DayFigures:
        shares = self._shares(day)
        return DayFigures(
            day=day,
            target=timedelta(minutes=self._target(day)),
            worked=self._work(day)[0],
            einsatz=_total(lasted for _, lasted in self._calls(day)),
            credit=_total(part for _, part in shares),
            estimated=_total(part for s, part in shares if self.estimated(s)),
            buerotag=self._absences.get(day) is AbsenceKind.BUEROTAG,
        )

    def days(self, first: date, count: int) -> list[DayFigures]:
        return [self.day(first + i * _DAY) for i in range(count)]

    def week_days(self, day: date) -> list[DayFigures]:
        return self.days(week_start(day), 7)

    @staticmethod
    def period(days: Iterable[DayFigures]) -> PeriodFigures:
        figures = list(days)
        return PeriodFigures(
            worked=_total(f.worked for f in figures),
            credit=_total(f.credit for f in figures),
            target=_total(f.target for f in figures),
            estimated=_total(f.estimated for f in figures),
        )

    def month(self, day: date, counted_from: date | None = None) -> PeriodFigures:
        first, last = month_span(day)
        first = max(first, counted_from or first)
        return self.period(self.days(first, (last - first).days + 1))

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
        return [first + i * _DAY for i in range(0, (last - first).days + 1, 7)]

    def missing_calls(self) -> Counter[date]:
        return Counter(
            max(week_start(self._local_date(s.start)), week_start(self.start_date))
            for s in self.open_calls()
            if s.form_handed_in is None
            or (self.today - s.form_handed_in).days > _CREDIT_DAYS
        )

    def off(self, monday: date) -> str | None:
        week = (monday + i * _DAY for i in range(7))
        days = [day for day in week if target_minutes(day, self._schedules)]
        if not days or any(
            d not in self._holidays and d not in self._absences for d in days
        ):
            return None
        kinds = {self._absences[d] for d in days if d in self._absences}
        return kinds.pop().value if len(kinds) == 1 else "frei"

    @_once
    def week_booking(self, monday: date) -> tuple[timedelta, timedelta | None]:
        recorded = _total(self._work(monday + i * _DAY)[0] for i in range(7))
        return timedelta(minutes=_minutes(recorded)), self._bookings.get(monday)

    def booked_diff(self, monday: date) -> timedelta | None:
        recorded, booked = self.week_booking(monday)
        return None if booked is None else booked - recorded

    def left(self, monday: date) -> timedelta:
        recorded, booked = self.week_booking(monday)
        left = recorded - (booked or ZERO)
        done = booked is not None and abs(left) <= timedelta(minutes=TOLERANCE)
        return ZERO if done else left

    def _finished_weeks(self, first: date, last: date) -> Iterator[date]:
        monday = week_start(max(first, self.start_date))
        while monday <= last and monday < week_start(self.today):
            yield monday
            monday += 7 * _DAY

    def counted_weeks(self) -> list[date]:
        weeks = list(self._finished_weeks(self.start_date, self.today))
        current = week_start(self.today)
        if current >= week_start(self.start_date) and current in self._bookings:
            weeks.append(current)
        return weeks

    def over(self, weeks: Iterable[date]) -> list[tuple[date, timedelta]]:
        return [(m, -left) for m in weeks if (left := self.left(m)) < ZERO]

    def _under(self, weeks: Iterable[date]) -> list[tuple[date, timedelta]]:
        return [(m, left) for m in weeks if (left := self.left(m)) > ZERO]

    def totals(
        self, weeks: list[date] | None = None
    ) -> tuple[timedelta, timedelta, list[tuple[date, timedelta]]]:
        weeks = self.counted_weeks() if weeks is None else weeks
        booked = _total(self._bookings.get(monday, ZERO) for monday in weeks)
        worked = _total(self.week_booking(monday)[0] for monday in weeks)
        return booked, worked, self._under(weeks)

    def booked_diff_total(self) -> timedelta:
        booked, worked, _ = self.totals()
        return booked - worked

    def open_weeks(self, month: date) -> list[tuple[date, timedelta]]:
        return self._under(self._finished_weeks(*month_span(month)))
