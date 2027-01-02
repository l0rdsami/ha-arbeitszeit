from datetime import timedelta

import pytest

from custom_components.arbeitszeit.core.model import AwayCause
from custom_components.arbeitszeit.core.tracker import (
    AddBreak,
    CloseReason,
    CloseSession,
    EventName,
    SetTimer,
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
    sim.sig(t(11, 3), at_desk=True)
    sim.advance(t(11, 5))
    sim.sig(t(11, 6), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 6)


def test_continuing_holds_while_the_desk_stays_empty():
    sim = asking_since_1053()
    sim.act(ActionKind.CONTINUE, t(11, 0))
    sim.advance(t(13, 0))
    assert sim.snap.state is WORKING
    assert sim.all_of(CloseSession) == []


def continued():
    sim = asking_since_1053()
    sim.act(ActionKind.CONTINUE, t(11, 0))
    return sim


def assert_held(sim):
    assert sim.snap.state is WORKING
    assert sim.snap.hold_away is AwayCause.DESK
    assert sim.snap.away_since is None
    assert len(sim.emitted(EventName.LEFT_DESK, sim.effects)) == 1


def test_walking_past_during_the_hold_asks_nothing_again():
    sim = continued()
    for minute in (5, 20, 40):
        sim.sig(t(11, minute), at_desk=True)
        sim.sig(t(11, minute, 1), at_desk=False)
        sim.advance(t(11, minute + 10))
    assert_held(sim)
    assert sim.snap.timers == {}


def test_the_hold_needs_two_unbroken_minutes_at_the_desk():
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    sim.advance(t(11, 6, 59))
    assert_held(sim)
    sim.advance(t(11, 7))
    assert sim.snap.hold_away is None
    assert sim.snap.timers == {}
    assert sim.all_of(AddBreak) == []


def test_leaving_after_a_real_return_asks_from_the_new_departure():
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    assert sim.snap.hold_away is AwayCause.DESK
    sim.advance(t(11, 7))
    sim.sig(t(11, 30), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 30)
    sim.advance(t(11, 35))
    assert sim.snap.state is ASKING
    assert sim.emitted(EventName.LEFT_DESK)[0]["since"] == t(11, 30)


def test_a_reading_after_two_minutes_ends_the_hold_without_the_timer():
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    sim.sig(t(11, 6), at_desk=True)
    assert_held(sim)
    sim.sig(t(11, 7), at_desk=True)
    assert sim.snap.hold_away is None
    assert sim.snap.timers == {}


def test_time_at_the_desk_before_continuing_counts():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.act(ActionKind.CONTINUE, t(11, 27))
    assert_held(sim)
    assert sim.snap.timers == {TimerName.DESK_RETURN: t(11, 28)}
    sim.advance(t(11, 28))
    assert sim.snap.hold_away is None
    sim.sig(t(11, 30), at_desk=False)
    assert sim.snap.away_since == t(11, 30)


def test_leaving_right_after_continuing_at_the_desk_asks_nothing():
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True)
    sim.act(ActionKind.CONTINUE, t(11, 26, 30))
    assert sim.snap.timers == {TimerName.DESK_RETURN: t(11, 28)}
    sim.sig(t(11, 27), at_desk=False)
    sim.advance(t(12, 0))
    assert_held(sim)
    assert sim.snap.timers == {}


def test_an_unknown_reading_neither_ends_the_hold_nor_counts_as_leaving():
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    sim.sig(t(11, 6), at_desk=None)
    sim.advance(t(11, 20))
    assert_held(sim)
    assert sim.snap.timers == {}
    sim.sig(t(11, 21), at_desk=True)
    sim.advance(t(11, 22, 59))
    assert_held(sim)
    sim.advance(t(11, 23))
    assert sim.snap.hold_away is None


@pytest.mark.parametrize("cause", [ActionKind.STOP, ActionKind.DISCARD])
def test_ending_the_session_drops_a_return_pending_in_the_hold(cause):
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    assert sim.snap.timers == {TimerName.DESK_RETURN: t(11, 7)}
    sim.act(cause, t(11, 6))
    assert sim.snap.hold_away is None
    assert sim.snap.timers == {}


def test_a_restart_in_a_hold_without_a_return_keeps_it():
    sim = continued()
    sim.restore(t(11, 10))
    sim.sig(t(11, 11), at_desk=True)
    sim.sig(t(11, 11, 1), at_desk=False)
    sim.advance(t(12, 0))
    assert_held(sim)


def test_a_restart_during_the_return_keeps_its_first_moment():
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    sim.restore(t(11, 6))
    assert SetTimer(TimerName.DESK_RETURN, t(11, 7)) in sim.last
    assert_held(sim)
    sim.advance(t(11, 7))
    assert sim.snap.hold_away is None


def test_a_return_that_fell_due_during_a_restart_waits_for_a_reading():
    sim = continued()
    sim.sig(t(11, 5), at_desk=True)
    sim.restore(t(11, 10))
    assert sim.of(SetTimer) == []
    assert_held(sim)
    sim.sig(t(11, 10), at_desk=True)
    assert sim.snap.hold_away is None


def back_at_the_desk_in_the_hold(**levels):
    sim = continued()
    sim.sig(t(11, 5), at_desk=True, **levels)
    return sim


def assert_a_late_callback_changes_nothing(sim, moment):
    snapshot = sim.snap
    sim.fire(TimerName.DESK_RETURN, moment)
    assert sim.last == ()
    assert sim.snap == snapshot


@pytest.mark.parametrize("moment", [t(11, 7), t(11, 7, 1)])
def test_a_departure_processed_before_the_due_callback_is_a_new_away(moment):
    sim = back_at_the_desk_in_the_hold()
    sim.sig(moment, at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.hold_away is None
    assert sim.snap.away_since == moment
    assert sim.snap.timers == {TimerName.AWAY: moment + timedelta(minutes=5)}
    assert_a_late_callback_changes_nothing(sim, moment)


def test_an_unknown_reading_after_the_deadline_ends_the_hold():
    sim = back_at_the_desk_in_the_hold()
    sim.sig(t(11, 7, 1), at_desk=None)
    assert sim.snap.state is WORKING
    assert sim.snap.hold_away is None
    assert sim.snap.timers == {}
    assert_a_late_callback_changes_nothing(sim, t(11, 7, 1))
    sim.sig(t(11, 40), at_desk=False)
    assert sim.snap.away_since == t(11, 40)


@pytest.mark.parametrize("reading", [False, None])
def test_a_reading_just_before_the_deadline_keeps_the_hold(reading):
    sim = back_at_the_desk_in_the_hold()
    sim.sig(t(11, 6, 59), at_desk=reading)
    sim.advance(t(12, 0))
    assert_held(sim)
    assert sim.snap.timers == {}


@pytest.mark.parametrize(
    ("reading", "state", "since"),
    [(False, AWAY, t(18, 0)), (None, WORKING, None)],
)
def test_the_first_reading_after_a_restart_past_the_deadline_ends_the_hold(
    reading, state, since
):
    sim = back_at_the_desk_in_the_hold()
    sim.restore(t(18, 0))
    sim.sig(t(18, 0), at_desk=reading)
    assert sim.snap.hold_away is None
    assert (sim.snap.state, sim.snap.away_since) == (state, since)


def test_a_laptop_that_goes_idle_with_the_late_departure_does_not_back_date_it():
    sim = back_at_the_desk_in_the_hold()
    sim.sig(t(18, 0), at_desk=False, laptop_in_use=False)
    assert sim.snap.away_since == t(18, 0)
    assert sim.snap.away_cause is AwayCause.DESK


@pytest.mark.parametrize("tap", [t(11, 26, 10), t(11, 27, 59)])
def test_a_laptop_idle_at_a_return_out_of_the_hold_is_idle_from_the_deadline(tap):
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True, laptop_in_use=False)
    sim.act(ActionKind.CONTINUE, tap)
    sim.advance(t(11, 28))
    assert sim.snap.hold_away is None
    assert sim.snap.state is AWAY
    assert sim.snap.away_cause is AwayCause.IDLE
    assert sim.snap.away_since == t(11, 28)
    sim.advance(t(11, 33))
    assert sim.snap.state is ASKING


def test_a_late_reading_after_an_idle_return_also_counts_from_the_deadline():
    sim = back_at_the_desk_in_the_hold(laptop_in_use=False)
    sim.sig(t(11, 9), at_desk=False)
    assert sim.snap.away_cause is AwayCause.IDLE
    assert sim.snap.away_since == t(11, 7)


def back_before_the_tap(tap, in_use):
    sim = asking_since_1053()
    sim.sig(t(11, 26), at_desk=True, laptop_in_use=in_use)
    sim.act(ActionKind.CONTINUE, tap)
    return sim


@pytest.mark.parametrize("in_use", [True, False])
def test_a_tap_just_before_the_return_is_due_keeps_the_hold(in_use):
    sim = back_before_the_tap(t(11, 27, 59), in_use)
    assert sim.snap.hold_away is AwayCause.DESK
    assert sim.snap.timers == {TimerName.DESK_RETURN: t(11, 28)}


@pytest.mark.parametrize("tap", [t(11, 28), t(13, 0)])
def test_a_tap_after_the_due_return_counts_it_with_an_active_laptop(tap):
    sim = back_before_the_tap(tap, True)
    assert sim.snap.state is WORKING
    assert sim.snap.hold_away is None
    assert sim.snap.timers == {}
    assert_a_late_callback_changes_nothing(sim, tap)


@pytest.mark.parametrize(
    ("tap", "asked"), [(t(11, 28), t(11, 33)), (t(13, 0), t(13, 5))]
)
def test_a_tap_after_the_due_return_is_idle_from_the_tap(tap, asked):
    sim = back_before_the_tap(tap, False)
    assert sim.snap.state is AWAY
    assert sim.snap.hold_away is None
    assert sim.snap.away_cause is AwayCause.IDLE
    assert sim.snap.away_since == tap
    assert sim.snap.timers == {TimerName.AWAY: asked}
    assert_a_late_callback_changes_nothing(sim, tap)
    sim.advance(t(15, 0))
    assert sim.session().end == tap


def idle_at_the_return():
    return back_at_the_desk_in_the_hold(laptop_in_use=False)


def assert_asked_since_11_07(sim):
    (left,) = sim.emitted(EventName.LEFT_DESK)
    assert left["since"] == t(11, 7)
    assert sim.of(CloseSession) == []
    assert sim.session().end is None


def test_a_late_callback_asks_instead_of_closing():
    sim = idle_at_the_return()
    sim.fire(TimerName.DESK_RETURN, t(13, 0))
    assert_asked_since_11_07(sim)
    assert sim.snap.state is ASKING
    assert sim.snap.asked_at == t(13, 0)
    assert sim.snap.timers == {TimerName.AUTO_STOP: t(14, 0)}
    sim.sig(t(13, 0, 30), laptop_in_use=True)
    (add,) = sim.all_of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(11, 7), t(13, 0, 30))
    assert sim.snap.state is WORKING


def test_an_unanswered_late_question_stops_after_the_full_window():
    sim = idle_at_the_return()
    sim.fire(TimerName.DESK_RETURN, t(13, 0))
    sim.advance(t(13, 59, 59))
    assert sim.session().end is None
    sim.advance(t(14, 0))
    assert sim.session().end == t(11, 7)


def test_a_late_reading_from_an_active_laptop_is_a_return_from_the_question():
    sim = idle_at_the_return()
    sim.sig(t(13, 0), laptop_in_use=True)
    assert_asked_since_11_07(sim)
    assert sim.snap.state is WORKING
    (add,) = sim.all_of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(11, 7), t(13, 0))
    assert_a_late_callback_changes_nothing(sim, t(13, 0))


@pytest.mark.parametrize(
    ("at_desk", "state"), [(True, WORKING), (None, ASKING), (False, ASKING)]
)
def test_the_first_reading_after_a_restart_asks_instead_of_closing(at_desk, state):
    sim = idle_at_the_return()
    sim.restore(t(18, 0))
    sim.sig(t(18, 0), at_desk=at_desk, laptop_in_use=at_desk)
    assert_asked_since_11_07(sim)
    assert sim.snap.state is state
    breaks = [(t(11, 7), t(18, 0))] if state is WORKING else []
    assert [(b.brk.start, b.brk.end) for b in sim.all_of(AddBreak)] == breaks


def test_a_slightly_late_callback_keeps_the_away_deadline():
    sim = idle_at_the_return()
    sim.fire(TimerName.DESK_RETURN, t(11, 9))
    assert sim.snap.timers == {TimerName.AWAY: t(11, 12)}


def test_a_stall_after_the_hold_ended_keeps_the_original_deadlines():
    sim = idle_at_the_return()
    sim.fire(TimerName.DESK_RETURN, t(11, 9))
    sim.fire(TimerName.AWAY, t(13, 0))
    assert sim.session().end == t(11, 7)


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


def test_an_absence_never_starts_before_the_tap_of_a_backdated_start():
    sim = Sim(laptop_in_use=True)
    sim.sig(t(9, 59, 30), at_desk=True, desk_due=t(10, 0, 30))
    sim.manual_start(t(10), t(9))
    sim.sig(t(10, 0, 30), at_desk=False, desk_due=None, desk_free_since=t(9, 59, 30))
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(10)
