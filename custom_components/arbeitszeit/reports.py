import logging
from collections.abc import Callable
from datetime import datetime, time
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import DEFAULT_REMINDER_TIME, OPT_REMINDER_TIME, SIGNAL_UPDATED
from .core.model import ReportsSent
from .core.schedule import week_start
from .runtime import hours

if TYPE_CHECKING:
    from . import ArbeitszeitConfigEntry
    from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)

WORKDAYS = 5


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

    @callback
    def _check(self) -> None:
        if self._busy:
            return
        now = dt_util.now()
        ledger = self.runtime.ledger(now)
        if (week := self._reminder_week(now, ledger)) is None:
            return
        data = self._reminder(week, ledger)
        to_book = data["open_h"] > 0 and data["entries"]
        if to_book or data["before"] or data["forms"] or data["credits"]:
            self._busy = True
            self.entry.async_create_task(
                self.runtime.hass, self._deliver(week, data), "arbeitszeit reminder"
            )

    def _reminder_week(self, now: datetime, ledger) -> str | None:
        today = now.date()
        year, week, _ = today.isocalendar()
        key = f"{year}-W{week:02d}"
        at = time.fromisoformat(
            self.entry.options.get(OPT_REMINDER_TIME) or DEFAULT_REMINDER_TIME
        )
        sent = self.runtime.data.reports
        if (
            (sent and sent.reminder == key)
            or today.weekday() >= WORKDAYS
            or now.time() < at
        ):
            return None
        day = ledger.booking_day(week_start(today))
        if day is None:
            return None
        if today == day or (today.weekday() == WORKDAYS - 1 and day < today):
            return key
        return None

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

    async def _deliver(self, week: str, data: dict[str, Any]) -> None:
        try:
            await self.runtime.set_reports(ReportsSent(week))
            self.runtime.hass.bus.async_fire("arbeitszeit_booking_reminder", data)
        except HomeAssistantError:
            _LOGGER.warning("Could not save the booking reminder")
        finally:
            self._busy = False
