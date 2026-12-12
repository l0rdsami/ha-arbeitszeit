"""PR 17: only a *known* „start_ok is false“ clears the re-arm block.

A reading that is merely unknown (sensor unavailable) says nothing about whether
the person still sits at the laptop, so „Jetzt stoppen“ at the desk must not
restart the session just because a sensor blinked.
"""

from custom_components.arbeitszeit.core.model import TrackerSnapshot
from custom_components.arbeitszeit.core.tracker import TimerName

from .test_detection import ALIVE, run
from .tracker_sim import Sim, t


def blocked() -> Sim:
    return Sim(snapshot=TrackerSnapshot(rearm_required=True))


def test_a_known_false_reading_clears_the_rearm():
    sim = blocked()
    sim.sig(t(8, 0), at_desk=False, start_ok=False)
    assert sim.snap.rearm_required is False


def test_an_unknown_reading_keeps_the_rearm():
    sim = blocked()
    sim.sig(
        t(8, 0), at_desk=None, laptop_in_use=None, start_ok=False, start_known=False
    )
    assert sim.snap.rearm_required is True
    sim.sig(t(8, 1), at_desk=True, laptop_in_use=True, start_ok=True)
    assert sim.snap.timers == {}  # still no start debounce


def test_an_unknown_reading_still_stops_a_running_start_debounce():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    assert TimerName.START_DEBOUNCE in sim.snap.timers
    sim.sig(t(8, 1), start_ok=False, start_known=False)
    assert sim.snap.timers == {}


def test_detection_marks_a_missing_sensor_as_not_known():
    unknown = run([(0, {}), (130, {})], **{**ALIVE, "presence": None}).signals
    assert (unknown.start_ok, unknown.start_known) == (False, False)


def test_detection_knows_when_the_desk_is_empty():
    empty = run([(0, {}), (130, {})], **{**ALIVE, "presence": False}).signals
    assert (empty.start_ok, empty.start_known) == (False, True)


def test_detection_knows_when_the_pc_is_in_use():
    raw = {**ALIVE, "pc_online": True, "kvm": "pc", "monitors": {"SN-A": "0x12"}}
    assert run([(0, {}), (130, {})], **raw).signals.start_known is True


def test_detection_knows_when_work_may_start():
    sig = run([(0, {}), (130, {})], **ALIVE).signals
    assert (sig.start_ok, sig.start_known) == (True, True)


def test_a_known_laptop_offline_is_known_not_to_work():
    sig = run([(0, {}), (130, {})], **{**ALIVE, "laptop_trackers": (False,)}).signals
    assert sig.laptop_in_use is False
    assert sig.start_known is True
