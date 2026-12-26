import pytest

from custom_components.arbeitszeit.core.model import EinsatzPhase, SessionKind
from custom_components.arbeitszeit.core.tracker import EventName, OpenSession

from .tracker_sim import ActionKind, Sim, h, t

CHECK = EventName.EINSATZ_CHECK


def confirmed_call() -> Sim:
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    return sim


def pending_call() -> Sim:
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    return sim


def calls(sim: Sim) -> list:
    return [s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ]


def asked(sim: Sim) -> int:
    return len(sim.emitted(CHECK, sim.effects))


@pytest.mark.parametrize("make", [confirmed_call, pending_call])
def test_an_alarm_that_is_unknown_after_the_start_decides_nothing(make):
    sim = make()
    start = t(19, 40) if make is confirmed_call else t(19, 3)
    sim.restore(start, einsatz_alarm=None)
    sim.sig(start + h(minutes=1), einsatz_alarm=None)
    assert asked(sim) == 0
    assert sim.snap.einsatz.check_pending is False
    assert [c.end for c in calls(sim)] == [None]


@pytest.mark.parametrize("make", [confirmed_call, pending_call])
def test_the_first_reading_on_continues_the_same_call_without_a_message(make):
    sim = make()
    first = calls(sim)[0]
    sim.restore(t(19, 6), einsatz_alarm=None)
    sim.sig(t(19, 7), einsatz_alarm=True)
    assert asked(sim) == 0
    assert sim.of(OpenSession) == []
    assert calls(sim) == [first]
    assert sim.snap.einsatz.check_pending is False
    assert sim.snap.einsatz.alarm_at == t(19, 0)
    assert sim.snap.calls[0].session_id == first.id
    assert sim.emitted(EventName.EINSATZ_ENDED, sim.effects) == []


def test_an_unconfirmed_call_is_confirmed_later_by_leaving_home():
    sim = pending_call()
    sim.restore(t(19, 3), einsatz_alarm=None)
    sim.sig(t(19, 4), einsatz_alarm=True)
    sim.sig(t(19, 6), einsatz_alarm=True, person_home=False)
    assert calls(sim)[0].confirmed is True
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert len(sim.emitted(EventName.EINSATZ_STARTED, sim.effects)) == 1


def test_the_first_reading_off_asks_and_keeps_the_call():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.sig(t(19, 41), einsatz_alarm=None)
    sim.sig(t(19, 42), einsatz_alarm=False)
    assert asked(sim) == 1
    assert sim.snap.einsatz.check_pending is True
    assert [c.end for c in calls(sim)] == [None]
    sim.sig(t(19, 43), einsatz_alarm=False)
    assert asked(sim) == 1


def test_a_reading_off_after_the_question_was_answered_by_on_starts_a_new_call():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.sig(t(19, 42), einsatz_alarm=False)
    sim.sig(t(23, 0), einsatz_alarm=True)
    assert [(c.start, c.end) for c in calls(sim)] == [
        (t(19, 0), t(23, 0)),
        (t(23, 0), None),
    ]


def test_still_unknown_after_five_minutes_asks_once():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 44, 59))
    assert asked(sim) == 0
    sim.advance(t(19, 45))
    assert asked(sim) == 1
    assert sim.snap.einsatz.check_pending is True
    assert [c.end for c in calls(sim)] == [None]
    sim.advance(t(23, 0))
    assert asked(sim) == 1


def test_on_after_the_question_by_timeout_continues_the_call_and_clears_it():
    sim = confirmed_call()
    first = calls(sim)[0]
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 50))
    sim.sig(t(19, 51), einsatz_alarm=True)
    assert sim.snap.einsatz.check_pending is False
    assert sim.of(OpenSession) == []
    assert calls(sim) == [first]
    assert sim.snap.einsatz.alarm_at == t(19, 0)
    sim.sig(t(20, 0), einsatz_alarm=False)
    assert calls(sim)[0].end == t(20, 0)


def test_off_after_the_question_by_timeout_makes_a_later_on_a_new_call():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 50))
    sim.sig(t(19, 52), einsatz_alarm=False)
    sim.sig(t(19, 55), einsatz_alarm=True)
    assert [(c.start, c.end) for c in calls(sim)] == [
        (t(19, 0), t(19, 55)),
        (t(19, 55), None),
    ]


def test_the_end_sensor_still_ends_the_call_while_the_alarm_is_unknown():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.sig(t(19, 42), einsatz_alarm=None, einsatz_end=True)
    assert calls(sim)[0].end == t(19, 42)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    sim.advance(t(23, 0))
    assert asked(sim) == 0


def test_the_end_sensor_still_ends_the_call_after_the_question_by_timeout():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 50))
    sim.sig(t(19, 52), einsatz_alarm=None, einsatz_end=True)
    assert calls(sim)[0].end == t(19, 52)
    assert sim.snap.einsatz.check_pending is False


def test_several_restarts_in_a_row_keep_waiting_and_then_continue():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.restore(t(19, 42), einsatz_alarm=None)
    sim.restore(t(19, 44), einsatz_alarm=None)
    sim.advance(t(19, 48))
    assert asked(sim) == 0
    sim.sig(t(19, 48, 30), einsatz_alarm=True)
    assert asked(sim) == 0
    assert [c.end for c in calls(sim)] == [None]
    assert len(calls(sim)) == 1


def test_a_restart_after_the_question_by_timeout_does_not_ask_again_and_on_continues():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 50))
    sim.restore(t(19, 52), einsatz_alarm=None)
    sim.restore(t(19, 54), einsatz_alarm=None)
    sim.advance(t(20, 30))
    assert asked(sim) == 1
    sim.sig(t(20, 31), einsatz_alarm=True)
    assert sim.snap.einsatz.check_pending is False
    assert len(calls(sim)) == 1
    assert calls(sim)[0].end is None


def test_a_restart_that_sees_the_alarm_on_continues_after_an_earlier_unknown_one():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 50))
    sim.restore(t(19, 52), einsatz_alarm=True)
    assert sim.snap.einsatz.check_pending is False
    sim.sig(t(19, 53), einsatz_alarm=True)
    assert len(calls(sim)) == 1


def test_a_restart_that_sees_the_alarm_off_after_an_unknown_one_asks_and_on_is_new():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.restore(t(19, 42), einsatz_alarm=False)
    assert sim.snap.einsatz.check_pending is True
    sim.sig(t(19, 50), einsatz_alarm=True)
    assert len(calls(sim)) == 2


def test_a_restart_with_the_alarm_off_asks_as_before():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=False)
    assert asked(sim) == 1


def test_a_call_that_ended_before_the_restart_waits_for_nothing():
    sim = confirmed_call()
    sim.sig(t(19, 30), einsatz_alarm=False)
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(23, 0))
    assert asked(sim) == 0
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE


def test_downtime_longer_than_five_minutes_still_waits_for_the_first_reading():
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.restore(t(21, 0), einsatz_alarm=None)
    assert asked(sim) == 0
    sim.sig(t(21, 1), einsatz_alarm=True)
    assert len(calls(sim)) == 1


@pytest.mark.parametrize("restart", [False, True])
def test_hours_and_credit_do_not_depend_on_the_restart(restart):
    sim = Sim()
    sim.manual_start(t(8, 0), t(8, 0))
    sim.sig(t(14, 32), einsatz_alarm=True)
    sim.sig(t(14, 35), einsatz_alarm=True, person_home=False)
    if restart:
        sim.restore(t(14, 50), einsatz_alarm=None)
        sim.sig(t(14, 51), einsatz_alarm=True)
    sim.sig(t(16, 32), einsatz_alarm=False)
    (call,) = calls(sim)
    assert (call.start, call.end, call.confirmed) == (t(14, 32), t(16, 32), True)
    assert sim.worked() == h(6, 32)
    assert sim.credit() == h(0, 28)


def asked_by_timeout() -> Sim:
    sim = confirmed_call()
    sim.restore(t(19, 40), einsatz_alarm=None)
    sim.advance(t(19, 50))
    assert sim.snap.einsatz.check_pending is True
    return sim


def settle_by_button(sim: Sim, moment) -> None:
    sim.act(
        ActionKind.EINSATZ_ENDED, t(19, 55), session_id=calls(sim)[0].id, moment=moment
    )


def settle_by_delete(sim: Sim, moment) -> None:
    sim.act(ActionKind.DELETE, t(19, 55), session_id=calls(sim)[0].id)


@pytest.mark.parametrize("settle", [settle_by_button, settle_by_delete])
@pytest.mark.parametrize("moment", [None, t(19, 30)])
def test_a_call_settled_with_the_alarm_unknown_does_not_start_on_the_same_alarm(
    settle, moment
):
    sim = asked_by_timeout()

    settle(sim, moment)
    sim.sig(t(19, 56), einsatz_alarm=None)
    sim.sig(t(20, 10), einsatz_alarm=True)
    sim.sig(t(20, 11), einsatz_alarm=True)

    assert len(sim.all_of(OpenSession)) == 1
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    sim.sig(t(20, 20), einsatz_alarm=False)
    sim.sig(t(20, 30), einsatz_alarm=True)
    assert len(sim.all_of(OpenSession)) == 2


def clipped(sim: Sim) -> list:
    return [e for e in sim.effects if type(e).__name__ == "ClipWork"]


def leaving_while_unknown(left_at, alarm_then):
    sim = pending_call()
    sim.restore(t(19, 3), einsatz_alarm=None)
    sim.sig(left_at, einsatz_alarm=None, person_home=False)
    return sim


def test_leaving_home_confirms_nothing_while_the_alarm_is_unknown():
    sim = leaving_while_unknown(t(19, 4), None)
    sim.sig(t(19, 5), einsatz_alarm=None, person_home=False)
    assert calls(sim)[0].confirmed is False
    assert clipped(sim) == []


def test_a_first_reading_off_asks_and_does_not_confirm_the_call_that_was_left():
    sim = leaving_while_unknown(t(19, 4), None)
    sim.sig(t(19, 5), einsatz_alarm=False, person_home=False)
    assert asked(sim) == 1
    assert calls(sim)[0].confirmed is False
    assert clipped(sim) == []
    assert [c.end for c in calls(sim)] == [None]


def test_a_first_reading_on_confirms_a_call_left_within_ten_minutes():
    sim = leaving_while_unknown(t(19, 4), None)
    sim.sig(t(19, 6), einsatz_alarm=True, person_home=False)
    assert calls(sim)[0].confirmed is True
    assert [c.limit for c in clipped(sim)] == [t(19, 0)]
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert asked(sim) == 0


def test_ten_minutes_that_run_out_while_unknown_still_confirm_a_call_left_in_time():
    sim = leaving_while_unknown(t(19, 4), None)
    sim.advance(t(19, 12))
    assert calls(sim)[0].confirmed is False
    sim.sig(t(19, 13), einsatz_alarm=True, person_home=False)
    assert calls(sim)[0].confirmed is True
    assert [c.limit for c in clipped(sim)] == [t(19, 0)]


def test_leaving_after_the_ten_minutes_does_not_confirm_when_the_alarm_is_known():
    sim = pending_call()
    sim.restore(t(19, 3), einsatz_alarm=None)
    sim.sig(t(19, 12), einsatz_alarm=None, person_home=False)
    sim.sig(t(19, 13), einsatz_alarm=True, person_home=False)
    assert calls(sim)[0].confirmed is False
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert clipped(sim) == []


def test_a_restart_that_already_reads_off_still_confirms_by_leaving_in_time():
    sim = pending_call()
    sim.restore(t(19, 3), einsatz_alarm=False)
    sim.sig(t(19, 5), einsatz_alarm=False, person_home=False)
    assert calls(sim)[0].confirmed is True


def test_off_after_an_unknown_start_still_confirms_by_leaving_in_time():
    sim = pending_call()
    sim.restore(t(19, 3), einsatz_alarm=None)
    sim.sig(t(19, 3, 1), einsatz_alarm=False)
    assert asked(sim) == 1
    sim.sig(t(19, 5), einsatz_alarm=False, person_home=False)
    assert calls(sim)[0].confirmed is True
    assert [c.limit for c in clipped(sim)] == [t(19, 0)]


@pytest.mark.parametrize("second", [t(19, 6), t(19, 30)])
def test_off_in_a_second_start_after_leaving_while_unknown_only_asks(second):
    sim = pending_call()
    sim.restore(t(19, 3), einsatz_alarm=None)
    sim.sig(t(19, 4), einsatz_alarm=None, person_home=False)
    sim.restore(second, einsatz_alarm=False)
    sim.sig(second + h(minutes=1), einsatz_alarm=False, person_home=False)
    assert asked(sim) == 1
    assert calls(sim)[0].confirmed is False
    assert clipped(sim) == []
