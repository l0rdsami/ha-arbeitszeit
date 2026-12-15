from datetime import timedelta

from custom_components.arbeitszeit.core.tracker import (
    AddBreak,
    CloseReason,
    CloseSession,
    EventName,
    TimerName,
)

from .test_tracker import ASKING, AWAY, IDLE, WORKING, working_since
from .tracker_sim import ActionKind, Sim, t


def asking_since_1053():
    sim = working_since()
    sim.sig(t(10, 53), at_desk=False)
    sim.advance(t(11, 0))
    assert sim.snap.state is ASKING
    return sim


def test_a_one_second_blip_does_not_end_the_question():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.sig(t(11, 26, 1), at_desk=False)
    sim.advance(t(13, 0))
    assert sim.snap.state is IDLE
    (close,) = sim.of(CloseSession, sim.effects)
    assert (close.end, close.reason) == (t(10, 53), CloseReason.AUTO)
    assert sim.all_of(AddBreak) == []
    assert sim.emitted(EventName.RESUMED, sim.effects) == []
    assert sim.emitted(EventName.BREAK_QUESTION, sim.effects) == []
    assert sim.session().end == t(10, 53)
    assert sim.session().breaks == []


def test_presence_that_stays_for_two_minutes_ends_the_break_at_the_return():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.advance(t(11, 27, 59))
    assert sim.snap.state is ASKING
    sim.advance(t(11, 28))
    assert sim.snap.state is WORKING
    (add,) = sim.all_of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(10, 53), t(11, 26))
    assert len(sim.emitted(EventName.BREAK_QUESTION, sim.effects)) == 1
    assert sim.snap.timers == {}


def test_a_new_departure_after_a_counted_return_is_a_new_away():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.advance(t(11, 28))
    sim.sig(t(11, 29), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 29)


def test_a_flapping_sensor_is_absorbed_without_churn():
    sim = asking_since_1053()
    timer_effects = 0
    for second in range(0, 600, 2):
        moment = t(11, 0) + timedelta(seconds=second)
        sim.sig(moment, at_desk=True)
        timer_effects += len(sim.timer_effects())
        sim.sig(moment + timedelta(seconds=1), at_desk=False)
        timer_effects += len(sim.timer_effects())
    assert sim.snap.state is ASKING
    assert sim.all_of(AddBreak) == []
    assert sim.emitted(EventName.RESUMED, sim.effects) == []
    assert sim.snap.timers != {}
    assert timer_effects <= 2 * 300


def test_a_repeated_present_reading_keeps_the_first_moment_of_the_return():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.sig(t(11, 26, 30), at_desk=True)
    assert sim.timer_effects() == []
    sim.sig(t(11, 27), at_desk=True)
    sim.advance(t(11, 28))
    (add,) = sim.all_of(AddBreak)
    assert add.brk.end == t(11, 26)


def test_an_unknown_reading_restarts_the_wait_for_a_return():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.sig(t(11, 27), at_desk=None)
    sim.sig(t(11, 28), at_desk=True)
    sim.advance(t(11, 29))
    assert sim.snap.state is ASKING
    sim.advance(t(11, 30))
    (add,) = sim.all_of(AddBreak)
    assert add.brk.end == t(11, 28)


def test_back_for_good_before_the_question_is_still_just_working():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 7), at_desk=True)
    sim.advance(t(11, 0))
    assert sim.snap.state is WORKING
    assert sim.emitted(EventName.LEFT_DESK, sim.effects) == []
    assert sim.all_of(AddBreak) == []


def test_a_return_that_is_pending_when_the_question_falls_due_still_counts():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 9), at_desk=True)
    sim.advance(t(10, 30))
    assert sim.snap.state is WORKING
    assert sim.emitted(EventName.LEFT_DESK, sim.effects) == []
    assert sim.all_of(AddBreak) == []


def test_a_blip_while_away_does_not_cancel_the_question():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 7), at_desk=True)
    sim.sig(t(10, 7, 1), at_desk=False)
    sim.advance(t(10, 10))
    assert sim.snap.state is ASKING
    assert sim.snap.away_since == t(10, 5)


def test_a_return_that_fails_after_the_question_time_asks_right_away():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 9), at_desk=True)
    sim.advance(t(10, 10, 30))
    sim.sig(t(10, 10, 30), at_desk=False)
    sim.advance(t(10, 10, 30))
    assert sim.snap.state is ASKING
    assert len(sim.emitted(EventName.LEFT_DESK)) == 1
    sim.advance(t(12, 0))
    assert sim.session().end == t(10, 5)


def test_stopping_by_hand_while_a_return_is_pending_leaves_no_timer_behind():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.act(ActionKind.STOP_NOW, t(11, 26, 30))
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {}


def test_a_return_pending_across_a_restart_counts_after_the_two_minutes():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.restore(t(11, 27))
    sim.advance(t(11, 28))
    (add,) = sim.all_of(AddBreak)
    assert add.brk.end == t(11, 26)


def test_a_return_that_fell_due_in_the_downtime_waits_for_the_first_reading():
    away = asking_since_1053()
    away.sig(t(11, 26), at_desk=True)
    away.restore(t(11, 45))
    assert away.snap.state is ASKING
    away.sig(t(11, 45), at_desk=False)
    assert away.snap.state is ASKING
    assert away.all_of(AddBreak) == []

    back = asking_since_1053()
    back.sig(t(11, 26), at_desk=True)
    back.restore(t(11, 45))
    back.sig(t(11, 45), at_desk=True)
    assert back.snap.state is WORKING
    (add,) = back.all_of(AddBreak)
    assert add.brk.end == t(11, 26)


def test_the_start_debounce_and_the_away_delay_are_unchanged():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.advance(t(8, 1, 59))
    assert sim.snap.state is IDLE
    sim.advance(t(8, 2))
    assert sim.snap.state is WORKING
    assert sim.session().start == t(8, 0)
    sim.sig(t(9, 0), at_desk=False)
    sim.advance(t(9, 4, 59))
    assert sim.snap.state is AWAY
    sim.advance(t(9, 5))
    assert sim.snap.state is ASKING


def test_an_idle_laptop_return_is_not_debounced():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)
    sim.advance(t(12, 5))
    assert sim.snap.state is ASKING
    sim.sig(t(12, 30), laptop_in_use=True)
    assert sim.snap.state is WORKING


def test_the_auto_stop_waits_for_a_pending_return_that_then_counts():
    sim = asking_since_1053()
    sim.sig(t(11, 57), at_desk=True)
    sim.advance(t(11, 58, 30))
    assert sim.snap.state is ASKING
    assert sim.all_of(CloseSession) == []
    sim.advance(t(11, 59))
    assert sim.snap.state is WORKING
    (add,) = sim.all_of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(10, 53), t(11, 57))
    assert sim.all_of(CloseSession) == []


def test_the_auto_stop_that_came_due_meanwhile_closes_at_the_departure_time():
    sim = asking_since_1053()
    sim.sig(t(11, 57), at_desk=True)
    sim.advance(t(11, 58, 30))
    sim.sig(t(11, 58, 40), at_desk=False)
    assert sim.snap.state is IDLE
    (close,) = sim.all_of(CloseSession)
    assert (close.end, close.reason) == (t(10, 53), CloseReason.AUTO)
    assert sim.all_of(AddBreak) == []


def test_a_question_that_came_due_meanwhile_keeps_its_original_time():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 9), at_desk=True)
    sim.advance(t(10, 10, 30))
    sim.sig(t(10, 10, 40), at_desk=False)
    assert sim.snap.state is ASKING
    assert sim.snap.asked_at == t(10, 10)
    assert sim.snap.timers == {TimerName.AUTO_STOP: t(11, 10)}


def test_an_auto_stop_that_fell_into_the_downtime_waits_for_the_first_reading():
    gone = asking_since_1053()
    gone.sig(t(11, 57), at_desk=True)
    gone.restore(t(12, 0))
    assert gone.snap.state is ASKING
    assert gone.all_of(CloseSession) == []
    gone.sig(t(12, 0), at_desk=False)
    (close,) = gone.all_of(CloseSession)
    assert close.end == t(10, 53)

    back = asking_since_1053()
    back.sig(t(11, 57), at_desk=True)
    back.restore(t(12, 0))
    back.sig(t(12, 0), at_desk=True)
    assert back.snap.state is WORKING
    (add,) = back.all_of(AddBreak)
    assert add.brk.end == t(11, 57)


def test_continuing_works_without_debounce_after_the_cause_cleared_once():
    sim = asking_since_1053()
    sim.act(ActionKind.CONTINUE, t(11, 0))
    sim.sig(t(11, 5), at_desk=True)
    sim.sig(t(11, 6), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 6)


def test_continuing_holds_while_the_desk_stays_empty():
    sim = asking_since_1053()
    sim.act(ActionKind.CONTINUE, t(11, 0))
    sim.advance(t(13, 0))
    assert sim.snap.state is WORKING
    assert sim.all_of(CloseSession) == []


def test_a_start_debounce_next_to_a_desk_return_is_not_affected():
    sim = asking_since_1053()
    sim.act(ActionKind.STOP_NOW, t(11, 1))
    sim.sig(t(11, 2), at_desk=True, start_ok=False)
    sim.sig(t(11, 3), start_ok=True)
    sim.advance(t(11, 4, 59))
    assert sim.snap.state is IDLE
    sim.advance(t(11, 5))
    assert sim.snap.state is WORKING
    assert sim.sessions[list(sim.sessions)[-1]].start == t(11, 3)


def test_an_idle_laptop_at_a_confirmed_return_does_not_count_as_work():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True, laptop_in_use=False)
    sim.advance(t(11, 28))
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 26)
    sim.advance(t(11, 31))
    assert sim.snap.state is ASKING
    assert sim.snap.away_since == t(11, 26)


def test_an_idle_laptop_that_is_reported_after_the_return_is_idle_from_the_return():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.sig(t(11, 27), laptop_in_use=False)
    sim.sig(t(11, 28, 30), at_desk=True)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 26)


def test_a_working_laptop_at_a_confirmed_return_keeps_working():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True, laptop_in_use=True)
    sim.advance(t(11, 28))
    assert sim.snap.state is WORKING


def test_an_unknown_laptop_reading_after_an_idle_one_is_not_idle_at_the_return():
    sim = asking_since_1053()
    sim.sig(t(11, 10), laptop_in_use=False)
    sim.sig(t(11, 20), laptop_in_use=None)
    sim.sig(t(11, 26), at_desk=True)
    sim.advance(t(11, 28))
    assert sim.snap.state is WORKING
    sim.advance(t(12, 30))
    assert sim.snap.state is WORKING


def test_one_second_of_presence_followed_by_unknown_does_not_confirm_a_return():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.sig(t(11, 26, 1), at_desk=None)
    sim.advance(t(11, 40))
    assert sim.snap.state is ASKING
    assert sim.all_of(AddBreak) == []


def test_an_idle_return_confirmed_late_by_a_reading_asks_at_once():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True, laptop_in_use=False)
    sim.sig(t(11, 40), at_desk=True)
    assert sim.snap.state is ASKING
    assert sim.snap.asked_at == t(11, 31)


def test_an_unknown_reading_does_not_close_a_session_whose_return_is_pending():
    sim = asking_since_1053()
    sim.sig(t(11, 57), at_desk=True)
    sim.sig(t(11, 58, 30), at_desk=None)
    assert sim.snap.state is ASKING
    assert sim.all_of(CloseSession) == []
    sim.sig(t(12, 0), at_desk=True)
    sim.advance(t(12, 3))
    assert sim.snap.state is WORKING
    assert sim.all_of(CloseSession) == []
    (add,) = sim.all_of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(10, 53), t(12, 0))


def test_an_empty_desk_after_an_unknown_reading_closes_the_overdue_session():
    sim = asking_since_1053()
    sim.sig(t(11, 57), at_desk=True)
    sim.sig(t(11, 58, 30), at_desk=None)
    sim.sig(t(12, 1), at_desk=False)
    assert sim.snap.state is IDLE
    (close,) = sim.all_of(CloseSession)
    assert (close.end, close.reason) == (t(10, 53), CloseReason.AUTO)
