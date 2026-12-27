from custom_components.arbeitszeit.core.model import (
    EinsatzPhase,
    SessionSource,
    TrackerState,
)
from custom_components.arbeitszeit.core.tracker import (
    CloseReason,
    CloseSession,
    EventName,
    TimerName,
    stamp,
)

from .tracker_sim import ActionKind, Sim, t

CHECK = EventName.CHECK_QUESTION


def started_on_the_sofa(**levels) -> Sim:
    sim = Sim(**levels)
    sim.sig(t(17, 59), at_desk=False, laptop_in_use=True, start_ok=False)
    sim.manual_start(t(18, 0), t(18, 0))
    return sim


def asked_at_2000() -> Sim:
    sim = started_on_the_sofa()
    sim.advance(t(20, 0))
    return sim


def test_a_session_started_at_an_empty_desk_never_asks_where_you_went():
    sim = started_on_the_sofa()
    sim.sig(t(18, 1), at_desk=False)
    sim.sig(t(18, 10), at_desk=False)
    sim.advance(t(19, 59, 59))
    assert sim.snap.state is TrackerState.WORKING
    assert sim.emitted(EventName.LEFT_DESK, sim.effects) == []
    assert sim.session().source is SessionSource.MANUAL


def test_two_hours_after_the_start_it_asks_whether_you_are_still_at_it():
    sim = started_on_the_sofa()
    sim.advance(t(19, 59, 59))
    assert sim.emitted(CHECK, sim.effects) == []
    sim.advance(t(20, 0))
    (asked,) = sim.emitted(CHECK, sim.effects)
    assert asked == {
        "session_id": sim.session().id,
        "start": t(18, 0),
        "asked_at": t(20, 0),
    }
    assert sim.snap.asked_at == t(20, 0)
    assert sim.snap.state is TrackerState.WORKING


def test_the_two_hours_count_from_the_start_action_not_from_the_given_start():
    sim = Sim()
    sim.sig(t(17, 59), at_desk=False)
    sim.manual_start(t(18, 0), t(16, 30))
    sim.advance(t(19, 59, 59))
    assert sim.emitted(CHECK, sim.effects) == []
    sim.advance(t(20, 0))
    (asked,) = sim.emitted(CHECK, sim.effects)
    assert asked["start"] == t(16, 30)


def test_no_answer_within_an_hour_ends_the_session_at_the_time_of_the_question():
    sim = asked_at_2000()
    sim.advance(t(20, 59, 59))
    assert sim.snap.state is TrackerState.WORKING
    sim.advance(t(21, 0))
    (close,) = sim.of(CloseSession, sim.effects)
    assert (close.end, close.reason) == (t(20, 0), CloseReason.AUTO)
    assert sim.snap.state is TrackerState.IDLE
    assert sim.session().end == t(20, 0)


def test_continue_keeps_it_running_and_asks_again_two_hours_after_the_answer():
    sim = asked_at_2000()
    sim.act(
        ActionKind.CONTINUE,
        t(20, 10),
        session_id=sim.session().id,
        asked=stamp(t(20, 0)),
    )
    assert sim.snap.asked_at is None
    sim.advance(t(22, 9, 59))
    assert len(sim.emitted(CHECK, sim.effects)) == 1
    sim.advance(t(22, 10))
    assert len(sim.emitted(CHECK, sim.effects)) == 2
    assert sim.snap.asked_at == t(22, 10)
    sim.advance(t(23, 10))
    assert sim.session().end == t(22, 10)


def test_stop_now_ends_it_at_the_answer():
    sim = asked_at_2000()
    sim.act(
        ActionKind.STOP_NOW,
        t(20, 5),
        session_id=sim.session().id,
        asked=stamp(t(20, 0)),
    )
    assert sim.session().end == t(20, 5)
    assert sim.snap.state is TrackerState.IDLE
    assert sim.snap.rearm_required is True


def test_an_answer_to_an_older_question_is_ignored():
    sim = asked_at_2000()
    sim.act(
        ActionKind.CONTINUE,
        t(20, 5),
        session_id=sim.session().id,
        asked=stamp(t(19, 0)),
    )
    assert sim.snap.asked_at == t(20, 0)
    assert sim.logged("ignored_action")


def test_sitting_down_for_two_minutes_hands_back_to_the_normal_rules():
    sim = started_on_the_sofa()
    sim.sig(t(19, 0), at_desk=True)
    sim.advance(t(19, 1, 59))
    assert TimerName.CHECK in sim.snap.timers
    sim.advance(t(19, 2))
    assert sim.snap.timers == {}
    sim.advance(t(23, 0))
    assert sim.emitted(CHECK, sim.effects) == []
    assert sim.snap.state is TrackerState.WORKING
    sim.sig(t(23, 30), at_desk=False)
    assert sim.snap.state is TrackerState.AWAY


def test_a_short_visit_to_the_desk_does_not_count():
    sim = started_on_the_sofa()
    sim.sig(t(19, 0), at_desk=True)
    sim.sig(t(19, 1), at_desk=False)
    sim.advance(t(20, 0))
    assert len(sim.emitted(CHECK, sim.effects)) == 1


def test_sitting_down_while_the_question_is_open_clears_it():
    sim = asked_at_2000()
    sim.sig(t(20, 10), at_desk=True)
    sim.advance(t(20, 12))
    assert sim.snap.asked_at is None
    assert sim.snap.timers == {}
    sim.advance(t(23, 0))
    assert sim.session().end is None


def test_the_hour_to_answer_waits_while_you_sit_down_and_resumes_if_you_leave_again():
    sim = asked_at_2000()
    sim.sig(t(20, 59), at_desk=True)
    sim.advance(t(21, 0))
    assert sim.session().end is None
    sim.sig(t(21, 0, 30), at_desk=False)
    sim.advance(t(21, 1))
    assert sim.session().end == t(20, 0)


def test_a_session_started_with_the_desk_unknown_or_occupied_is_unchanged():
    for desk in (None, True):
        sim = Sim()
        sim.sig(t(17, 59), at_desk=desk)
        sim.manual_start(t(18, 0), t(18, 0))
        assert TimerName.CHECK not in sim.snap.timers
        sim.sig(t(18, 1), at_desk=False)
        assert sim.snap.state is TrackerState.AWAY


def test_pc_use_ends_it_as_before():
    sim = started_on_the_sofa()
    sim.sig(t(19, 0), pc_active=True, at_desk=False)
    sim.advance(t(19, 1))
    (close,) = sim.of(CloseSession, sim.effects)
    assert (close.end, close.reason) == (t(19, 0), CloseReason.PC)


def test_a_restart_keeps_the_original_deadlines():
    sim = started_on_the_sofa()
    sim.restore(t(19, 0))
    assert sim.snap.timers[TimerName.CHECK] == t(20, 0)
    sim.advance(t(20, 0))
    sim.restore(t(20, 30))
    assert sim.snap.timers[TimerName.AUTO_STOP] == t(21, 0)
    assert sim.snap.asked_at == t(20, 0)
    sim.restore(t(22, 0))
    assert sim.session().end == t(20, 0)


def test_a_restart_after_both_deadlines_closes_it_at_the_first_one():
    sim = started_on_the_sofa()
    sim.restore(t(21, 30))
    assert sim.session().end == t(20, 0)
    assert len(sim.emitted(CHECK, sim.effects)) == 1


def test_an_einsatz_that_confirms_ends_it_as_before():
    sim = started_on_the_sofa(person_home=True)
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 5), person_home=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert sim.snap.state is TrackerState.IDLE
    assert sim.of(CloseSession, sim.effects)[0].reason is CloseReason.EINSATZ


def test_a_pc_seconds_before_the_deadline_changes_nothing():
    sim = asked_at_2000()
    sim.sig(t(20, 59, 50), pc_active=True)
    sim.advance(t(21, 2))
    (close,) = sim.of(CloseSession, sim.effects)
    assert (close.end, close.reason) == (t(20, 0), CloseReason.AUTO)
