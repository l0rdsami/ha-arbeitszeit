"""Test driver for the tracker: plays events the way the runtime later will.

It only keeps books (which sessions exist after the effects) and fires timers
at their deadlines; it holds none of the tracker's rules.
"""

from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from custom_components.arbeitszeit.core.ledger import Ledger
from custom_components.arbeitszeit.core.model import (
    BalanceBase,
    BreakStatus,
    Schedule,
    Session,
    SessionKind,
    TrackerSnapshot,
)
from custom_components.arbeitszeit.core.tracker import (
    ActionKind,
    AddBreak,
    CancelTimer,
    CloseSession,
    ConfirmEinsatz,
    DiscardSession,
    ManualStart,
    ManualStop,
    OpenSession,
    SetBreakStatus,
    SetTimer,
    Signals,
    TimerFired,
    TrackerConfig,
    UserAction,
    restore,
    step,
)

TZ = ZoneInfo("Europe/Berlin")
CFG = TrackerConfig(tz=TZ)
STANDARD = Schedule(valid_from=date(2026, 1, 1), minutes=(420,) * 5 + (0, 0))
MON = date(2026, 12, 7)


def t(hour, minute=0, second=0, day=7):
    """Local time on Mon 7 Dec 2026 (or `day` of December)."""
    return datetime(2026, 12, day, hour, minute, second, tzinfo=TZ)


# What the sensors say while nothing special happens: working at the laptop.
LEVELS = {
    "at_desk": True,
    "laptop_online": True,
    "laptop_in_use": True,
    "pc_active": False,
    "start_ok": False,
    "person_home": True,
    "einsatz_alarm": False,
    "einsatz_end": False,
    "in_office_zone": False,
}


class Sim:
    def __init__(self, snapshot=None, config=CFG, **levels):
        self.snap = snapshot or TrackerSnapshot()
        self.config = config
        self.levels = {**LEVELS, **levels}
        self.effects = []  # everything, in order
        self.last = ()  # effects of the latest event
        self.sessions = {}
        self._ids = 0

    def new_id(self):
        self._ids += 1
        return f"id{self._ids}"

    # -- feeding events -----------------------------------------------------

    def _apply(self, result):
        self.snap = result.snapshot
        self.last = result.effects
        self.effects.extend(result.effects)
        for e in result.effects:
            self._book(e)
        return result.effects

    def _book(self, e):
        match e:
            case OpenSession():
                self.sessions[e.session_id] = Session(
                    id=e.session_id,
                    kind=e.kind,
                    start=e.start,
                    source=e.source,
                    confirmed=e.confirmed,
                )
            case CloseSession():
                self.sessions[e.session_id] = replace(
                    self.sessions[e.session_id], end=e.end
                )
            case DiscardSession():
                del self.sessions[e.session_id]
            case ConfirmEinsatz():
                self.sessions[e.session_id] = replace(
                    self.sessions[e.session_id], confirmed=True
                )
            case AddBreak():
                s = self.sessions[e.session_id]
                self.sessions[e.session_id] = replace(s, breaks=[*s.breaks, e.brk])
            case SetBreakStatus():
                for sid, s in self.sessions.items():
                    self.sessions[sid] = replace(
                        s,
                        breaks=[
                            replace(b, status=e.status) if b.id == e.break_id else b
                            for b in s.breaks
                        ],
                    )

    def send(self, event):
        return self._apply(step(self.snap, event, self.config, self.new_id))

    def sig(self, at, **changes):
        """Sensors change (kept until changed again) and are evaluated at `at`."""
        self.levels.update(changes)
        return self.send(Signals(at=at, **self.levels))

    def fire(self, name, at):
        return self.send(TimerFired(name=name, at=at))

    def act(self, kind, at, **kw):
        return self.send(UserAction(kind=kind, at=at, **kw))

    def manual_start(self, at, start):
        return self.send(ManualStart(at=at, start=start))

    def manual_stop(self, at, end):
        return self.send(ManualStop(at=at, end=end))

    def restore(self, at, einsatz_alarm=False):
        return self._apply(
            restore(
                self.snap,
                at,
                self.config,
                self.new_id,
                einsatz_alarm=einsatz_alarm,
            )
        )

    def advance(self, to):
        """Real timers: fire every deadline up to and including `to`, in order."""
        while True:
            due = sorted((d, n) for n, d in self.snap.timers.items() if d <= to)
            if not due:
                return
            deadline, name = due[0]
            self.fire(name, deadline)

    # -- looking at the outcome --------------------------------------------

    def of(self, cls, effects=None):
        return [
            e for e in (self.last if effects is None else effects) if type(e) is cls
        ]

    def all_of(self, cls):
        return [e for e in self.effects if type(e) is cls]

    def emitted(self, event, effects=None):
        return [
            e.payload
            for e in (self.last if effects is None else effects)
            if type(e).__name__ == "Emit" and e.event == event
        ]

    def logged(self, kind):
        return [
            e.data for e in self.last if type(e).__name__ == "Log" and e.kind == kind
        ]

    def timer_effects(self):
        return [e for e in self.last if isinstance(e, SetTimer | CancelTimer)]

    def session(self, index=0):
        return list(self.sessions.values())[index]

    def worked(self, day=MON):
        ledger = Ledger(
            sessions=list(self.sessions.values()),
            schedules=[STANDARD],
            tz=TZ,
            now=t(23, 59, day=day.day),
            base=BalanceBase(start_date=day),
        )
        return ledger.day(day).worked

    def credit(self, day=MON):
        ledger = Ledger(
            sessions=list(self.sessions.values()),
            schedules=[STANDARD],
            tz=TZ,
            now=t(23, 59, day=day.day),
            base=BalanceBase(start_date=day),
        )
        return ledger.day(day).credit


def h(hours=0, minutes=0):
    return timedelta(hours=hours, minutes=minutes)


__all__ = [
    "CFG",
    "MON",
    "TZ",
    "ActionKind",
    "BreakStatus",
    "SessionKind",
    "Sim",
    "h",
    "t",
]
