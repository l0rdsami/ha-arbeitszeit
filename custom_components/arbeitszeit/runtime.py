import functools
import logging
import uuid
from collections import Counter
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import DOMAIN, HOLIDAY_REFRESH_DAYS, SIGNAL_UPDATED, UNDO_KEPT
from .core import mail_import
from .core import validation as check
from .core.ledger import DayFigures, Ledger, PeriodFigures
from .core.model import (
    Absence,
    AbsenceKind,
    AbsenceSource,
    BalanceBase,
    Booking,
    Break,
    BreakStatus,
    Gap,
    MailImport,
    ReportsSent,
    Schedule,
    Session,
    SessionKind,
    SessionSource,
    StoreData,
    TrackerState,
)
from .core.schedule import holiday_names, scheduled_minutes, week_start
from .core.timeline import Block, day_blocks
from .core.tracker import MIN_KEPT, ActionKind, stamp
from .core.validation import ValidationError
from .engine import Engine, detection_signature, engine_wanted
from .export import async_export
from .holidays import async_fetch_year
from .notifier import spawn_send
from .report_texts import entry_line
from .texts import WEEKDAYS, fill, translations

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .store import ArbeitszeitStore

_LOGGER = logging.getLogger(__name__)

DEFAULT_SCHEDULE = Schedule(date(2000, 1, 1), (420, 420, 420, 420, 420, 0, 0))
PICKER_DAYS = 14
UNDO_RUNNING = timedelta(minutes=5)
KIND_LABELS = {SessionKind.WORK: "Arbeit", SessionKind.EINSATZ: "Einsatz"}
NOTHING = {"created": 0, "removed": 0}
TRACKER_STATUS = {
    TrackerState.WORKING: "arbeitet",
    TrackerState.AWAY: "weg",
    TrackerState.ASKING: "nachfrage",
}


def hours(value: timedelta | None) -> float | None:
    return None if value is None else round(value.total_seconds() / 3600, 4)


def open_weeks(weeks: list[tuple[date, timedelta]]) -> list[dict[str, Any]]:
    return [{"week_start": m.isoformat(), "open_h": hours(o)} for m, o in weeks]


@dataclass(frozen=True)
class Summary:
    today: DayFigures
    week: PeriodFigures
    month: PeriodFigures
    month_absences: dict[str, int]
    month_open: list[tuple[date, timedelta]]
    booked_diff_week: timedelta | None
    booked_diff_total: timedelta
    open_weeks: list[tuple[date, timedelta]]
    week_days: list[DayFigures]
    open_session: Session | None
    open_calls: list[Session]
    status: str
    away_since: datetime | None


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


def _instants(s: Session) -> tuple[datetime | None, ...]:
    return tuple(m and m.astimezone(UTC) for m in (s.start, s.end))


class Runtime:
    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, store: ArbeitszeitStore
    ) -> None:
        self.hass, self.entry, self.store = hass, entry, store
        self.calendar_view = calendar_enabled(entry)
        self.engine: Engine | None = None
        self.detection_signature = detection_signature(entry.options)
        self.summary = self.summarise()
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
        self.summary = self.summarise()
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)

    async def _save(self, before: StoreData) -> None:
        data, engine = self.data, self.engine
        mine = replace(data)
        try:
            await self.store.async_save()
        except Exception as err:
            self.store.schedule_save()
            if any(v is not vars(mine)[k] for k, v in vars(data).items()):
                _LOGGER.warning("Could not save, trying again", exc_info=err)
                return
            touched = before.snapshot is not data.snapshot
            vars(data).update(vars(before))
            if engine is not None and touched:
                engine.resume()
            self.refresh()
            raise _save_failed() from err

    async def _commit(self, **changes: Any) -> None:
        before = replace(self.data)
        vars(self.data).update(changes)
        await self._save(before)
        self.refresh()

    async def _persist(self, mark: StoreData) -> None:
        held = self.engine.take_held()
        await self._save(mark)
        self.engine.release(held)

    async def run_action(
        self, act: Callable[[Engine], Any], accepted: Callable[[Any], bool] = bool
    ) -> Any:
        engine = self.engine
        mark = engine.checkpoint()
        result = act(engine)
        if accepted(result):
            await self._persist(mark)
        else:
            engine.release(engine.take_held())
        return result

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

    async def set_reports(self, reports: ReportsSent) -> None:
        await self._commit(reports=reports)

    async def set_start(self, day: date) -> None:
        await self._commit(balance_base=BalanceBase(day))

    def _holiday_names(self) -> dict[date, str]:
        return holiday_names(self.data.holidays, self.entry.options.get("holidays"))

    def _holidays(self) -> frozenset[date]:
        return frozenset(self._holiday_names())

    @property
    def crediting(self) -> bool:
        return self.entry.options.get("crediting", True)

    def ledger(self, now: datetime) -> Ledger:
        data = self.data
        return Ledger(
            sessions=data.sessions,
            schedules=self._schedules,
            tz=self.tz,
            now=now,
            base=self._base(),
            holidays=self._holidays(),
            absences=data.absences,
            bookings=data.bookings,
            crediting=self.crediting,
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
        return self.ledger(now).day(now.date()).worked

    def today_figures(self) -> dict[str, Any]:
        now = dt_util.now()
        fig = self.ledger(now).day(now.date())
        absent = any(a.date == fig.day for a in self.data.absences)
        return {
            "counted_h": hours(fig.worked + fig.credit),
            "target_h": hours(fig.target),
            "counting": not absent,
        }

    def _planned(self) -> list[dict[str, Any]]:
        seen: set[date] = set()
        found = []
        for absence in sorted(self.data.absences, key=lambda a: a.date):
            if absence.date <= self.today or absence.date in seen:
                continue
            run = check.absence_run(
                self.data.absences, absence.date, self._schedules, self._holidays()
            )
            seen.update(a.date for a in run)
            found.append(
                {
                    "kind": absence.kind.value,
                    "first": run[0].date.isoformat(),
                    "last": run[-1].date.isoformat(),
                    "days": len(run),
                }
            )
        return found

    def open_work(self) -> Session | None:
        return next(
            (s for s in self.data.sessions if s.kind is SessionKind.WORK and not s.end),
            None,
        )

    def _running_call(self) -> Session | None:
        return next(
            (
                s
                for s in self.data.sessions
                if s.kind is SessionKind.EINSATZ and s.end is None and s.confirmed
            ),
            None,
        )

    def _running_session(self) -> Session | None:
        return self._running_call() or self.open_work()

    def status(self) -> str:
        if self._running_call():
            return "einsatz"
        return TRACKER_STATUS.get(
            self.engine and self.engine.snapshot.state,
            "arbeitet" if self.open_work() else "inaktiv",
        )

    def away_clock(self) -> str | None:
        engine = self.engine
        since = engine and engine.snapshot.away_since
        return self._clock(since) if since else None

    def paused(self) -> bool:
        return self.engine is not None and self.engine.start_paused

    def open_question(self) -> dict[str, Any] | None:
        engine = self.engine
        if engine is None or not engine.tracks_real_session:
            return None
        snap = engine.snapshot
        if snap.asked_at is None:
            return None
        away = snap.state is TrackerState.ASKING
        since = snap.away_since if away else snap.open_session_start
        return {
            "kind": "away" if away else "check",
            "session_id": snap.open_session_id,
            "asked": stamp(snap.asked_at),
            "since": self._clock(since),
        }

    def uncounted(self, gap: Gap) -> list[tuple[datetime, datetime]]:
        left, back = gap.left.astimezone(UTC), gap.back.astimezone(UTC)
        spans = sorted(
            (s.start.astimezone(UTC), (s.end or gap.back).astimezone(UTC))
            for s in self.data.sessions
            if s.start.astimezone(UTC) < back
        )
        free = []
        for start, end in [*spans, (back, back)]:
            free.append((left, start))
            left = max(left, end)
        return [(a, b) for a, b in free if b - a >= MIN_KEPT]

    def open_gaps(self) -> list[Gap]:
        snap = self.data.snapshot
        if self.engine is None or snap is None:
            return []
        found = {s.id: s for s in self.data.sessions}
        today = self.today.isoformat()
        return [
            g
            for g in snap.gaps
            if (new := found.get(g.new_id))
            and new.start == g.back
            and self._day_of(g.left) == today
            and self.uncounted(g)
            and (
                g.old_id is None
                or (g.old_id in found and found[g.old_id].end == g.left)
            )
        ]

    def gap_text(self, gap: Gap) -> str:
        return ", ".join(
            f"{self._clock(a)}\N{EN DASH}{self._clock(b)}"
            for a, b in self.uncounted(gap)
        )

    def gap_views(self) -> list[dict[str, Any]]:
        return [
            {
                "session_id": g.new_id,
                "previous_id": g.old_id,
                "times": self.gap_text(g),
            }
            for g in self.open_gaps()
        ]

    @_translated
    async def answer_gap(self, old_id: str | None, new_id: str, work: bool) -> None:
        gap = next(
            (g for g in self.open_gaps() if (g.old_id, g.new_id) == (old_id, new_id)),
            None,
        )
        if gap is None:
            raise ValidationError("gap_gone")
        current = self._session(new_id)
        free = self.uncounted(gap) if work else []
        edited = None
        if free and free[-1][1] == gap.back:
            edited = self._retimed(current, free.pop()[0], None, None)
        engine = self.engine
        mark = engine.checkpoint()
        engine.drop_gap(gap)
        self.data.sessions = [
            *self.data.sessions,
            *(Session(uuid.uuid4().hex, SessionKind.WORK, a, b) for a, b in free),
        ]
        if edited and self._tracker_runs(current):
            engine.edit_open(edited)
        elif edited:
            engine.put_session(edited)
        await self._persist(mark)

    def running(self) -> dict[str, Any] | None:
        if (session := self._running_session()) is None:
            return None
        now = dt_util.now()
        return {
            "id": session.id,
            "date": self._day_of(session.start),
            "start_time": self._clock(session.start),
            "started_today": self._local(session.start).date() == now.date(),
            "worked_h": hours(self.ledger(now).session_worked(session)),
        }

    def summarise(self) -> Summary:
        ledger = self.ledger(dt_util.now())
        today = ledger.today
        week_days = ledger.week_days(today)
        return Summary(
            today=ledger.day(today),
            week=ledger.period(week_days),
            month=ledger.month(today, ledger.start_date),
            month_absences=self.absences_in(today, ledger.start_date),
            month_open=ledger.open_weeks(today),
            booked_diff_week=ledger.booked_diff(week_start(today)),
            booked_diff_total=ledger.booked_diff_total(),
            open_weeks=ledger.totals()[2],
            week_days=week_days,
            open_session=self.open_work(),
            open_calls=ledger.open_calls(),
            status=self.status(),
            away_since=self.engine and self.engine.snapshot.away_since,
        )

    def absences_in(self, month: date, since: date) -> dict[str, int]:
        return dict(
            Counter(
                a.kind.value
                for a in self.data.absences
                if (a.date.year, a.date.month) == (month.year, month.month)
                and a.date >= since
            )
        )

    def week_booking(self, ledger: Ledger, monday: date) -> dict[str, Any]:
        def week(start: date) -> dict[str, Any]:
            recorded, booked = ledger.week_booking(start)
            return {
                "week_start": start.isoformat(),
                "recorded_h": hours(recorded),
                "booked_h": hours(booked),
                "open_h": hours(ledger.left(start)),
                "entries": [entry_line(e) for e in ledger.shown_entries(start)],
            }

        previous = monday - timedelta(days=7)
        last = week(previous)
        open_ = previous >= week_start(ledger.start_date) and last["open_h"] > 0
        return {**week(monday), "before": last if open_ else None}

    def overview(self) -> dict[str, Any]:
        ledger = self.ledger(dt_util.now())
        calls = ledger.missing_calls()

        def week(monday: date) -> dict[str, Any]:
            worked, booked = ledger.week_booking(monday)
            return {
                "week_start": monday.isoformat(),
                "worked_h": hours(worked),
                "booked_h": hours(booked),
                "open_h": hours(ledger.left(monday)),
                "calls": calls[monday],
                "off": ledger.off(monday),
            }

        return {
            "today": ledger.today.isoformat(),
            "start_date": ledger.start_date.isoformat(),
            "weeks": [week(monday) for monday in ledger.weeks()],
        }

    def week_view(self, any_day: date) -> dict[str, Any]:
        monday = week_start(any_day)
        now = dt_util.now()
        ledger = self.ledger(now)
        absences = {a.date: a.kind.value for a in self.data.absences}
        sessions = sorted(self.data.sessions, key=lambda s: s.start)
        names = self._holiday_names()
        figures = ledger.week_days(monday)
        asked = {s.id for s in ledger.open_calls()}
        days = [
            {
                "date": fig.day.isoformat(),
                "target_h": hours(fig.target),
                "worked_h": hours(fig.worked),
                "einsatz_credit_h": hours(fig.credit),
                "einsatz_estimated_h": hours(fig.estimated),
                "absence": absences.get(fig.day),
                "absence_range": self._absence_range(fig.day),
                "holiday": names.get(fig.day),
                "carried": [
                    {
                        "date": self._day_of(s.start),
                        "start_time": self._clock(s.start),
                        "hours": hours(part),
                        "estimated": ledger.estimated(s),
                    }
                    for s, part in ledger.carried(fig.day)
                ],
                "blocks": [
                    self._block_view(b)
                    for b in day_blocks(sessions, fig.day, self.tz, now)
                ],
                "sessions": [
                    self._session_view(s, ledger, asked)
                    for s in sessions
                    if self._local(s.start).date() == fig.day
                ],
            }
            for fig in figures
        ]
        total = ledger.period(figures)
        return {
            "week_start": monday.isoformat(),
            "week_end": (monday + timedelta(days=6)).isoformat(),
            "today": self.today.isoformat(),
            "crediting": self.crediting,
            "total": self._total(ledger),
            "einsatz_questions": self._einsatz_questions(ledger),
            "booking": self.week_booking(ledger, monday),
            "totals": {
                "worked_h": hours(total.worked),
                "credit_h": hours(total.credit),
                "estimated_h": hours(total.estimated),
                "target_h": hours(total.target),
            },
            "days": days,
            "planned": self._planned(),
            "pending_breaks": self.pending_breaks(),
            "question": self.open_question(),
            "gaps": self.gap_views(),
        }

    @staticmethod
    def _total(ledger: Ledger) -> dict[str, Any]:
        weeks = ledger.counted_weeks()
        booked, worked, short = ledger.totals(weeks)
        return {
            "until": (max(weeks) + timedelta(days=6)).isoformat() if weeks else None,
            "over_weeks": [
                {"week_start": monday.isoformat(), "over_h": hours(over)}
                for monday, over in ledger.over(weeks)
            ],
            "booked_h": hours(booked),
            "worked_h": hours(worked),
            "open_weeks": open_weeks(short),
        }

    def _base(self) -> BalanceBase:
        return self.data.balance_base or BalanceBase(self._created())

    def _absence_range(self, day: date) -> dict[str, Any] | None:
        run = check.absence_run(
            self.data.absences, day, self._schedules, self._holidays()
        )
        if len(run) < 2:
            return None
        return {
            "first": run[0].date.isoformat(),
            "last": run[-1].date.isoformat(),
            "days": len(run),
        }

    def _einsatz_questions(self, ledger: Ledger) -> list[dict[str, Any]]:
        asked = [("open", s) for s in ledger.open_calls()]
        asked += [
            ("unconfirmed", s)
            for s in self.data.sessions
            if s.kind is SessionKind.EINSATZ and not s.confirmed and s.end is not None
        ]
        return [
            {
                "kind": kind,
                "session_id": s.id,
                "date": self._day_of(s.start),
                "start_time": self._clock(s.start),
                "end_time": self._clock(s.end),
                "estimate_h": hours(ledger.credited(s)),
                "form_handed_in": s.form_handed_in and s.form_handed_in.isoformat(),
                "shown": self._stored_values(s),
            }
            for kind, s in sorted(asked, key=lambda item: item[1].start)
        ]

    def _block_view(self, block: Block) -> dict[str, Any]:
        s = block.session
        return {
            "session_id": s.id,
            "kind": s.kind.value,
            "confirmed": s.confirmed,
            "date": self._day_of(s.start),
            "start_time": self._clock(s.start),
            "from": block.start,
            "to": block.end,
            "gaps": [
                {"break_id": g.break_id, "from": g.start, "to": g.end}
                for g in block.gaps
            ],
        }

    def _ends_with_alarm(self, s: Session) -> bool:
        engine = self.engine
        return engine is not None and any(
            c.session_id == s.id and c.ended_at is None for c in engine.snapshot.calls
        )

    def _alarm_unanswered(self, s: Session) -> bool:
        return self._ends_with_alarm(s) and self.engine.snapshot.einsatz.check_pending

    def _session_view(
        self, s: Session, ledger: Ledger, asked: set[str]
    ) -> dict[str, Any]:
        call = s.kind is SessionKind.EINSATZ
        credit = ledger.credit_date(s) if call else None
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
            "ends_with_alarm": self._ends_with_alarm(s),
            "alarm_unanswered": self._alarm_unanswered(s),
            "no_credit": s.no_credit,
            "employer_minutes": s.employer_credit_minutes,
            "form_handed_in": s.form_handed_in and s.form_handed_in.isoformat(),
            "credit_date": credit and credit.isoformat(),
            "open": s.id in asked,
            "estimated": call and ledger.estimated(s),
            "credited_h": hours(ledger.credited(s)) if call and s.end else None,
            "lasted_h": hours(s.end.astimezone(UTC) - s.start.astimezone(UTC))
            if call and s.end
            else None,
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

    def waiting_breaks(self) -> list[tuple[Session, Break]]:
        waiting = set(self.engine.snapshot.pending_breaks) if self.engine else set()
        return [
            (s, b)
            for s in sorted(self.data.sessions, key=lambda s: s.start)
            for b in s.breaks
            if b.id in waiting
        ]

    def pending_breaks(self) -> list[dict[str, Any]]:
        return [
            {
                "id": b.id,
                "session_id": s.id,
                "date": self._day_of(b.start),
                "start_time": self._clock(b.start),
                "end_time": self._clock(b.end),
            }
            for s, b in self.waiting_breaks()
        ]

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

    def session_labels(self) -> dict[str, str]:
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
        return labels

    def label_of(self, session_id: str) -> str:
        return self.session_labels().get(session_id) or self._label(
            self._session(session_id)
        )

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
        if not await self.run_action(act):
            raise ValidationError("no_open_session")

    @_translated
    async def start(self, start_time: datetime | None = None) -> dict[str, Any]:
        if self.open_work() is not None:
            raise ValidationError("session_already_open")
        now = dt_util.now()
        begin = self._aware(start_time) or now
        check.check_not_future(begin, now)
        check.check_no_overlap(self.data.sessions, SessionKind.WORK, begin, None)
        if self.engine is not None:
            session_id = await self.run_action(
                lambda e: e.manual_start(begin), lambda r: r is not None
            )
            if session_id is None:
                raise ValidationError("session_already_open")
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

    def token(self) -> str:
        sessions = sorted(
            (s.id, s.end is None, s.confirmed) for s in self.data.sessions
        )
        return sha256(repr(sessions).encode()).hexdigest()[:16]

    @_translated
    async def start_stop(self, action: str, shown: str) -> None:
        current = self._running_session()
        einsatz = current is not None and current.kind is SessionKind.EINSATZ
        if einsatz or self.token() != shown:
            raise ValidationError("state_changed")
        await (self.start() if action == "start" else self.stop())

    async def _drop(self, current: Session) -> None:
        if self._tracker_runs(current):
            await self._through_tracker(lambda e: e.user_action(ActionKind.DISCARD))
        elif (
            self.engine is not None
            and current.kind is SessionKind.EINSATZ
            and current.end is None
        ):
            await self._through_tracker(
                lambda e: e.user_action(ActionKind.DELETE, session_id=current.id)
            )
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
    async def undo_discard(self, session_id: str) -> None:
        record, now = self.data.last_discard, dt_util.utcnow()
        if (
            record is None
            or record.session.id != session_id
            or now - record.at > UNDO_KEPT
        ):
            raise ValidationError("undo_gone")
        engine, kept = self.engine, record.session
        alone = not any(
            (s.end is None or s.end > record.at)
            and (s.kind is SessionKind.WORK or s.confirmed)
            for s in self.data.sessions
        )
        live = (
            engine is not None
            and alone
            and now - record.at <= UNDO_RUNNING
            and engine.snapshot.state is TrackerState.IDLE
        )
        calls = record.snapshot.calls if record.snapshot else ()
        waiting = {c.session_id for c in calls if not (c.confirmed or c.ended_at)}
        alarm = min(
            (
                s.start
                for s in self.data.sessions
                if s.id in waiting and s.confirmed and s.start < record.at
            ),
            default=record.at,
        )
        if alarm <= kept.start:
            raise ValidationError("session_overlap")
        breaks = [
            replace(b, end=min(b.end, alarm)) for b in kept.breaks if b.start < alarm
        ]
        restored = replace(kept, end=None if live else alarm, breaks=breaks)
        check.check_no_overlap(
            self.data.sessions, SessionKind.WORK, restored.start, restored.end
        )
        if engine is None:
            sessions = [*self.data.sessions, restored]
            await self._commit(sessions=sessions, last_discard=None)
            return
        mark = engine.checkpoint()
        engine.revive(restored, live)
        await self._persist(mark)

    async def drop_discard(self) -> None:
        await self._commit(last_discard=None)

    @_translated
    async def delete_session(self, session_id: str) -> dict[str, Any]:
        current = self._session(session_id)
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
        begin, finish = self._aware(begin), self._aware(finish)
        check.check_times(begin, finish)
        check.check_not_future(finish, dt_util.now())
        check.check_no_overlap(self.data.sessions, kind, begin, finish)
        session = Session(uuid.uuid4().hex, kind, begin, finish, note=note)
        await self._commit(sessions=[*self.data.sessions, session])
        return {"session_id": session.id}

    async def _store_session(self, current: Session, edited: Session) -> None:
        if self._tracker_runs(current):
            mark = self.engine.checkpoint()
            self.engine.edit_open(edited)
            await self._persist(mark)
        elif self._ends_with_alarm(current):
            mark = self.engine.checkpoint()
            self.engine.edit_call(edited)
            await self._persist(mark)
        else:
            await self._commit(sessions=self._replaced(edited))

    def overlaps(
        self,
        kind: SessionKind = SessionKind.WORK,
        start: datetime | None = None,
        end: datetime | None = None,
        session_id: str | None = None,
        confirm: bool = False,
    ) -> dict[str, Any]:
        if session_id is None:
            entered = Session("", kind, self._aware(start), self._aware(end))
        else:
            current = self._session(session_id)
            entered = replace(
                current,
                start=self._aware(start) or current.start,
                end=self._aware(end) or current.end,
                confirmed=current.confirmed or confirm,
            )
        einsatz = entered.kind is SessionKind.EINSATZ
        found = (
            []
            if einsatz and not entered.confirmed
            else check.overlapping(
                self.data.sessions, entered, session_id, dt_util.utcnow()
            )
        )
        return {
            "sessions": [
                {
                    "kind": s.kind.value,
                    "date": self._day_of(s.start),
                    "start_time": self._clock(s.start),
                    "end_time": self._clock(s.end) if s.end else None,
                }
                for s in sorted(found, key=lambda s: s.start)
            ]
        }

    def _retimed(
        self,
        current: Session,
        start: datetime | None,
        end: datetime | None,
        note: str | None,
    ) -> Session:
        begin = self._aware(start) or current.start
        finish = self._aware(end) or current.end
        check.check_times(begin, finish)
        check.check_not_future(finish or begin, dt_util.now())
        check.check_no_overlap(
            self.data.sessions, current.kind, begin, finish, current.id
        )
        return replace(
            current,
            start=begin,
            end=finish,
            note=current.note if note is None else note,
            source=SessionSource.EDITED,
        )

    def _recredited(
        self,
        current: Session,
        no_credit: bool | None = None,
        employer_credit_hours: str | None = None,
        clear_employer_credit: bool = False,
        form_handed_in: date | None = None,
        clear_form_handed_in: bool = False,
    ) -> Session:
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
            minutes = check.parse_hours(text) if text else None
            changes["employer_credit_minutes"] = minutes
            if minutes is not None:
                check.check_credit_minutes(minutes, text)
                changes["confirmed"] = True
                changes.setdefault("no_credit", False)
        if clear_form_handed_in and form_handed_in is not None:
            raise ValidationError("form_handed_in_conflict")
        if clear_form_handed_in:
            changes["form_handed_in"] = None
        elif form_handed_in is not None:
            if form_handed_in > self.today:
                raise ValidationError("in_future")
            changes["form_handed_in"] = form_handed_in
        if not changes:
            raise ValidationError("nothing_to_change")
        return replace(current, **changes)

    @staticmethod
    def _retimes(
        start: datetime | None, end: datetime | None, note: str | None
    ) -> bool:
        return start is not None or end is not None or note is not None

    def _split_end(
        self,
        current: Session,
        start: datetime | None,
        end: datetime | None,
        note: str | None,
    ) -> tuple[datetime | None, datetime | None]:
        if end is None or not self._ends_with_alarm(current):
            return end, None
        if not self._alarm_unanswered(current):
            raise ValidationError("ends_with_alarm")
        self._retimed(current, start, end, note)
        return None, self._aware(end)

    async def _store_edit(
        self, current: Session, edited: Session, finish: datetime | None
    ) -> None:
        confirms = edited.confirmed and not current.confirmed
        if finish is None and not confirms:
            await self._store_session(current, edited)
            return
        engine = self.engine
        if engine is None:
            await self._commit(
                sessions=self._replaced(edited), **self._confirmed_call(edited.id)
            )
            return
        mark = engine.checkpoint()
        calls = engine.snapshot.calls
        call = next(
            (c for c in calls if c.session_id == edited.id and not c.confirmed), None
        )
        if confirms and call is not None:
            engine.confirm_einsatz(call.alarm_at)
        if finish is None:
            engine.edit_call(edited)
        else:
            engine.put_session(edited)
            if not engine.end_einsatz(finish):
                engine.rollback(mark)
                raise ValidationError("ends_with_alarm")
        await self._persist(mark)

    def _confirmed_call(self, session_id: str) -> dict[str, Any]:
        if (snapshot := self.data.snapshot) is None:
            return {}
        calls = tuple(
            replace(c, confirmed=True) if c.session_id == session_id else c
            for c in snapshot.calls
        )
        return (
            {}
            if calls == snapshot.calls
            else {"snapshot": replace(snapshot, calls=calls)}
        )

    @_translated
    async def edit_session(
        self,
        session_id: str,
        start: datetime | None = None,
        end: datetime | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        current = self._session(session_id)
        if start is None and end is None and note is None:
            raise ValidationError("nothing_to_change")
        end, finish = self._split_end(current, start, end, note)
        retime = self._retimes(start, end, note)
        edited = self._retimed(current, start, end, note) if retime else current
        await self._store_edit(current, edited, finish)
        kept = any(x.id == edited.id for x in self.data.sessions)
        label = (
            self.label_of(edited.id)
            if kept
            else self._label(replace(edited, end=finish))
        )
        return {"session": label}

    def _stamp(self, moment: datetime | None) -> str:
        return (
            "" if moment is None else self._local(moment).strftime("%Y-%m-%d %H:%M:00")
        )

    def _stored_values(self, s: Session) -> dict[str, Any]:
        return {
            "start": self._stamp(s.start),
            "end": self._stamp(s.end),
            "note": s.note,
            "no_credit": s.no_credit,
            "employer_minutes": s.employer_credit_minutes,
            "form_handed_in": s.form_handed_in and s.form_handed_in.isoformat(),
        }

    def _conflicts(self, s: Session, shown: dict[str, Any]) -> list[dict[str, Any]]:
        stored = self._stored_values(s)
        return [
            {"field": k, "stored": stored[k]}
            for k, v in shown.items()
            if stored[k] != v
        ]

    @_translated
    async def save_session(
        self,
        session_id: str,
        start: datetime | None = None,
        end: datetime | None = None,
        note: str | None = None,
        shown: dict[str, Any] | None = None,
        **credit: Any,
    ) -> list[dict[str, Any]] | None:
        current = self._session(session_id)
        if shown and (conflicts := self._conflicts(current, shown)):
            return conflicts
        retime = start is not None or end is not None or note is not None
        if not retime and not credit:
            raise ValidationError("nothing_to_change")
        end, finish = self._split_end(current, start, end, note)
        retime = self._retimes(start, end, note)
        edited = self._retimed(current, start, end, note) if retime else current
        if credit:
            edited = self._recredited(edited, **credit)
        await self._store_edit(current, edited, finish)

    @_translated
    async def confirm_session(self, session_id: str) -> None:
        if self._session(session_id).kind is not SessionKind.EINSATZ:
            raise ValidationError("not_einsatz")
        session = self._session(session_id)
        if not session.confirmed:
            await self._store_edit(session, replace(session, confirmed=True), None)

    @_translated
    async def set_break(self, break_id: str, deduct: bool, shown: str) -> None:
        session = next(
            (s for s in self.data.sessions if any(b.id == break_id for b in s.breaks)),
            None,
        )
        if session is None:
            raise ValidationError("break_not_found")
        if any(b.id == break_id and b.status.value != shown for b in session.breaks):
            raise ValidationError("break_changed")
        engine = self.engine
        if engine is not None and break_id in engine.snapshot.pending_breaks:
            await self.run_action(lambda e: e.answer_break(break_id, deduct))
            return
        status = BreakStatus.DEDUCTED if deduct else BreakStatus.KEPT
        breaks = [
            replace(b, status=status) if b.id == break_id else b for b in session.breaks
        ]
        changes: dict[str, Any] = {
            "sessions": self._replaced(replace(session, breaks=breaks))
        }
        if engine is None and (snapshot := self.data.snapshot) is not None:
            owners = dict(snapshot.break_sessions)
            owners.pop(break_id, None)
            pending = tuple(i for i in snapshot.pending_breaks if i != break_id)
            changes["snapshot"] = replace(
                snapshot, pending_breaks=pending, break_sessions=owners
            )
        await self._commit(**changes)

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
            Absence(
                uuid.uuid4().hex,
                day,
                kind,
                AbsenceSource.MANUAL,
                note,
            )
            for day in days
        ]
        await self._book([a for a in self.data.absences if a.date not in days], created)
        holidays = self._holidays()
        free = [
            d
            for d in skipped
            if d in holidays and scheduled_minutes(d, self._schedules) > 0
        ]
        return {
            "created": len(created),
            "skipped": [d.isoformat() for d in skipped],
            "holidays": [d.isoformat() for d in free],
        }

    @_translated
    async def delete_absence(
        self, date: date, whole_range: bool = False
    ) -> dict[str, Any]:
        if all(a.date != date for a in self.data.absences):
            raise ValidationError("absence_not_found")
        gone = {date}
        if whole_range:
            run = check.absence_run(
                self.data.absences, date, self._schedules, self._holidays()
            )
            gone = {a.date for a in run}
        await self._commit(
            absences=[a for a in self.data.absences if a.date not in gone]
        )
        return {}

    async def import_absence_mail(
        self, calendar: str, content_transfer_encoding: str = ""
    ) -> dict[str, Any]:
        try:
            event = mail_import.read(calendar, content_transfer_encoding)
            uid = event.uid
            known = next((m for m in self.data.mail_imports if m.uid == uid), None)
            decision = mail_import.evaluate(event, known.sequence if known else None)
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
                    f"mail_ask_{decision.reason}", uid, summary=event.summary or "?"
                )
                return {"result": "asked", **NOTHING}
            case mail_import.Remove():
                await self._commit(
                    absences=others,
                    mail_imports=self._mail_record(uid, event.sequence, ()),
                )
                self._mail_clear(uid)
                result = "removed" if known is not None else "ignored"
                return {"result": result, "created": 0, "removed": removed}
        kind = AbsenceKind.URLAUB
        days, _ = self._split(decision.first, decision.last, kind)
        try:
            self._check_absence(days, kind, others, False)
        except ValidationError as err:
            days_text = str(err.placeholders.get("days", ""))
            await self._mail_notice("mail_conflict", uid, days=days_text)
            return {"result": "conflict", **NOTHING}
        created = [
            Absence(uuid.uuid4().hex, day, kind, AbsenceSource.MANUAL) for day in days
        ]
        ids = tuple(a.id for a in created)
        await self._book(
            others, created, mail_imports=self._mail_record(uid, event.sequence, ids)
        )
        self._mail_clear(uid)
        if not created:
            key = "mail_no_days_removed" if removed else "mail_no_days"
            await self._mail_notice(key, uid)
        return {"result": "imported", "created": len(created), "removed": removed}

    def _mail_record(
        self, uid: str, sequence: int, ids: tuple[str, ...]
    ) -> list[MailImport]:
        rest = [m for m in self.data.mail_imports if m.uid != uid]
        return [*rest, MailImport(uid, sequence, ids)]

    def _mail_tag(self, uid: str) -> str:
        return "arbeitszeit_mail_" + sha256(uid.encode()).hexdigest()[:12]

    def _mail_clear(self, uid: str) -> None:
        data = {"tag": self._mail_tag(uid)}
        spawn_send(self.hass, self.entry, "mail clear", "clear_notification", data)

    async def _mail_notice(self, key: str, uid: str, **placeholders: str) -> None:
        texts = await translations(self.hass, "common")
        data = {"channel": "Arbeitszeit", "tag": self._mail_tag(uid)}
        message = fill(texts.get(key, key), placeholders)
        title = texts.get("mail_title", "Arbeitszeit")
        spawn_send(self.hass, self.entry, "mail notice", message, data, title)

    def _minutes(self, text: str) -> int:
        minutes = check.parse_hours(text)
        check.check_booking_minutes(minutes, text)
        return minutes

    async def _set_weeks(self, changed: dict[date, int | None]) -> None:
        notes = {b.date: b.note for b in self.data.bookings}
        kept = [b for b in self.data.bookings if b.date not in changed]
        added = [
            Booking(monday, minutes, notes.get(monday, ""))
            for monday, minutes in changed.items()
            if minutes is not None
        ]
        await self._commit(bookings=sorted([*kept, *added], key=lambda b: b.date))

    @_translated
    async def book_week(self, date: date, hours: str) -> dict[str, Any]:
        await self._set_weeks({week_start(date): self._minutes(hours)})
        return {}

    @_translated
    async def save_weeks(
        self, weeks: list[dict[str, Any]]
    ) -> list[dict[str, Any]] | None:
        stored = {b.date: b.minutes for b in self.data.bookings}
        clashes, changed = [], {}
        for item in weeks:
            monday, text = week_start(item["date"]), item["hours"].strip()
            minutes = self._minutes(text) if text else None
            found = stored.get(monday)
            if found not in (item["shown"], minutes):
                clashes.append({"date": monday.isoformat(), "stored": found})
            changed[monday] = minutes
        if clashes:
            return clashes
        await self._set_weeks(changed)
        return None

    @_translated
    async def delete_week_booking(self, date: date) -> dict[str, Any]:
        monday = week_start(date)
        if all(b.date != monday for b in self.data.bookings):
            raise ValidationError("booking_not_found")
        await self._set_weeks({monday: None})
        return {}

    @_translated
    async def export(self, period: str, **bounds: date) -> dict[str, Any]:
        path = await async_export(self, period, bounds.get("from"), bounds.get("to"))
        return {"path": str(path)}

    @_translated
    async def confirm_einsatz(self, alarm_time: datetime) -> dict[str, Any]:
        if self.engine is None:
            raise ValidationError("einsatz_no_match")
        alarm = self._aware(alarm_time)
        outcome = await self.run_action(
            lambda e: e.confirm_einsatz(alarm), lambda r: r == "confirmed"
        )
        if outcome == "no_match":
            raise ValidationError("einsatz_no_match")
        return {}

    @_translated
    async def edit_einsatz(
        self,
        session_id: str,
        no_credit: bool | None = None,
        employer_credit_hours: str | None = None,
        clear_employer_credit: bool = False,
        form_handed_in: date | None = None,
        clear_form_handed_in: bool = False,
    ) -> dict[str, Any]:
        current = self._session(session_id)
        edited = self._recredited(
            current,
            no_credit,
            employer_credit_hours,
            clear_employer_credit,
            form_handed_in,
            clear_form_handed_in,
        )
        await self._store_edit(current, edited, None)
        label = self.label_of(current.id)
        return {"session": label}
