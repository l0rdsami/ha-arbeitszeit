"""Session state machine, IMPLEMENTATION §5.3 (T1-T19), §5.4, §5.6, §5.6b.

Every expectation is a hand-calculated constant. All times are local, Mon
7 Dec 2026 unless a `day` says otherwise. Defaults: away delay 5 min,
auto-stop 60 min, start debounce 2 min, PC debounce 30 s, Einsatz
confirmation window 10 min.
"""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from custom_components.arbeitszeit.core.model import (
    AwayCause,
    BreakStatus,
    EinsatzCall,
    EinsatzPhase,
    EinsatzSnapshot,
    OfficeZoneSnapshot,
    SessionKind,
    SessionSource,
    TrackerSnapshot,
    TrackerState,
)
from custom_components.arbeitszeit.core.tracker import (
    ActionKind,
    AddBreak,
    CancelTimer,
    CloseReason,
    CloseSession,
    ConfirmEinsatz,
    DiscardSession,
    EventName,
    MarkBuerotag,
    OpenSession,
    SetBreakStatus,
    SetTimer,
    TimerName,
)

from .tracker_sim import TZ, Sim, h, t

IDLE, WORKING, AWAY, ASKING = (
    TrackerState.IDLE,
    TrackerState.WORKING,
    TrackerState.AWAY,
    TrackerState.ASKING,
)


def working_since(start=(8, 0), **levels):
    """A running detected session from `start` on."""
    sim = Sim(**levels)
    sim.sig(t(*start), start_ok=True)
    sim.advance(t(start[0], start[1] + 2))
    assert sim.snap.state is WORKING
    return sim


def asking_since(left=(10, 5), **levels):
    """Left the desk at `left`, the question was asked 5 min later."""
    sim = working_since(**levels)
    sim.sig(t(*left), at_desk=False)
    sim.advance(t(left[0], left[1] + 5))
    assert sim.snap.state is ASKING
    return sim


# --- T1-T4: starting ---------------------------------------------------------


def test_t1_start_ok_arms_the_two_minute_debounce():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(8, 2)}
    assert SetTimer(TimerName.START_DEBOUNCE, t(8, 2)) in sim.last
    assert sim.of(OpenSession) == []


def test_t1_a_second_reading_does_not_move_the_deadline():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.sig(t(8, 1), start_ok=True)
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(8, 2)}


def test_t1_blocked_while_rearm_is_required():
    sim = Sim(snapshot=TrackerSnapshot(rearm_required=True))
    sim.sig(t(8, 0), start_ok=True)
    assert sim.snap.timers == {}


def test_t1_blocked_while_an_einsatz_phase_runs():
    for phase in (EinsatzPhase.PENDING, EinsatzPhase.ACTIVE):
        sim = Sim(
            snapshot=TrackerSnapshot(einsatz=EinsatzSnapshot(phase=phase)),
            einsatz_alarm=True,  # a running call means the alarm is still on
        )
        sim.sig(t(8, 0), start_ok=True)
        assert sim.snap.timers == {}, phase


def test_t2_losing_start_ok_cancels_the_debounce():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.sig(t(8, 1), start_ok=False)
    assert sim.snap.timers == {}
    assert CancelTimer(TimerName.START_DEBOUNCE) in sim.last
    # the next try starts a fresh two minutes
    sim.sig(t(8, 3), start_ok=True)
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(8, 5)}


def test_t2_start_ok_false_clears_rearm():
    sim = Sim(snapshot=TrackerSnapshot(rearm_required=True))
    sim.sig(t(8, 0), start_ok=False)
    assert sim.snap.rearm_required is False
    sim.sig(t(8, 1), start_ok=True)
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(8, 3)}


def test_t3_session_starts_when_conditions_first_held_not_after_the_debounce():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.fire(TimerName.START_DEBOUNCE, t(8, 2))
    assert sim.snap.state is WORKING
    (opened,) = sim.of(OpenSession)
    assert (opened.kind, opened.start, opened.source) == (
        SessionKind.WORK,
        t(8, 0),
        SessionSource.DETECTED,
    )
    assert sim.snap.open_session_id == opened.session_id
    assert len(sim.emitted(EventName.STARTED)) == 1
    assert sim.snap.timers == {}


def test_t3_a_late_timer_still_back_dates_to_the_first_moment():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.fire(TimerName.START_DEBOUNCE, t(8, 3, 7))  # delivered late
    assert sim.session().start == t(8, 0)


def test_t4_manual_start_opens_a_session_at_the_given_time():
    sim = Sim()
    sim.manual_start(at=t(9, 30), start=t(9, 0))
    assert sim.snap.state is WORKING
    assert sim.session().start == t(9, 0)
    assert sim.session().source is SessionSource.MANUAL
    assert len(sim.emitted(EventName.STARTED)) == 1


def test_t4_manual_start_cancels_a_pending_auto_start():
    sim = Sim()
    sim.sig(t(9, 0), start_ok=True)
    sim.manual_start(at=t(9, 1), start=t(9, 1))
    assert sim.snap.timers == {}
    assert len(sim.sessions) == 1


def test_t4_manual_start_while_running_is_ignored_and_logged():
    sim = working_since()
    sim.manual_start(at=t(9, 0), start=t(9, 0))
    assert sim.of(OpenSession) == []
    assert len(sim.logged("ignored_action")) == 1


def test_manual_start_gets_the_same_automatic_stops():
    sim = Sim()
    sim.manual_start(at=t(9, 0), start=t(9, 0))
    sim.sig(t(9, 30), at_desk=False)
    assert sim.snap.state is AWAY
    sim.advance(t(9, 35))
    assert sim.snap.state is ASKING


# --- T5-T8: leaving the desk -------------------------------------------------


def test_t5_leaving_the_desk_starts_away_with_the_five_minute_timer():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(10, 5)
    assert sim.snap.away_cause is AwayCause.DESK
    assert sim.snap.timers == {TimerName.AWAY: t(10, 10)}


def test_t6_laptop_not_in_use_at_the_desk_starts_away_too():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)  # monitors went dark, laptop still on
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(12, 0)
    assert sim.snap.away_cause is AwayCause.IDLE
    assert sim.snap.timers == {TimerName.AWAY: t(12, 5)}


def test_t5_wins_when_desk_and_laptop_go_at_once():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False, laptop_in_use=False)
    assert sim.snap.away_cause is AwayCause.DESK


def test_unknown_signals_never_pull_a_session_away():
    sim = working_since()
    sim.sig(t(10, 0), at_desk=None, laptop_in_use=None, pc_active=None)
    assert sim.snap.state is WORKING
    assert sim.snap.timers == {}


def test_t7_back_after_4_59_means_working_again_and_no_question():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 9, 59), at_desk=True)
    assert sim.snap.state is WORKING
    assert sim.snap.timers == {}
    assert CancelTimer(TimerName.AWAY) in sim.last
    sim.advance(t(10, 30))
    assert sim.emitted(EventName.LEFT_DESK) == []
    assert not [e for e in sim.effects if isinstance(e, AddBreak)]


def test_t7_idle_cause_needs_laptop_in_use_and_desk_again():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)
    sim.sig(t(12, 2), at_desk=False)  # still away, now also left
    assert sim.snap.state is AWAY
    sim.sig(t(12, 3), at_desk=True)  # at the desk, laptop still not in use
    assert sim.snap.state is AWAY
    sim.sig(t(12, 4), laptop_in_use=True)
    assert sim.snap.state is WORKING


def test_t7_desk_cause_back_but_laptop_idle_goes_straight_to_a_new_away():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False, laptop_in_use=False)
    sim.sig(t(10, 7), at_desk=True)  # sits down, laptop not in use
    assert sim.snap.state is AWAY
    assert sim.snap.away_cause is AwayCause.IDLE
    assert sim.snap.away_since == t(10, 7)
    assert sim.snap.timers == {TimerName.AWAY: t(10, 12)}


def test_t8_exactly_five_minutes_away_asks_the_question():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.fire(TimerName.AWAY, t(10, 10))
    assert sim.snap.state is ASKING
    assert sim.snap.asked_at == t(10, 10)
    (left,) = sim.emitted(EventName.LEFT_DESK)
    assert left == {"since": t(10, 5), "cause": "desk"}
    assert sim.snap.timers == {TimerName.AUTO_STOP: t(11, 10)}


def test_a_reading_exactly_at_the_deadline_counts_as_after_it():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 10), at_desk=True)  # 5:00 on the dot
    assert sim.snap.state is WORKING
    assert len(sim.emitted(EventName.LEFT_DESK, sim.effects)) == 1
    (brk,) = sim.all_of(AddBreak)
    assert (brk.brk.start, brk.brk.end) == (t(10, 5), t(10, 10))


# --- T9-T13: the question ----------------------------------------------------


def test_t9_as_i_left_closes_at_the_time_away_began():
    sim = asking_since()
    sim.act(ActionKind.STOP_LEFT, t(10, 20))
    assert sim.snap.state is IDLE
    assert sim.snap.open_session_id is None
    assert sim.snap.rearm_required is True
    assert sim.snap.timers == {}
    (close,) = sim.of(CloseSession)
    assert (close.end, close.reason) == (t(10, 5), CloseReason.LEFT)
    (stopped,) = sim.emitted(EventName.STOPPED)
    assert stopped["end"] == t(10, 5)


def test_t10_now_closes_at_the_answer_time():
    sim = asking_since()
    sim.act(ActionKind.STOP_NOW, t(10, 20))
    assert sim.snap.state is IDLE
    assert sim.snap.rearm_required is True
    (close,) = sim.of(CloseSession)
    assert (close.end, close.reason) == (t(10, 20), CloseReason.NOW)
    assert len(sim.emitted(EventName.STOPPED)) == 1


def test_t11_continue_resumes_without_a_break():
    sim = asking_since()
    sim.act(ActionKind.CONTINUE, t(10, 20))
    assert sim.snap.state is WORKING
    assert sim.snap.timers == {}
    assert len(sim.emitted(EventName.RESUMED)) == 1
    assert sim.of(AddBreak) == []
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.worked() == h(8)  # 08:00-16:00, nothing deducted


def test_t12_back_at_the_desk_during_the_question_leaves_a_pending_break():
    sim = asking_since()
    sim.sig(t(10, 45), at_desk=True)
    assert sim.snap.state is WORKING
    assert sim.snap.timers == {}
    (add,) = sim.of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(10, 5), t(10, 45))
    assert add.brk.status is BreakStatus.PENDING
    assert add.session_id == sim.snap.open_session_id
    assert sim.snap.pending_breaks == (add.brk.id,)
    assert len(sim.emitted(EventName.RESUMED)) == 1
    (question,) = sim.emitted(EventName.BREAK_QUESTION)
    assert question == {
        "break_id": add.brk.id,
        "start": t(10, 5),
        "end": t(10, 45),
    }


def test_t12_idle_cause_return_needs_laptop_and_desk():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)
    sim.advance(t(12, 5))
    assert sim.snap.state is ASKING
    sim.sig(t(12, 30), laptop_in_use=True)
    (add,) = sim.of(AddBreak)
    assert (add.brk.start, add.brk.end) == (t(12, 0), t(12, 30))


def test_t13_no_answer_for_an_hour_stops_at_the_time_away_began():
    sim = asking_since()
    sim.fire(TimerName.AUTO_STOP, t(11, 10))
    assert sim.snap.state is IDLE
    (close,) = sim.of(CloseSession)
    assert (close.end, close.reason) == (t(10, 5), CloseReason.AUTO)
    assert len(sim.emitted(EventName.STOPPED)) == 1
    assert sim.snap.rearm_required is False


# --- T14: PC takes over ------------------------------------------------------


def test_t14_pc_active_for_30_seconds_closes_at_the_first_moment():
    sim = working_since()
    sim.sig(t(10, 0), pc_active=True)
    assert sim.snap.timers == {TimerName.PC_DEBOUNCE: t(10, 0, 30)}
    sim.fire(TimerName.PC_DEBOUNCE, t(10, 0, 30))
    assert sim.snap.state is IDLE
    (close,) = sim.of(CloseSession)
    assert (close.end, close.reason) == (t(10, 0), CloseReason.PC)
    (stopped,) = sim.emitted(EventName.STOPPED)
    assert stopped["reason"] == "pc"


def test_t14_a_short_pc_blip_does_nothing():
    sim = working_since()
    sim.sig(t(10, 0), pc_active=True)
    sim.sig(t(10, 0, 20), pc_active=False)
    assert sim.snap.timers == {}
    sim.advance(t(10, 5))
    assert sim.snap.state is WORKING


def test_pc_wakes_while_away_closes_at_the_pc_time():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 7), pc_active=True)
    sim.advance(t(10, 8))
    assert sim.snap.state is IDLE
    assert sim.session().end == t(10, 7)
    assert sim.snap.timers == {}  # the away timer is gone with the session


def test_t14_during_the_question_closes_at_the_pc_time_and_drops_the_auto_stop():
    sim = asking_since()
    sim.sig(t(10, 30), pc_active=True)
    sim.advance(t(10, 31))
    assert sim.snap.state is IDLE
    assert sim.session().end == t(10, 30)
    assert sim.snap.timers == {}


# --- T15, T16, re-arm ---------------------------------------------------------


def test_t15_stop_closes_now_and_requires_rearm():
    sim = working_since()
    sim.act(ActionKind.STOP, t(12, 0))
    assert sim.snap.state is IDLE
    assert sim.session().end == t(12, 0)
    assert sim.snap.rearm_required is True
    assert sim.of(CloseSession)[0].reason is CloseReason.MANUAL


def test_t15_manual_stop_with_an_explicit_end_time():
    sim = working_since()
    sim.manual_stop(at=t(12, 5), end=t(12, 0))
    assert sim.session().end == t(12, 0)


def test_t15_works_while_away_and_clears_the_timers():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.act(ActionKind.STOP, t(10, 6))
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {}


def test_t15_stop_without_a_session_is_ignored_and_logged():
    sim = Sim()
    sim.act(ActionKind.STOP, t(12, 0))
    assert sim.of(CloseSession) == []
    assert sim.snap.rearm_required is False
    assert len(sim.logged("ignored_action")) == 1


def test_t16_discard_drops_the_session_and_logs_a_false_positive():
    sim = working_since()
    sim.act(ActionKind.DISCARD, t(9, 0))
    assert sim.snap.state is IDLE
    assert sim.sessions == {}
    assert sim.snap.rearm_required is True
    assert len(sim.logged("false_positive")) == 1
    assert len(sim.emitted(EventName.DISCARDED)) == 1


def test_t16_discard_while_asking_also_clears_the_auto_stop():
    sim = asking_since()
    sim.act(ActionKind.DISCARD, t(10, 20))
    assert sim.sessions == {}
    assert sim.snap.timers == {}


def test_now_at_the_desk_does_not_restart_the_session():
    sim = working_since()
    sim.sig(t(10, 0), at_desk=True, start_ok=True)
    sim.act(ActionKind.STOP, t(10, 1))
    sim.sig(t(10, 2), start_ok=True)  # still sitting at the laptop
    assert sim.snap.timers == {}
    sim.advance(t(10, 30))
    assert len(sim.sessions) == 1
    # only after start_ok was false once may it start again
    sim.sig(t(11, 0), start_ok=False)
    sim.sig(t(11, 5), start_ok=True)
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(11, 7)}


def test_now_answer_at_the_desk_does_not_restart_either():
    sim = asking_since()
    sim.levels["start_ok"] = True
    sim.act(ActionKind.STOP_NOW, t(10, 20))
    sim.sig(t(10, 21), start_ok=True)
    assert sim.snap.timers == {}


# --- T18, T19: break answers -------------------------------------------------


def eight_to_four_with_break(answer=None):
    """Session 08:00-16:00 with the 10:05-10:45 break asked about."""
    sim = asking_since()
    sim.sig(t(10, 45), at_desk=True)
    (add,) = sim.of(AddBreak)
    if answer:
        sim.act(answer, t(10, 46), break_id=add.brk.id)
    return sim, add.brk.id


def test_t18_deducting_the_break_gives_seven_twenty():
    sim, _ = eight_to_four_with_break(ActionKind.BREAK_DEDUCT)
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.worked() == h(7, 20)  # 8:00 minus 0:40
    assert sim.snap.pending_breaks == ()
    assert SetBreakStatus in {type(e) for e in sim.effects}
    assert sim.emitted(EventName.BREAK_ANSWERED, sim.effects)[-1]["status"] == (
        "deducted"
    )


def test_t19_keeping_the_break_leaves_eight_hours():
    sim, _ = eight_to_four_with_break(ActionKind.BREAK_KEEP)
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.worked() == h(8)
    assert sim.session().breaks[0].status is BreakStatus.KEPT
    assert sim.snap.pending_breaks == ()


def test_an_unanswered_break_counts_as_work():
    sim, break_id = eight_to_four_with_break()
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.worked() == h(8)
    assert sim.snap.pending_breaks == (break_id,)


def test_the_answer_may_arrive_after_the_session_ended():
    sim, break_id = eight_to_four_with_break()
    sim.act(ActionKind.STOP, t(16, 0))
    sim.act(ActionKind.BREAK_DEDUCT, t(18, 0), break_id=break_id)
    assert sim.snap.state is IDLE
    assert sim.worked() == h(7, 20)


def test_a_break_answered_twice_is_ignored_the_second_time():
    sim, break_id = eight_to_four_with_break(ActionKind.BREAK_DEDUCT)
    sim.act(ActionKind.BREAK_KEEP, t(11, 0), break_id=break_id)
    assert sim.of(SetBreakStatus) == []
    assert len(sim.logged("ignored_action")) == 1
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.worked() == h(7, 20)


# --- late answers -------------------------------------------------------------


def test_stop_left_after_the_auto_stop_is_ignored_and_logged():
    sim = asking_since()
    sim.fire(TimerName.AUTO_STOP, t(11, 10))
    sim.act(ActionKind.STOP_LEFT, t(11, 30))
    assert sim.last[0].kind == "ignored_action"
    assert len(sim.last) == 1  # nothing else happens
    assert sim.session().end == t(10, 5)  # not moved, not reopened
    assert sim.snap.state is IDLE


def test_answers_that_do_not_fit_the_state_are_ignored():
    sim = working_since()
    sim.act(ActionKind.CONTINUE, t(9, 0))
    sim.act(ActionKind.STOP_NOW, t(9, 1))
    assert sim.snap.state is WORKING
    assert sim.of(CloseSession) == []


# --- the stop rules of the plan, end to end ---------------------------------


def test_monitors_off_at_the_desk_stop_left_is_the_time_of_the_drop():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)  # power fell to the baseline
    sim.advance(t(12, 5))
    (left,) = sim.emitted(EventName.LEFT_DESK)
    assert left == {"since": t(12, 0), "cause": "idle"}
    sim.act(ActionKind.STOP_LEFT, t(12, 20))
    assert sim.session().end == t(12, 0)
    assert sim.worked() == h(4)  # 08:00-12:00


def test_laptop_offline_at_the_desk_behaves_the_same():
    sim = working_since()
    sim.sig(t(12, 0), laptop_online=False, laptop_in_use=False)
    sim.advance(t(12, 5))
    sim.act(ActionKind.STOP_LEFT, t(12, 20))
    assert sim.session().end == t(12, 0)


def test_full_day_with_a_lunch_break_deducted():
    sim = working_since()
    sim.sig(t(12, 0), at_desk=False)
    sim.advance(t(12, 5))
    sim.sig(t(12, 45), at_desk=True)
    (add,) = sim.of(AddBreak)
    sim.act(ActionKind.BREAK_DEDUCT, t(12, 46), break_id=add.brk.id)
    sim.sig(t(16, 30), at_desk=False)
    sim.advance(t(16, 35))
    sim.act(ActionKind.STOP_LEFT, t(17, 0))
    # 08:00-16:30 = 8:30, minus the 0:45 lunch
    assert sim.worked() == h(7, 45)


# --- §5.4: Einsatz -----------------------------------------------------------


def test_alarm_opens_an_unconfirmed_call_and_arms_the_confirmation_window():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    assert sim.snap.einsatz.phase is EinsatzPhase.PENDING
    assert sim.snap.einsatz.alarm_at == t(19, 0)
    assert sim.snap.einsatz.was_home is True
    (opened,) = sim.of(OpenSession)
    assert (opened.kind, opened.start, opened.confirmed) == (
        SessionKind.EINSATZ,
        t(19, 0),
        False,
    )
    assert sim.snap.timers == {TimerName.EINSATZ_CONFIRM: t(19, 10)}


def test_t17_leaving_home_within_ten_minutes_confirms_and_closes_work_at_the_alarm():
    sim = working_since()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {}
    work = next(s for s in sim.sessions.values() if s.kind is SessionKind.WORK)
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert work.end == t(19, 0)
    assert call.confirmed is True
    assert call.start == t(19, 0)
    assert sim.of(CloseSession)[0].reason is CloseReason.EINSATZ
    assert len(sim.emitted(EventName.EINSATZ_STARTED)) == 1
    assert len(sim.emitted(EventName.STOPPED)) == 1
    assert sim.worked() == h(11)  # 08:00-19:00


def test_t17_also_closes_a_session_that_is_away():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 6), einsatz_alarm=True)
    sim.sig(t(10, 8), person_home=False)
    assert sim.session(0).end == t(10, 5)  # away since 10:05, alarm 10:06
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {}


def test_t17_also_closes_a_session_that_is_being_asked_about():
    sim = asking_since()  # question asked 10:10
    sim.sig(t(10, 20), einsatz_alarm=True)
    sim.sig(t(10, 23), person_home=False)
    assert sim.session(0).end == t(10, 5)  # away since 10:05, alarm 10:20
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {}


def test_staying_home_for_ten_minutes_leaves_work_alone_and_the_call_unconfirmed():
    sim = working_since()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.advance(t(19, 10))
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert sim.snap.state is WORKING
    work = next(s for s in sim.sessions.values() if s.kind is SessionKind.WORK)
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert work.end is None
    assert call.confirmed is False
    assert sim.emitted(EventName.EINSATZ_STARTED, sim.effects) == []


def test_leaving_the_desk_does_not_count_as_leaving_home():
    sim = working_since()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 2), at_desk=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.PENDING
    assert sim.snap.state is AWAY


def test_leaving_home_after_the_window_is_too_late():
    sim = working_since()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.advance(t(19, 10))
    sim.sig(t(19, 12), person_home=False)
    assert sim.snap.state is WORKING
    assert sim.session(1).confirmed is False


def test_the_alarm_going_off_ends_the_call():
    sim = working_since()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.sig(t(20, 30), einsatz_alarm=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert call.end == t(20, 30)
    assert len(sim.emitted(EventName.EINSATZ_ENDED)) == 1
    assert sim.credit() == h(0)  # 11 h worked already beat the 7 h target


def test_an_alarm_that_ends_inside_the_window_still_closes_the_call():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 6), einsatz_alarm=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    assert sim.snap.timers.get(TimerName.EINSATZ_CONFIRM) is None
    assert sim.session().end == t(19, 6)
    assert sim.session().confirmed is False


def test_auto_start_is_blocked_while_a_call_is_pending_or_active():
    sim = Sim()
    sim.sig(t(18, 0), start_ok=True)
    sim.sig(t(18, 1), einsatz_alarm=True)
    assert TimerName.START_DEBOUNCE not in sim.snap.timers
    sim.advance(t(19, 0))
    sim.sig(t(19, 1), start_ok=True)
    assert TimerName.START_DEBOUNCE not in sim.snap.timers
    sim.sig(t(20, 0), einsatz_alarm=False)  # call over, start_ok still true
    assert sim.snap.timers[TimerName.START_DEBOUNCE] == t(20, 2)


def test_a_call_while_idle_changes_no_work():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 3), person_home=False)
    assert [s.kind for s in sim.sessions.values()] == [SessionKind.EINSATZ]
    assert sim.session().confirmed is True


def test_unknown_alarm_reading_changes_nothing():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 1), einsatz_alarm=None)
    assert sim.snap.einsatz.phase is EinsatzPhase.PENDING


# --- Einsatz: restart, late confirmation, expiry ----------------------------


def active_call_after_restart():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.restore(t(19, 40), einsatz_alarm=False)  # the alarm run was lost
    return sim


def test_restart_with_the_alarm_off_keeps_the_call_and_asks():
    sim = active_call_after_restart()
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert len(sim.emitted(EventName.EINSATZ_CHECK)) == 1
    assert sim.session().end is None
    sim.sig(t(19, 41), einsatz_alarm=False)  # still off: not an end
    assert sim.session().end is None


def test_the_end_sensor_closes_the_call_after_a_restart():
    sim = active_call_after_restart()
    sim.sig(t(20, 15), einsatz_alarm=False, einsatz_end=True)
    assert sim.session().end == t(20, 15)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    assert len(sim.emitted(EventName.EINSATZ_ENDED)) == 1


def test_the_end_action_closes_the_call_after_a_restart():
    sim = active_call_after_restart()
    sim.act(ActionKind.EINSATZ_ENDED, t(20, 20))
    assert sim.session().end == t(20, 20)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE


def test_end_sensor_means_nothing_without_a_restart():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.sig(t(19, 30), einsatz_end=True)
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert sim.session().end is None


def test_restart_with_the_alarm_still_on_asks_nothing():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.restore(t(19, 40), einsatz_alarm=True)
    assert sim.emitted(EventName.EINSATZ_CHECK) == []


def call_while_away_from_home():
    """The alarm comes while nobody is home."""
    sim = Sim(person_home=False)
    sim.sig(t(14, 0), einsatz_alarm=True)
    sim.advance(t(14, 10))
    sim.sig(t(14, 50), einsatz_alarm=False)
    return sim


def test_alarm_while_away_from_home_stays_unconfirmed():
    sim = call_while_away_from_home()
    assert sim.snap.einsatz.was_home is False
    assert sim.session().confirmed is False
    assert sim.session().end == t(14, 50)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    assert [c.confirmed for c in sim.snap.calls] == [False]
    assert sim.snap.timers == {f"einsatz_expire:{sim.session().id}": t(14, 50, day=8)}


def test_late_confirmation_three_hours_later_confirms_and_touches_no_work():
    sim = working_since()
    sim.sig(t(13, 0), person_home=False)  # nobody is home when the alarm comes
    sim.sig(t(14, 0), einsatz_alarm=True)
    sim.advance(t(14, 10))
    sim.sig(t(14, 50), einsatz_alarm=False)
    work_before = sim.session(0)
    sim.act(ActionKind.CONFIRM_EINSATZ, t(17, 50), alarm_at=t(14, 1))
    assert [type(e) for e in sim.last] == [ConfirmEinsatz]
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert call.confirmed is True
    assert sim.session(0) == work_before  # the work session is untouched
    assert sim.snap.state is WORKING


def test_unconfirmed_for_24_hours_after_the_end_discards_the_call():
    sim = call_while_away_from_home()  # ended Mon 14:50
    sim.advance(t(14, 49, day=8))
    assert len(sim.sessions) == 1
    sim.advance(t(14, 50, day=8))
    assert sim.sessions == {}
    assert len(sim.all_of(DiscardSession)) == 1
    assert sim.snap.calls == ()
    assert sim.snap.timers == {}


def test_a_confirmation_that_misses_by_three_minutes_finds_no_call():
    sim = call_while_away_from_home()
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 0), alarm_at=t(14, 3))
    assert sim.of(ConfirmEinsatz) == []
    assert len(sim.logged("einsatz_no_match")) == 1
    assert sim.session().confirmed is False


def test_a_confirmation_one_minute_off_still_matches():
    sim = call_while_away_from_home()
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 0), alarm_at=t(13, 59))
    assert sim.session().confirmed is True


def test_a_confirmed_call_is_not_discarded_when_its_day_is_over():
    sim = call_while_away_from_home()
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 0), alarm_at=t(14, 0))
    sim.advance(t(14, 50, day=8))
    assert len(sim.sessions) == 1
    assert sim.session().confirmed is True
    assert sim.snap.calls == ()


def test_confirming_an_already_confirmed_call_is_a_no_op():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)  # confirmed by leaving home
    sim.sig(t(20, 0), einsatz_alarm=False)
    sim.act(ActionKind.CONFIRM_EINSATZ, t(21, 0), alarm_at=t(19, 0))
    assert sim.of(ConfirmEinsatz) == []
    assert sim.logged("einsatz_no_match") == []
    assert sim.session().confirmed is True


def test_a_still_running_unconfirmed_call_can_be_confirmed_late():
    sim = Sim(person_home=False)
    sim.sig(t(14, 0), einsatz_alarm=True)
    sim.advance(t(14, 10))
    sim.act(ActionKind.CONFIRM_EINSATZ, t(14, 20), alarm_at=t(14, 0))
    assert sim.session().confirmed is True
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


# --- §5.6 restart ------------------------------------------------------------


def test_restart_after_the_auto_stop_deadline_closes_at_the_time_away_began():
    sim = asking_since()
    sim.restore(t(12, 0))  # HA was down from 10:20, the deadline was 11:10
    assert sim.snap.state is IDLE
    (close,) = sim.of(CloseSession)
    assert (close.end, close.reason) == (t(10, 5), CloseReason.AUTO)
    assert sim.snap.timers == {}


def test_restart_replays_a_whole_chain_of_missed_timers():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)  # the away timer is due at 10:10
    sim.restore(t(12, 0))  # 10:10 asks, 11:10 auto-stops
    assert sim.session().end == t(10, 5)
    assert sim.snap.state is IDLE
    assert len(sim.emitted(EventName.LEFT_DESK, sim.effects)) == 1


def test_restart_before_a_deadline_keeps_the_timers_and_re_arms_them():
    sim = asking_since()
    sim.restore(t(10, 30))
    assert sim.snap.state is ASKING
    assert sim.snap.timers == {TimerName.AUTO_STOP: t(11, 10)}
    assert sim.last == (SetTimer(TimerName.AUTO_STOP, t(11, 10)),)


def test_restart_keeps_a_missed_start_debounce_until_the_first_reading():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.restore(t(8, 30))
    assert sim.snap.state is IDLE  # nothing opens blindly at boot
    assert sim.of(OpenSession) == []
    assert [e for e in sim.last if isinstance(e, SetTimer)] == []
    sim.sig(t(8, 31), start_ok=True)  # still true: T3 with the original start
    assert sim.snap.state is WORKING
    assert sim.session().start == t(8, 0)
    assert sim.snap.timers == {}


def test_restart_drops_a_missed_start_debounce_when_start_ok_ended_meanwhile():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.restore(t(9, 0))  # the user left at 08:01 while HA was down
    sim.sig(t(9, 1), start_ok=False)  # T2
    assert sim.snap.state is IDLE
    assert sim.sessions == {}
    assert sim.snap.timers == {}


def test_restart_resumes_the_running_session_untouched():
    sim = working_since()
    snapshot = sim.snap
    sim.restore(t(9, 0))
    assert sim.snap == snapshot
    assert sim.last == ()


# --- §5.6b: Bürotag from the office zone -------------------------------------


def test_59_minutes_in_the_office_zone_is_not_a_buerotag():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 59), in_office_zone=False)
    sim.advance(t(23, 0))
    assert sim.all_of(MarkBuerotag) == []


def test_30_plus_30_minutes_the_same_day_make_a_buerotag_at_the_60th_minute():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 30), in_office_zone=False)
    sim.sig(t(12, 0), in_office_zone=True)
    assert sim.snap.timers == {TimerName.BUERO_ZONE: t(12, 30)}
    sim.advance(t(12, 29, 59))
    assert sim.all_of(MarkBuerotag) == []
    sim.advance(t(12, 30))
    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 12, 7))]
    assert len(sim.emitted(EventName.BUEROTAG_DETECTED, sim.effects)) == 1


def test_one_hour_in_a_row_makes_a_buerotag_and_only_one():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.advance(t(9, 0))
    sim.sig(t(15, 0), in_office_zone=False)
    sim.sig(t(16, 0), in_office_zone=True)
    sim.advance(t(18, 0))
    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 12, 7))]


def test_each_day_counts_on_its_own():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 40), in_office_zone=False)
    sim.sig(t(8, 0, day=8), in_office_zone=True)
    sim.sig(t(8, 40, day=8), in_office_zone=False)
    sim.advance(t(23, 0, day=8))
    assert sim.all_of(MarkBuerotag) == []  # 40 + 40 min on two days


def test_a_stay_over_midnight_counts_per_day():
    sim = Sim()
    sim.sig(t(23, 30), in_office_zone=True)
    sim.advance(t(2, 0, day=8))  # 30 min on Monday, 60 min on Tuesday
    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 12, 8))]


def test_unknown_zone_reading_changes_nothing():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 30), in_office_zone=None)
    sim.advance(t(9, 0))
    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 12, 7))]


def test_zone_time_survives_a_restart():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 30), in_office_zone=False)
    sim.sig(t(12, 0), in_office_zone=True)
    sim.restore(t(12, 10))
    assert sim.snap.timers == {TimerName.BUERO_ZONE: t(12, 30)}
    sim.advance(t(12, 30))
    assert len(sim.all_of(MarkBuerotag)) == 1


def test_a_second_stay_after_the_buerotag_does_not_mark_the_day_again():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.advance(t(9, 0))
    sim.sig(t(9, 30), in_office_zone=False)
    sim.sig(t(10, 0), in_office_zone=True)
    sim.advance(t(12, 0))
    assert len(sim.all_of(MarkBuerotag)) == 1


# --- snapshot bookkeeping ----------------------------------------------------


def test_the_new_snapshot_fields_start_empty():
    s = TrackerSnapshot()
    assert s.pending_breaks == ()
    assert s.calls == ()
    assert s.zone == OfficeZoneSnapshot()
    assert EinsatzCall("x", t(1)).confirmed is False


# --- leftovers and odd input: they must do no harm ---------------------------


def test_an_unknown_timer_is_ignored_and_logged():
    sim = Sim()
    sim.fire("no_such_timer", t(9, 0))
    assert [type(e).__name__ for e in sim.last] == ["Log"]
    assert sim.snap == TrackerSnapshot()


def test_timers_left_over_from_an_older_state_change_nothing():
    """A snapshot saved mid-transition may hold timers that no longer fit."""
    leftovers = {
        TimerName.START_DEBOUNCE: t(9, 0),  # but a session is running
        TimerName.AWAY: t(9, 0),  # but nobody is away
        TimerName.AUTO_STOP: t(9, 0),  # but no question is open
        TimerName.EINSATZ_CONFIRM: t(9, 0),  # but there is no call
        TimerName.BUERO_ZONE: t(9, 0),  # but the person is not in the zone
        "einsatz_expire:gone": t(9, 0),  # a call nobody knows any more
        "something_else": t(9, 0),
    }
    sim = working_since()
    snapshot = sim.snap
    sim.snap = TrackerSnapshot(
        state=snapshot.state,
        open_session_id=snapshot.open_session_id,
        timers=dict(leftovers),
    )
    sim.sig(t(9, 30))
    assert sim.snap.state is WORKING
    assert sim.snap.open_session_id == snapshot.open_session_id
    assert sim.snap.timers == {}
    assert sim.of(CloseSession) == []
    assert sim.of(OpenSession) == []
    assert sim.all_of(MarkBuerotag) == []


def test_a_pc_debounce_without_a_session_does_nothing():
    sim = Sim(snapshot=TrackerSnapshot(timers={TimerName.PC_DEBOUNCE: t(9, 0)}))
    sim.sig(t(9, 1))
    assert sim.snap.state is IDLE
    assert sim.of(CloseSession) == []


def test_a_zone_timer_after_the_day_was_already_marked_changes_nothing():
    zone = OfficeZoneSnapshot(
        day=date(2026, 12, 7),
        since=t(8, 0),
        marked_day=date(2026, 12, 7),
    )
    sim = Sim(
        snapshot=TrackerSnapshot(zone=zone, timers={TimerName.BUERO_ZONE: t(9, 0)}),
        in_office_zone=True,
    )
    sim.sig(t(9, 1))
    assert sim.all_of(MarkBuerotag) == []
    assert sim.snap.timers == {}


def test_a_second_pc_reading_does_not_move_the_debounce_deadline():
    sim = working_since()
    sim.sig(t(10, 0), pc_active=True)
    sim.sig(t(10, 0, 20), pc_active=True)
    assert sim.snap.timers == {TimerName.PC_DEBOUNCE: t(10, 0, 30)}


def test_manual_stop_without_a_session_is_ignored_and_logged():
    sim = Sim()
    sim.manual_stop(at=t(12, 5), end=t(12, 0))
    assert sim.of(CloseSession) == []
    assert sim.snap.rearm_required is False
    assert len(sim.logged("ignored_action")) == 1


def test_an_einsatz_phase_without_its_call_is_cleared_when_the_alarm_ends():
    sim = Sim(
        snapshot=TrackerSnapshot(
            einsatz=EinsatzSnapshot(phase=EinsatzPhase.ACTIVE, alarm_at=t(19, 0))
        ),
    )
    sim.sig(t(20, 0), einsatz_alarm=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    assert sim.of(CloseSession) == []
    assert sim.snap.timers == {}


# --- review round: B-1, S-1, S-2, S-3 and nits ------------------------------


def test_continue_holds_even_when_unrelated_readings_arrive():
    sim = asking_since()  # left the desk 10:05, asked 10:10
    sim.act(ActionKind.CONTINUE, t(10, 20))
    for minute in (21, 22, 30, 45):
        sim.sig(t(10, minute), pc_active=False)  # nothing about the desk changed
    sim.advance(t(12, 0))
    assert sim.snap.state is WORKING
    assert (
        sim.emitted(EventName.LEFT_DESK, sim.effects).__len__() == 1
    )  # only the first
    assert sim.of(CloseSession) == []


def test_after_continue_leaving_the_desk_again_follows_the_normal_flow():
    sim = asking_since()
    sim.act(ActionKind.CONTINUE, t(10, 20))
    sim.sig(t(10, 30), pc_active=False)
    sim.sig(t(10, 40), at_desk=True)  # the cause has cleared once
    sim.sig(t(11, 0), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(11, 0)
    sim.advance(t(11, 5))
    assert sim.snap.state is ASKING


def test_continue_for_an_idle_laptop_holds_until_laptop_and_desk_are_back():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)
    sim.advance(t(12, 5))
    sim.act(ActionKind.CONTINUE, t(12, 10))
    sim.sig(t(12, 11), pc_active=False)
    assert sim.snap.state is WORKING
    sim.sig(t(12, 20), laptop_in_use=True)  # at the desk and in use: cleared
    sim.sig(t(12, 30), laptop_in_use=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(12, 30)


def test_the_continue_hold_ends_with_the_session():
    sim = asking_since()
    sim.act(ActionKind.CONTINUE, t(10, 20))
    sim.act(ActionKind.STOP, t(10, 30))
    assert sim.snap.hold_away is None


def test_leaving_home_closes_work_no_earlier_than_it_started():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.manual_start(at=t(19, 5), start=t(19, 5))
    sim.sig(t(19, 8), person_home=False)
    work = next(s for s in sim.sessions.values() if s.kind is SessionKind.WORK)
    assert work.end == t(19, 5)  # not 19:00, before it began


def test_restart_during_the_confirmation_window_does_not_end_the_call():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.restore(t(19, 3), einsatz_alarm=False)  # the alarm run died with HA
    assert len(sim.emitted(EventName.EINSATZ_CHECK)) == 1
    sim.sig(t(19, 4), einsatz_alarm=False)
    assert sim.session().end is None
    sim.sig(t(19, 5), einsatz_alarm=False, person_home=False)  # leaving confirms
    assert sim.session().confirmed is True
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


def test_restart_with_an_unknown_alarm_reading_is_not_a_startup_reading():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.restore(t(19, 40), einsatz_alarm=None)  # template sensor still unknown
    assert len(sim.emitted(EventName.EINSATZ_CHECK)) == 1
    sim.sig(t(19, 41), einsatz_alarm=None)
    sim.sig(t(19, 42), einsatz_alarm=False)  # the first known reading: startup
    assert sim.session().end is None
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


def test_the_away_deadline_counts_real_minutes_in_the_fall_back_hour():
    # Sun 25 Oct 2026: 03:00 CEST becomes 02:00 CET, so 02:xx happens twice.
    sim = Sim()
    sim.manual_start(
        at=datetime(2026, 10, 25, 1, 0, tzinfo=TZ),
        start=datetime(2026, 10, 25, 1, 0, tzinfo=TZ),
    )
    sim.sig(datetime(2026, 10, 25, 2, 58, tzinfo=TZ), at_desk=False)  # CEST
    assert sim.snap.timers == {TimerName.AWAY: datetime(2026, 10, 25, 1, 3, tzinfo=UTC)}


def test_office_zone_minutes_count_real_time_across_the_fall_back_hour():
    sim = Sim()
    sim.sig(datetime(2026, 10, 25, 2, 30, tzinfo=TZ), in_office_zone=True)  # CEST
    assert sim.snap.timers == {
        TimerName.BUERO_ZONE: datetime(2026, 10, 25, 1, 30, tzinfo=UTC)
    }
    sim.advance(datetime(2026, 10, 25, 1, 29, tzinfo=UTC))
    assert sim.all_of(MarkBuerotag) == []
    sim.advance(datetime(2026, 10, 25, 1, 30, tzinfo=UTC))  # 02:30 CET: 60 min later
    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 10, 25))]


def test_a_session_over_midnight_ended_by_the_auto_stop_splits_by_day():
    sim = Sim()
    sim.manual_start(at=t(23, 0), start=t(23, 0))
    sim.sig(t(23, 50), at_desk=False)
    sim.advance(t(23, 55))
    assert sim.snap.state is ASKING
    sim.advance(t(0, 55, day=8))  # no answer for an hour
    assert sim.snap.state is IDLE
    assert sim.session().end == t(23, 50)
    assert sim.worked(date(2026, 12, 7)) == h(0, 50)
    assert sim.worked(date(2026, 12, 8)) == h(0)


def test_the_end_action_is_refused_while_the_alarm_is_still_running():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.act(ActionKind.EINSATZ_ENDED, t(19, 30))
    assert sim.session().end is None
    assert len(sim.logged("ignored_action")) == 1


def test_a_timer_callback_before_its_deadline_is_ignored():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.fire(TimerName.AWAY, t(10, 6))
    assert sim.snap.state is AWAY
    assert sim.snap.timers == {TimerName.AWAY: t(10, 10)}
    assert len(sim.logged("ignored_timer")) == 1


def test_confirmation_matches_up_to_exactly_two_minutes():
    sim = call_while_away_from_home()  # alarm 14:00
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 0), alarm_at=t(14, 2, 1))
    assert sim.of(ConfirmEinsatz) == []
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 1), alarm_at=t(14, 2))
    assert len(sim.of(ConfirmEinsatz)) == 1


def test_leaving_home_exactly_at_the_end_of_the_window_is_too_late():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 10), person_home=False)  # the window closes at 19:10:00
    assert sim.session().confirmed is False
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


def test_a_start_debounce_callback_while_a_session_runs_opens_nothing():
    sim = working_since()
    sim.snap = TrackerSnapshot(
        state=sim.snap.state,
        open_session_id=sim.snap.open_session_id,
        timers={TimerName.START_DEBOUNCE: t(9, 0)},
    )
    sim.fire(TimerName.START_DEBOUNCE, t(9, 0))
    assert sim.of(OpenSession) == []
    assert len(sim.sessions) == 1


# --- review round 2: N-2, N-3, N-5, N-7 ----------------------------------------


def test_a_new_alarm_after_a_restart_check_ends_the_old_call_and_starts_a_new_one():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.restore(t(19, 40), einsatz_alarm=False)
    sim.sig(t(23, 0), einsatz_alarm=True)
    calls = [s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ]
    assert [(c.start, c.end) for c in calls] == [(t(19, 0), t(23, 0)), (t(23, 0), None)]
    assert sim.snap.einsatz.alarm_at == t(23, 0)
    assert sim.snap.einsatz.phase is EinsatzPhase.PENDING
    assert sim.snap.einsatz.check_pending is False
    assert len(sim.emitted(EventName.EINSATZ_ENDED)) == 1


def test_an_unknown_home_reading_at_alarm_time_is_decided_by_the_first_known_one():
    sim = Sim(person_home=None)
    sim.sig(t(19, 0), einsatz_alarm=True)
    assert sim.snap.einsatz.was_home is None
    sim.sig(t(19, 2), person_home=True)  # first known reading: they were home
    assert sim.snap.einsatz.was_home is True
    sim.sig(t(19, 4), person_home=False)  # now leaving confirms
    assert sim.session().confirmed is True
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


def test_a_first_known_reading_of_away_means_the_call_cannot_be_confirmed_by_leaving():
    sim = Sim(person_home=None)
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 2), person_home=False)
    assert sim.snap.einsatz.was_home is False
    sim.sig(t(19, 3), person_home=True)
    sim.sig(t(19, 4), person_home=False)
    assert sim.session().confirmed is False


def test_home_turning_false_in_the_alarm_tick_means_they_were_home_at_alarm():
    sim = working_since()  # the person has been home all along
    sim.sig(t(19, 0), einsatz_alarm=True, person_home=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert sim.snap.state is IDLE
    work = next(s for s in sim.sessions.values() if s.kind is SessionKind.WORK)
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert work.end == t(19, 0)
    assert call.confirmed is True


def test_discarding_a_session_drops_its_pending_breaks():
    sim, break_id = eight_to_four_with_break()
    sim.act(ActionKind.DISCARD, t(11, 0))
    assert sim.snap.pending_breaks == ()
    sim.act(ActionKind.BREAK_DEDUCT, t(12, 0), break_id=break_id)
    assert sim.of(SetBreakStatus) == []
    assert len(sim.logged("ignored_action")) == 1


def test_stopping_keeps_the_pending_breaks_of_that_session():
    sim, break_id = eight_to_four_with_break()
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.snap.pending_breaks == (break_id,)


def test_a_changed_start_debounce_does_not_shift_the_start_time():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)  # armed under the 2-minute setting
    sim.config = replace(sim.config, start_debounce=timedelta(minutes=5))
    sim.fire(TimerName.START_DEBOUNCE, t(8, 2))
    assert sim.session().start == t(8, 0)  # not 07:57


def test_a_changed_pc_debounce_does_not_shift_the_close_time():
    sim = working_since()
    sim.sig(t(10, 0), pc_active=True)  # armed under the 30-second setting
    sim.config = replace(sim.config, pc_debounce=timedelta(seconds=90))
    sim.fire(TimerName.PC_DEBOUNCE, t(10, 0, 30))
    assert sim.session().end == t(10, 0)


def test_discarding_a_later_session_keeps_the_breaks_of_an_earlier_one():
    sim, break_id = eight_to_four_with_break()
    sim.act(ActionKind.STOP, t(16, 0))
    sim.manual_start(at=t(17, 0), start=t(17, 0))
    sim.act(ActionKind.DISCARD, t(17, 30))
    assert sim.snap.pending_breaks == (break_id,)


# -- PR 10 carry-overs from the PR 8 review ----------------------------------------


def test_a_t17_close_at_the_session_start_drops_the_empty_session():
    """N-a: the T17 end is clamped to the start; that is no session at all."""
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.manual_start(t(19, 5), t(19, 5))  # started by hand after the alarm
    sim.sig(t(19, 6), person_home=False)  # leaves: the call is confirmed (T17)

    assert [s for s in sim.sessions.values() if s.kind is SessionKind.WORK] == []
    (dropped,) = sim.of(DiscardSession)
    assert dropped.reason == "zero_length"
    assert sim.all_of(CloseSession) == []
    assert sim.snap.state is IDLE
    assert sim.snap.open_session_id is None
    assert sim.emitted(EventName.STOPPED) == []
    assert len(sim.emitted(EventName.EINSATZ_STARTED)) == 1
    assert len(sim.emitted(EventName.DISCARDED)) == 1


def test_a_t17_close_after_the_start_still_closes_the_session():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.manual_start(t(19, 5), t(18, 0))
    sim.sig(t(19, 6), person_home=False)

    (work,) = [s for s in sim.sessions.values() if s.kind is SessionKind.WORK]
    assert (work.start, work.end) == (t(18, 0), t(19, 0))
    assert sim.of(DiscardSession) == []


def test_after_a_restore_another_timer_does_not_open_the_kept_start_debounce():
    """N-b: the T3 guard also holds when a different timer fires first."""
    sim = Sim()
    sim.sig(t(10, 8), start_ok=True)  # debounce due 10:10
    sim.restore(t(10, 30))
    sim.snap = replace(
        sim.snap, timers={**sim.snap.timers, TimerName.BUERO_ZONE: t(11, 0)}
    )

    sim.fire(TimerName.BUERO_ZONE, t(11, 0))

    assert sim.of(OpenSession) == []
    assert sim.snap.state is IDLE
    assert TimerName.START_DEBOUNCE in sim.snap.timers  # still waits for a reading

    sim.sig(t(11, 1), start_ok=True)  # the first reading: guard holds (T3)
    assert sim.snap.state is WORKING
    assert sim.session().start == t(10, 8)


def test_after_a_restore_another_timer_then_a_false_reading_drops_the_debounce():
    sim = Sim()
    sim.sig(t(10, 8), start_ok=True)
    sim.restore(t(10, 30))
    sim.snap = replace(
        sim.snap, timers={**sim.snap.timers, TimerName.BUERO_ZONE: t(11, 0)}
    )
    sim.fire(TimerName.BUERO_ZONE, t(11, 0))

    sim.sig(t(11, 1), start_ok=False)  # T2

    assert sim.sessions == {}
    assert sim.snap.state is IDLE
    assert TimerName.START_DEBOUNCE not in sim.snap.timers
