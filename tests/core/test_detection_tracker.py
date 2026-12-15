from datetime import timedelta

from custom_components.arbeitszeit.core.detection import RawSignals, evaluate
from custom_components.arbeitszeit.core.model import TrackerState
from custom_components.arbeitszeit.core.tracker import CloseReason, CloseSession
from tests.core.test_detection import ALIVE, CALIB, CFG, DEAD, T0
from tests.core.tracker_sim import Sim


class Feed:
    def __init__(self, calib=CALIB):
        self.sim = Sim()
        self.calib = calib
        self.state = None

    def read(self, offset, **kw):
        raw = RawSignals(at=T0 + timedelta(seconds=offset), **kw)
        ev = evaluate(raw, CFG, self.calib, self.state)
        self.state = ev.state
        self.sim.send(ev.signals)
        return ev

    def advance(self, offset):
        self.sim.advance(T0 + timedelta(seconds=offset))


def working_feed():
    feed = Feed()
    feed.read(0, **ALIVE)
    feed.advance(130)
    assert feed.sim.snap.state is TrackerState.WORKING
    return feed


def test_agent_dead_336_watts_closes_the_running_session_at_the_pc_time():
    feed = working_feed()
    feed.read(150, **{**ALIVE, "power_w": 336.0})
    ev = feed.read(300, **{**DEAD, "power_w": 336.0})
    assert ev.signals.pc_active is True
    feed.advance(330)
    assert feed.sim.snap.state is TrackerState.IDLE
    (close,) = feed.sim.all_of(CloseSession)
    assert (close.end, close.reason) == (T0 + timedelta(seconds=300), CloseReason.PC)


def test_monitor_outage_does_not_end_a_running_session():
    feed = Feed()
    pc_value = {**ALIVE, "kvm": "laptop", "monitors": {"SN-A": "0x12"}}
    feed.read(0, **pc_value)
    feed.read(70, **pc_value)
    feed.advance(200)
    assert feed.sim.snap.state is TrackerState.WORKING
    for offset in (300, 3600, 7200):
        feed.read(offset, **{**ALIVE, "kvm": None, "monitors": None})
    feed.advance(10_000)
    assert feed.sim.snap.state is TrackerState.WORKING
    assert feed.sim.all_of(CloseSession) == []


def test_monitor_outage_does_not_start_a_session():
    feed = Feed()
    feed.read(0, **{**ALIVE, "kvm": "pc", "monitors": {"SN-A": "0x11"}})
    for offset in (60, 3600, 7200):
        feed.read(offset, **{**ALIVE, "kvm": None, "monitors": {}})
    feed.advance(10_000)
    assert feed.sim.snap.state is TrackerState.IDLE
    assert feed.sim.sessions == {}


def test_a_short_presence_dropout_does_not_change_the_verdict_or_the_session():
    feed = working_feed()
    during = feed.read(600, **{**ALIVE, "presence": False})
    after = feed.read(630, **ALIVE)
    feed.advance(1000)

    assert during.signals.at_desk is True
    assert during.signals.start_ok is True
    assert after.signals.at_desk is True
    assert feed.sim.snap.state is TrackerState.WORKING
    assert feed.sim.snap.timers == {}


def test_a_real_absence_keeps_its_original_start_and_is_not_asked_later():
    feed = working_feed()
    feed.read(1000, **{**ALIVE, "presence": False})
    feed.read(1100, **{**ALIVE, "presence": False})
    gone = feed.read(1200, **{**ALIVE, "presence": False})
    feed.advance(1299)
    assert feed.sim.snap.state is TrackerState.AWAY
    feed.advance(1300)

    assert gone.signals.at_desk is False
    assert feed.sim.snap.state is TrackerState.ASKING
    assert feed.sim.snap.away_since == T0 + timedelta(seconds=1000)
    assert feed.sim.snap.asked_at == T0 + timedelta(seconds=1300)
    feed.advance(1300 + 3600)
    (close,) = feed.sim.all_of(CloseSession)
    assert (close.end, close.reason) == (
        T0 + timedelta(seconds=1000),
        CloseReason.AUTO,
    )
