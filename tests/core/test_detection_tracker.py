"""Detection signals driving the tracker end to end (PR 9 review)."""

from datetime import timedelta

from custom_components.arbeitszeit.core.detection import RawSignals, evaluate
from custom_components.arbeitszeit.core.model import TrackerState
from custom_components.arbeitszeit.core.tracker import CloseReason, CloseSession
from tests.core.test_detection import ALIVE, CALIB, CFG, DEAD, T0
from tests.core.tracker_sim import Sim


class Feed:
    """Readings -> detection -> tracker, the way the runtime will wire it."""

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
    # last good polls: working through the KVM while the monitor shows its PC value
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
    # last good poll: the monitor is on its laptop value, the KVM says pc
    feed.read(0, **{**ALIVE, "kvm": "pc", "monitors": {"SN-A": "0x11"}})
    for offset in (60, 3600, 7200):
        feed.read(offset, **{**ALIVE, "kvm": None, "monitors": {}})
    feed.advance(10_000)
    assert feed.sim.snap.state is TrackerState.IDLE
    assert feed.sim.sessions == {}
