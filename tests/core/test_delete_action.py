"""PR 17 review: deleting a session by hand is not a false detection.

`DELETE` ends the open session like „Stimmt nicht“ (discarded, re-arm), but writes
no `false_positive` entry: a session the user started himself says nothing about
the detection.
"""

from custom_components.arbeitszeit.core.model import TrackerState
from custom_components.arbeitszeit.core.tracker import ActionKind, EventName

from .test_tracker import working_since
from .tracker_sim import t


def test_delete_drops_the_session_without_a_false_positive():
    sim = working_since()
    sim.act(ActionKind.DELETE, t(9, 0))
    assert sim.snap.state is TrackerState.IDLE
    assert sim.sessions == {}
    assert sim.snap.rearm_required is True
    assert sim.logged("false_positive") == []
    assert len(sim.emitted(EventName.DISCARDED)) == 1


def test_delete_without_a_session_is_ignored():
    from .tracker_sim import Sim

    sim = Sim()
    sim.act(ActionKind.DELETE, t(9, 0))
    assert len(sim.logged("ignored_action")) == 1
