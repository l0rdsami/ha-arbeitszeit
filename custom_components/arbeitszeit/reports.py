import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_DAILY_REPORT_TIME,
    DEFAULT_REMINDER_TIME,
    OPT_DAILY_REPORT_TIME,
    OPT_REMINDER_TIME,
    SIGNAL_UPDATED,
)
from .core.model import ReportsSent, SessionKind
from .core.schedule import week_start
from .runtime import hours

if TYPE_CHECKING:
    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

QUIET_MINUTES = 30
MONTHLY_AT = time(10, 0)
WORKDAYS = 5

type Due = tuple[str, Any, str, dict[str, Any]]


def _month(day: date) -> str:
    return f"{day.year}-{day.month:02d}"


def _last_month(day: date) -> date:
    return (day.replace(day=1) - timedelta(days=1)).replace(day=1)


class Reporter:
    def __init__(self, entry: ArbeitszeitConfigEntry, runtime: Runtime) -> None:
        self.entry, self.runtime = entry, runtime
        self._busy = False
        self._unsub: Callable[[], None] | None = None
        self._stopped = False
        self._unstart: Callable[[], None] | None = None

    @callback
    def start(self) -> None:
        self._unstart = async_at_started(self.runtime.hass, self.async_start)

    async def async_start(self, _hass=None) -> None:
        if self._stopped:
            return
        now = dt_util.now()
        if (
            self.runtime.data.reports is None
            and now.day == 1
            and now.time() >= MONTHLY_AT
        ):
            seeded = ReportsSent(monthly=_month(_last_month(now.date())))
            try:
                await self.runtime.set_reports(seeded)
            except HomeAssistantError:
                _LOGGER.warning("Could not save the report state")
                self.runtime.data.reports = seeded
            if self._stopped:
                return
        self._unsub = async_dispatcher_connect(
            self.runtime.hass, SIGNAL_UPDATED, self._check
        )
        self._check()

    def stop(self) -> None:
        self._stopped = True
        if self._unstart is not None:
            self._unstart()
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    def _time(self, key: str, default: str) -> time:
        return time.fromisoformat(self.entry.options.get(key) or default)

    @callback
    def _check(self) -> None:
        if self._busy:
            return
        due = self._due(dt_util.now())
        if due:
            self._busy = True
            self.entry.async_create_task(
                self.runtime.hass, self._deliver(due), "arbeitszeit report"
            )

    def _due(self, now: datetime) -> list[Due]:
        sent = self.runtime.data.reports or ReportsSent()
        ledger = self.runtime.ledger(now)
        found: list[Due] = []
        if (day := self._daily_day(now, sent, ledger)) is not None:
            found.append(("daily", day, "arbeitszeit_report", self._daily(day, ledger)))
        if (week := self._reminder_week(now, sent, ledger)) is not None:
            found.append(
                ("reminder", week, "arbeitszeit_booking_reminder", self._reminder(week))
            )
        month = _month(_last_month(now.date()))
        if now.day == 1 and now.time() >= MONTHLY_AT and sent.monthly != month:
            found.append(
                ("monthly", month, "arbeitszeit_report", self._monthly(ledger))
            )
        return found

    def _daily_day(self, now, sent, ledger) -> date | None:
        sessions = self.runtime.data.sessions
        tz, today = self.runtime.tz, now.date()
        at = self._time(OPT_DAILY_REPORT_TIME, DEFAULT_DAILY_REPORT_TIME)
        for day in (today - timedelta(days=1), today):
            if sent.daily is not None and sent.daily >= day:
                continue
            if any(
                s.end is None
                and (
                    s.kind is SessionKind.WORK
                    or s.confirmed
                    or s.start.astimezone(tz).date() == day
                )
                for s in sessions
            ):
                continue
            due = datetime.combine(day, at, tzinfo=tz).astimezone(UTC)
            ends = [
                s.end.astimezone(UTC)
                for s in sessions
                if s.start.astimezone(tz).date() == day
            ]
            if ends:
                due = max(due, max(ends) + timedelta(minutes=QUIET_MINUTES))
            if due <= now and due.astimezone(tz).date() == today:
                figures = ledger.day(day)
                if (figures.target and not figures.flex) or figures.credited:
                    return day
        return None

    def _reminder_week(self, now, sent, ledger) -> str | None:
        today = now.date()
        year, week, _ = today.isocalendar()
        key = f"{year}-W{week:02d}"
        at = self._time(OPT_REMINDER_TIME, DEFAULT_REMINDER_TIME)
        if sent.reminder == key or today.weekday() >= WORKDAYS or now.time() < at:
            return None
        monday = week_start(today)
        working = [
            d
            for d in (monday + timedelta(days=i) for i in range(WORKDAYS))
            if (f := ledger.day(d)).target and not f.flex
        ]
        if not working:
            return None
        last = working[-1]
        if today == last or (today.weekday() == WORKDAYS - 1 and last < today):
            return key
        return None

    def _daily(self, day: date, ledger) -> dict[str, Any]:
        figures = ledger.day(day)
        return {
            "type": "daily",
            "date": day.isoformat(),
            "tracked_h": hours(figures.credited),
            "target_h": hours(figures.target),
            "delta_h": None if figures.excluded else hours(figures.delta),
            "balance_h": hours(ledger.closing_balance(day)),
        }

    def _monthly(self, ledger) -> dict[str, Any]:
        first = _last_month(ledger.today)
        period = ledger.month(first, ledger.start_date)
        kinds = Counter(
            a.kind.value
            for a in self.runtime.data.absences
            if _month(a.date) == _month(first) and a.date >= ledger.start_date
        )
        return {
            "type": "monthly",
            "month": _month(first),
            "tracked_h": hours(period.credited),
            "target_h": hours(period.target),
            "delta_h": hours(period.delta),
            "balance_h": hours(
                ledger.closing_balance(ledger.today.replace(day=1) - timedelta(days=1))
            ),
            "absences": dict(kinds),
            "calls_without_credit_day": sum(
                _month(s.start.astimezone(self.runtime.tz).date()) == _month(first)
                for s in ledger.credit_questions()
            ),
        }

    def _reminder(self, week: str) -> dict[str, Any]:
        summary = self.runtime.summary
        today = summary.today.day
        running = summary.open_session is not None
        return {
            "week": week,
            "days": [
                {
                    "datum": f.day.isoformat(),
                    "erfasst_h": hours(f.worked if f.excluded else f.credited),
                    "gebucht_h": hours(f.booked),
                    "buerotag": f.excluded,
                    "laeuft": running and f.day == today,
                }
                for f in summary.week_days
                if f.day <= today
                and ((f.target and not f.flex) or f.worked or f.credit)
            ],
            "week_h": hours(summary.week.credited),
            "week_target_h": hours(summary.week.target),
            "balance_h": hours(summary.balance),
            "booked_diff_h": hours(summary.booked_diff_week),
            "days_without_booking": summary.days_without_booking,
        }

    async def _attach_csv(self, payload: dict[str, Any]) -> None:
        try:
            payload["csv_path"] = (await self.runtime.export("last_month"))["path"]
        except HomeAssistantError as err:
            _LOGGER.warning("Could not write the CSV of %s: %s", payload["month"], err)

    async def _deliver(self, due: list[Due]) -> None:
        try:
            for field, key, event, payload in due:
                if field == "monthly":
                    await self._attach_csv(payload)
                    if self._stopped:
                        return
                sent = self.runtime.data.reports or ReportsSent()
                await self.runtime.set_reports(replace(sent, **{field: key}))
                self.runtime.hass.bus.async_fire(event, payload)
        except HomeAssistantError:
            _LOGGER.warning("Could not save that a report was sent")
        finally:
            self._busy = False
