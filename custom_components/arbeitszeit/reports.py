import logging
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
from .runtime import hours, open_weeks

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
                (
                    "reminder",
                    week,
                    "arbeitszeit_booking_reminder",
                    self._reminder(week, ledger),
                )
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
                if figures.target or figures.credited:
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
            if ledger.day(d).target
        ]
        if not working:
            return None
        last = working[-1]
        if today == last or (today.weekday() == WORKDAYS - 1 and last < today):
            return key
        return None

    def _daily(self, day: date, ledger) -> dict[str, Any]:
        figures = ledger.day(day)
        week = ledger.period(ledger.week_days(day))
        return {
            "type": "daily",
            "date": day.isoformat(),
            "tracked_h": hours(figures.credited),
            "target_h": hours(figures.target),
            "week_h": hours(week.credited),
            "week_target_h": hours(week.target),
        }

    def _monthly(self, ledger) -> dict[str, Any]:
        first = _last_month(ledger.today)
        figures = ledger.month(first, ledger.start_date)
        return {
            "type": "monthly",
            "month": _month(first),
            "worked_h": hours(figures.worked),
            "einsatz_h": hours(figures.credit),
            "einsatz_estimated_h": hours(figures.estimated),
            "absences": self.runtime.absences_in(first, ledger.start_date),
            "open_weeks": open_weeks(ledger.open_weeks(first)),
            "open_calls": [
                {
                    "date": ledger.einsatz_date(c).isoformat(),
                    "start": c.start.astimezone(self.runtime.tz).isoformat(),
                    "end": c.end.astimezone(self.runtime.tz).isoformat(),
                    "form_handed_in": c.form_handed_in and c.form_handed_in.isoformat(),
                }
                for c in sorted(ledger.open_calls(), key=lambda c: c.start)
                if _month(ledger.einsatz_date(c)) == _month(first)
            ],
        }

    def _reminder(self, week: str, ledger) -> dict[str, Any]:
        running = self.runtime.open_work() is not None
        days = ledger.week_days(ledger.today)
        total = ledger.period(days)
        calls = sorted(ledger.open_calls(), key=lambda c: c.start)
        forms, credits_ = (
            [
                c.start.astimezone(self.runtime.tz).date().isoformat()
                for c in calls
                if bool(c.form_handed_in) is handed_in
            ]
            for handed_in in (False, True)
        )
        return {
            "week": week,
            "stand": dt_util.now().strftime("%H:%M"),
            "forms": forms,
            "credits": credits_,
            "days": [
                {
                    "datum": f.day.isoformat(),
                    "erfasst_h": hours(f.worked),
                    "buerotag": f.buerotag,
                    "laeuft": running and f.day == ledger.today,
                }
                for f in days
                if f.day <= ledger.today and f.worked
            ],
            "week_h": hours(total.credited),
            "week_target_h": hours(total.target),
            **self.runtime.week_booking(ledger, week_start(ledger.today)),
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
