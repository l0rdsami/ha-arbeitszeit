from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import (
    AwayCause,
    BreakStatus,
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
    sim = Sim(**levels)
    sim.sig(t(*start), start_ok=True)
    sim.advance(t(start[0], start[1] + 2))
    assert sim.snap.state is WORKING
    return sim


def asking_since(left=(10, 5), **levels):
    sim = working_since(**levels)
    sim.sig(t(*left), at_desk=False)
    sim.advance(t(left[0], left[1] + 5))
    assert sim.snap.state is ASKING
    return sim


def test_t1_start_ok_arms_the_two_minute_debounce():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(8, 2)}
    assert SetTimer(TimerName.START_DEBOUNCE, t(8, 2)) in sim.last
    assert sim.of(OpenSession) == []


def test_t2_losing_start_ok_cancels_the_debounce():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.sig(t(8, 1), start_ok=False)
    assert sim.snap.timers == {}
    assert CancelTimer(TimerName.START_DEBOUNCE) in sim.last
    sim.sig(t(8, 3), start_ok=True)
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(8, 5)}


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
    sim.fire(TimerName.START_DEBOUNCE, t(8, 3, 7))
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


def test_manual_start_gets_the_same_automatic_stops():
    sim = Sim()
    sim.manual_start(at=t(9, 0), start=t(9, 0))
    sim.sig(t(9, 30), at_desk=False)
    assert sim.snap.state is AWAY
    sim.advance(t(9, 35))
    assert sim.snap.state is ASKING


def test_t5_leaving_the_desk_starts_away_with_the_five_minute_timer():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(10, 5)
    assert sim.snap.away_cause is AwayCause.DESK
    assert sim.snap.timers == {TimerName.AWAY: t(10, 10)}


def test_t6_laptop_not_in_use_at_the_desk_starts_away_too():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)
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


def test_t7_idle_cause_needs_laptop_in_use_and_desk_again():
    sim = working_since()
    sim.sig(t(12, 0), laptop_in_use=False)
    sim.sig(t(12, 2), at_desk=False)
    assert sim.snap.state is AWAY
    sim.sig(t(12, 3), at_desk=True)
    assert sim.snap.state is AWAY
    sim.sig(t(12, 4), laptop_in_use=True)
    assert sim.snap.state is WORKING


def test_t7_desk_cause_back_but_laptop_idle_is_idle_from_the_return():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False, laptop_in_use=False)
    sim.sig(t(10, 7), at_desk=True)
    sim.advance(t(10, 9))
    sim.sig(t(10, 9, 30))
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


def test_t12_back_at_the_desk_during_the_question_leaves_a_pending_break():
    sim = asking_since()
    sim.sig(t(10, 45), at_desk=True)
    sim.advance(t(10, 47))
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


def test_t14_a_short_pc_blip_does_nothing():
    sim = working_since()
    sim.sig(t(10, 0), pc_active=True)
    sim.sig(t(10, 0, 20), pc_active=False)
    assert sim.snap.timers == {}
    sim.advance(t(10, 5))
    assert sim.snap.state is WORKING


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
    sim.sig(t(10, 2), start_ok=True)
    assert sim.snap.timers == {}
    sim.advance(t(10, 30))
    assert len(sim.sessions) == 1
    sim.sig(t(11, 0), start_ok=False)
    sim.sig(t(11, 5), start_ok=True)
    assert sim.snap.timers == {TimerName.START_DEBOUNCE: t(11, 7)}


def test_now_answer_at_the_desk_does_not_restart_either():
    sim = asking_since()
    sim.levels["start_ok"] = True
    sim.act(ActionKind.STOP_NOW, t(10, 20))
    sim.sig(t(10, 21), start_ok=True)
    assert sim.snap.timers == {}


def eight_to_four_with_break(answer=None):
    sim = asking_since()
    sim.sig(t(10, 45), at_desk=True)
    sim.advance(t(10, 47))
    (add,) = sim.of(AddBreak)
    if answer:
        sim.act(answer, t(10, 48), break_id=add.brk.id)
    return sim, add.brk.id


def second_break(sim):
    sim.sig(t(13, 0), at_desk=False)
    sim.advance(t(13, 5))
    sim.sig(t(13, 40), at_desk=True)
    sim.advance(t(13, 42))
    (add,) = sim.of(AddBreak)
    return add.brk.id


def test_the_next_detected_break_settles_the_older_unanswered_one_as_kept():
    sim, first = eight_to_four_with_break()

    second = second_break(sim)

    assert sim.snap.pending_breaks == (second,)
    assert [b.status for b in sim.session().breaks] == [
        BreakStatus.KEPT,
        BreakStatus.PENDING,
    ]
    sim.act(ActionKind.BREAK_DEDUCT, t(13, 50), break_id=first)
    assert sim.logged("ignored_action")
    assert sim.session().breaks[0].status is BreakStatus.KEPT


def test_discarding_after_a_settled_break_leaves_nothing_behind():
    sim, _first = eight_to_four_with_break()
    second_break(sim)

    sim.act(ActionKind.DISCARD, t(14, 0))

    assert sim.snap.pending_breaks == ()
    assert sim.snap.break_sessions == {}
    assert sim.sessions == {}


def test_an_explicit_answer_is_not_overwritten_by_the_next_break():
    sim, _first = eight_to_four_with_break(ActionKind.BREAK_DEDUCT)

    second_break(sim)

    assert [b.status for b in sim.session().breaks] == [
        BreakStatus.DEDUCTED,
        BreakStatus.PENDING,
    ]


def test_a_break_of_a_closed_session_is_settled_by_a_break_of_the_next_one():
    sim, _first = eight_to_four_with_break()
    sim.act(ActionKind.STOP, t(11, 0))

    sim.sig(t(11, 30), start_ok=False)
    sim.sig(t(12, 0), start_ok=True)
    sim.advance(t(12, 2))
    sim.sig(t(13, 0), at_desk=False)
    sim.advance(t(13, 5))
    sim.sig(t(13, 40), at_desk=True)
    sim.advance(t(13, 42))

    assert sim.session(0).breaks[0].status is BreakStatus.KEPT
    assert sim.session(1).breaks[0].status is BreakStatus.PENDING


def test_full_day_with_a_lunch_break_deducted():
    sim = working_since()
    sim.sig(t(12, 0), at_desk=False)
    sim.advance(t(12, 5))
    sim.sig(t(12, 45), at_desk=True)
    sim.advance(t(12, 47))
    (add,) = sim.of(AddBreak)
    sim.act(ActionKind.BREAK_DEDUCT, t(12, 48), break_id=add.brk.id)
    sim.sig(t(16, 30), at_desk=False)
    sim.advance(t(16, 35))
    sim.act(ActionKind.STOP_LEFT, t(17, 0))
    assert sim.worked() == h(7, 45)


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
    assert sim.worked() == h(11)


def test_t17_also_closes_a_session_that_is_away():
    sim = working_since()
    sim.sig(t(10, 5), at_desk=False)
    sim.sig(t(10, 6), einsatz_alarm=True)
    sim.sig(t(10, 8), person_home=False)
    assert sim.session(0).end == t(10, 5)
    assert sim.snap.state is IDLE
    assert sim.snap.timers == {}


def test_t17_also_closes_a_session_that_is_being_asked_about():
    sim = asking_since()
    sim.sig(t(10, 20), einsatz_alarm=True)
    sim.sig(t(10, 23), person_home=False)
    assert sim.session(0).end == t(10, 5)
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


def test_the_alarm_going_off_ends_the_call():
    sim = working_since()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.sig(t(20, 30), einsatz_alarm=False)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert call.end == t(20, 30)
    assert len(sim.emitted(EventName.EINSATZ_ENDED)) == 1
    assert sim.credit() == h(0)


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
    sim.sig(t(20, 0), einsatz_alarm=False)
    assert sim.snap.timers[TimerName.START_DEBOUNCE] == t(20, 2)


def test_unknown_alarm_reading_changes_nothing():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 1), einsatz_alarm=None)
    assert sim.snap.einsatz.phase is EinsatzPhase.PENDING


def active_call_after_restart():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.restore(t(19, 40), einsatz_alarm=False)
    return sim


def test_restart_with_the_alarm_off_keeps_the_call_and_asks():
    sim = active_call_after_restart()
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE
    assert len(sim.emitted(EventName.EINSATZ_CHECK)) == 1
    assert sim.session().end is None
    sim.sig(t(19, 41), einsatz_alarm=False)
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


def test_the_end_action_closes_the_call_at_the_given_moment():
    sim = active_call_after_restart()
    sim.act(ActionKind.EINSATZ_ENDED, t(20, 40), moment=t(20, 10))
    assert sim.session().end == t(20, 10)
    assert sim.snap.einsatz.phase is EinsatzPhase.NONE
    assert [e["end"] for e in sim.emitted(EventName.EINSATZ_ENDED)] == [t(20, 10)]


def test_the_end_action_does_nothing_while_the_alarm_is_really_on():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.act(ActionKind.EINSATZ_ENDED, t(19, 30), moment=t(19, 20))
    assert sim.session().end is None
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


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
    sim.sig(t(13, 0), person_home=False)
    sim.sig(t(14, 0), einsatz_alarm=True)
    sim.advance(t(14, 10))
    sim.sig(t(14, 50), einsatz_alarm=False)
    work_before = sim.session(0)
    sim.act(ActionKind.CONFIRM_EINSATZ, t(17, 50), moment=t(14, 1))
    assert [type(e) for e in sim.last] == [ConfirmEinsatz]
    call = next(s for s in sim.sessions.values() if s.kind is SessionKind.EINSATZ)
    assert call.confirmed is True
    assert sim.session(0) == work_before
    assert sim.snap.state is WORKING


def test_unconfirmed_for_24_hours_after_the_end_discards_the_call():
    sim = call_while_away_from_home()
    sim.advance(t(14, 49, day=8))
    assert len(sim.sessions) == 1
    sim.advance(t(14, 50, day=8))
    assert sim.sessions == {}
    assert len(sim.all_of(DiscardSession)) == 1
    assert sim.snap.calls == ()
    assert sim.snap.timers == {}


def test_a_confirmed_call_is_not_discarded_when_its_day_is_over():
    sim = call_while_away_from_home()
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 0), moment=t(14, 0))
    sim.advance(t(14, 50, day=8))
    assert len(sim.sessions) == 1
    assert sim.session().confirmed is True
    assert sim.snap.calls == ()


def test_a_still_running_unconfirmed_call_can_be_confirmed_late():
    sim = Sim(person_home=False)
    sim.sig(t(14, 0), einsatz_alarm=True)
    sim.advance(t(14, 10))
    sim.act(ActionKind.CONFIRM_EINSATZ, t(14, 20), moment=t(14, 0))
    assert sim.session().confirmed is True
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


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
    assert sim.snap.state is IDLE
    assert sim.of(OpenSession) == []
    assert [e for e in sim.last if isinstance(e, SetTimer)] == []
    sim.sig(t(8, 31), start_ok=True)
    assert sim.snap.state is WORKING
    assert sim.session().start == t(8, 0)
    assert sim.snap.timers == {}


def test_restart_drops_a_missed_start_debounce_when_start_ok_ended_meanwhile():
    sim = Sim()
    sim.sig(t(8, 0), start_ok=True)
    sim.restore(t(9, 0))
    sim.sig(t(9, 1), start_ok=False)
    assert sim.snap.state is IDLE
    assert sim.sessions == {}
    assert sim.snap.timers == {}


def test_restart_resumes_the_running_session_untouched():
    sim = working_since()
    snapshot = sim.snap
    sim.restore(t(9, 0))
    assert sim.snap == snapshot
    assert sim.last == ()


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


def test_an_unknown_timer_is_ignored_silently():
    sim = Sim()
    sim.fire("no_such_timer", t(9, 0))
    assert sim.last == ()
    assert sim.snap == TrackerSnapshot()


def test_timers_left_over_from_an_older_state_change_nothing():
    leftovers = {
        TimerName.START_DEBOUNCE: t(9, 0),
        TimerName.AWAY: t(9, 0),
        TimerName.AUTO_STOP: t(9, 0),
        TimerName.EINSATZ_CONFIRM: t(9, 0),
        TimerName.BUERO_ZONE: t(9, 0),
        "einsatz_expire:gone": t(9, 0),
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


def test_a_timer_callback_that_arrives_after_its_timer_already_fired_leaves_no_trace():
    sim = working_since()
    sim.sig(t(10, 0), at_desk=False)
    sim.sig(t(10, 6), at_desk=False)
    assert sim.snap.state is ASKING

    sim.fire(TimerName.AWAY, t(10, 6, 1))

    assert sim.last == ()
    assert sim.snap.state is ASKING


def deleted_call():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    (opened,) = sim.of(OpenSession)
    sim.act(ActionKind.DELETE, t(19, 10), session_id=opened.session_id)
    return sim


def test_a_deleted_call_stays_deleted_while_the_alarm_is_still_on():
    sim = deleted_call()
    sim.sig(t(19, 11), einsatz_alarm=True)
    sim.sig(t(19, 30), einsatz_alarm=True)
    assert len(sim.all_of(OpenSession)) == 1


def test_a_deleted_call_stays_deleted_across_a_restart_with_the_alarm_still_on():
    sim = deleted_call()
    sim.restore(t(19, 20), einsatz_alarm=True)
    sim.sig(t(19, 21), einsatz_alarm=True)
    assert len(sim.all_of(OpenSession)) == 1


def test_a_new_alarm_after_the_old_one_went_off_opens_a_new_call():
    sim = deleted_call()
    sim.sig(t(19, 30), einsatz_alarm=False)
    sim.sig(t(21, 0), einsatz_alarm=True)
    assert len(sim.all_of(OpenSession)) == 2


def test_a_fresh_alarm_after_deleting_a_call_that_lost_its_alarm_opens_a_new_call():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    (opened,) = sim.of(OpenSession)
    sim.restore(t(19, 20), einsatz_alarm=False)
    sim.act(ActionKind.DELETE, t(19, 21), session_id=opened.session_id)
    sim.sig(t(19, 22), einsatz_alarm=True)
    assert len(sim.all_of(OpenSession)) == 2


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


def test_continue_holds_even_when_unrelated_readings_arrive():
    sim = asking_since()
    sim.act(ActionKind.CONTINUE, t(10, 20))
    for minute in (21, 22, 30, 45):
        sim.sig(t(10, minute), pc_active=False)
    sim.advance(t(12, 0))
    assert sim.snap.state is WORKING
    assert sim.emitted(EventName.LEFT_DESK, sim.effects).__len__() == 1
    assert sim.of(CloseSession) == []


def test_after_continue_leaving_the_desk_again_follows_the_normal_flow():
    sim = asking_since()
    sim.act(ActionKind.CONTINUE, t(10, 20))
    sim.sig(t(10, 30), pc_active=False)
    sim.sig(t(10, 40), at_desk=True)
    sim.advance(t(10, 42))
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
    sim.sig(t(12, 20), laptop_in_use=True)
    sim.sig(t(12, 30), laptop_in_use=False)
    assert sim.snap.state is AWAY
    assert sim.snap.away_since == t(12, 30)


def test_the_continue_hold_ends_with_the_session():
    sim = asking_since()
    sim.act(ActionKind.CONTINUE, t(10, 20))
    sim.act(ActionKind.STOP, t(10, 30))
    assert sim.snap.hold_away is None


def test_restart_during_the_confirmation_window_does_not_end_the_call():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.restore(t(19, 3), einsatz_alarm=False)
    assert len(sim.emitted(EventName.EINSATZ_CHECK)) == 1
    sim.sig(t(19, 4), einsatz_alarm=False)
    assert sim.session().end is None
    sim.sig(t(19, 5), einsatz_alarm=False, person_home=False)
    assert sim.session().confirmed is True
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


def test_restart_with_an_unknown_alarm_reading_is_not_a_startup_reading():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    sim.restore(t(19, 40), einsatz_alarm=None)
    assert len(sim.emitted(EventName.EINSATZ_CHECK)) == 1
    sim.sig(t(19, 41), einsatz_alarm=None)
    sim.sig(t(19, 42), einsatz_alarm=False)
    assert sim.session().end is None
    assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


def test_the_away_deadline_counts_real_minutes_in_the_fall_back_hour():
    sim = Sim()
    sim.manual_start(
        at=datetime(2026, 10, 25, 1, 0, tzinfo=TZ),
        start=datetime(2026, 10, 25, 1, 0, tzinfo=TZ),
    )
    sim.sig(datetime(2026, 10, 25, 2, 58, tzinfo=TZ), at_desk=False)
    assert sim.snap.timers == {TimerName.AWAY: datetime(2026, 10, 25, 1, 3, tzinfo=UTC)}


def test_office_zone_minutes_count_real_time_across_the_fall_back_hour():
    sim = Sim()
    sim.sig(datetime(2026, 10, 25, 2, 30, tzinfo=TZ), in_office_zone=True)
    assert sim.snap.timers == {
        TimerName.BUERO_ZONE: datetime(2026, 10, 25, 1, 30, tzinfo=UTC)
    }
    sim.advance(datetime(2026, 10, 25, 1, 29, tzinfo=UTC))
    assert sim.all_of(MarkBuerotag) == []
    sim.advance(datetime(2026, 10, 25, 1, 30, tzinfo=UTC))
    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 10, 25))]


def test_a_session_over_midnight_ended_by_the_auto_stop_splits_by_day():
    sim = Sim()
    sim.manual_start(at=t(23, 0), start=t(23, 0))
    sim.sig(t(23, 50), at_desk=False)
    sim.advance(t(23, 55))
    assert sim.snap.state is ASKING
    sim.advance(t(0, 55, day=8))
    assert sim.snap.state is IDLE
    assert sim.session().end == t(23, 50)
    assert sim.worked(date(2026, 12, 7)) == h(0, 50)
    assert sim.worked(date(2026, 12, 8)) == h(0)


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
    sim.sig(t(8, 0), start_ok=True)
    sim.config = replace(sim.config, start_debounce=timedelta(minutes=5))
    sim.fire(TimerName.START_DEBOUNCE, t(8, 2))
    assert sim.session().start == t(8, 0)


def test_discarding_a_later_session_keeps_the_breaks_of_an_earlier_one():
    sim, break_id = eight_to_four_with_break()
    sim.act(ActionKind.STOP, t(16, 0))
    sim.manual_start(at=t(17, 0), start=t(17, 0))
    sim.act(ActionKind.DISCARD, t(17, 30))
    assert sim.snap.pending_breaks == (break_id,)


@pytest.mark.parametrize(
    ("alarm", "left", "end"),
    [
        (t(9, 50), t(9, 53), t(9, 11, 7)),
        (t(9, 10, 30), t(9, 12), t(9, 10, 30)),
        (t(9, 10, 7), t(9, 12), None),
        (t(9, 10), t(9, 10, 20), None),
    ],
)
def test_a_t17_close_at_the_start_of_a_manual_session_stays_clear_of_the_einsatz(
    alarm, left, end
):
    sim = Sim()
    if alarm <= t(9, 10, 7):
        sim.sig(alarm, einsatz_alarm=True)
    sim.manual_start(t(9, 10, 7), t(9, 10, 7))
    sim.sig(t(9, 10, 10), at_desk=False, desk_free_since=t(9, 0))
    if alarm > t(9, 10, 7):
        sim.sig(alarm, einsatz_alarm=True)
    sim.sig(left, person_home=False)

    work = [s for s in sim.sessions.values() if s.kind is SessionKind.WORK]
    assert len(sim.emitted(EventName.EINSATZ_STARTED, sim.effects)) == 1
    if end is None:
        assert work == []
        assert [d.reason for d in sim.all_of(DiscardSession)] == ["zero_length"]
    else:
        (kept,) = work
        assert (kept.start, kept.end) == (t(9, 10, 7), end)
        assert sim.all_of(DiscardSession) == []
        (close,) = sim.all_of(CloseSession)
        assert close.reason is CloseReason.EINSATZ


def test_a_t17_close_at_the_session_start_drops_the_empty_detected_session():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.manual_start(t(19, 5), t(19, 5))
    sim.snap = replace(sim.snap, open_session_source=SessionSource.DETECTED)
    sim.sig(t(19, 6), person_home=False)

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
    sim = Sim()
    sim.sig(t(10, 8), start_ok=True)
    sim.restore(t(10, 30))
    sim.snap = replace(
        sim.snap, timers={**sim.snap.timers, TimerName.BUERO_ZONE: t(11, 0)}
    )

    sim.fire(TimerName.BUERO_ZONE, t(11, 0))

    assert sim.of(OpenSession) == []
    assert sim.snap.state is IDLE
    assert TimerName.START_DEBOUNCE in sim.snap.timers

    sim.sig(t(11, 1), start_ok=True)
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

    sim.sig(t(11, 1), start_ok=False)

    assert sim.sessions == {}
    assert sim.snap.state is IDLE
    assert TimerName.START_DEBOUNCE not in sim.snap.timers


def run(sim, steps):
    for name, *args in steps:
        kw = args.pop() if args and isinstance(args[-1], dict) else {}
        if name == "cfg":
            sim.config = replace(sim.config, **kw)
        else:
            getattr(sim, name)(*args, **kw)
    return sim


AWAY_AT_5 = ("sig", t(10, 5), {"at_desk": False})
PC_AT_10 = ("sig", t(10, 0), {"pc_active": True})
IDLE_AT_12 = [("sig", t(12, 0), {"laptop_in_use": False}), ("advance", t(12, 5))]


@pytest.mark.parametrize(
    ("start", "steps", "end", "reason", "rearm"),
    [
        (
            asking_since,
            [("act", ActionKind.STOP_LEFT, t(10, 20))],
            t(10, 5),
            CloseReason.LEFT,
            True,
        ),
        (
            asking_since,
            [("act", ActionKind.STOP_NOW, t(10, 20))],
            t(10, 20),
            CloseReason.NOW,
            True,
        ),
        (
            asking_since,
            [("fire", TimerName.AUTO_STOP, t(11, 10))],
            t(10, 5),
            CloseReason.AUTO,
            False,
        ),
        (asking_since, [("restore", t(12, 0))], t(10, 5), CloseReason.AUTO, False),
        (
            working_since,
            [AWAY_AT_5, ("restore", t(12, 0))],
            t(10, 5),
            CloseReason.AUTO,
            False,
        ),
        (
            working_since,
            [PC_AT_10, ("fire", TimerName.PC_DEBOUNCE, t(10, 0, 30))],
            t(10, 0),
            CloseReason.PC,
            False,
        ),
        (
            working_since,
            [
                PC_AT_10,
                ("cfg", {"pc_debounce": timedelta(seconds=90)}),
                ("fire", TimerName.PC_DEBOUNCE, t(10, 0, 30)),
            ],
            t(10, 0),
            CloseReason.PC,
            False,
        ),
        (
            working_since,
            [AWAY_AT_5, ("sig", t(10, 7), {"pc_active": True}), ("advance", t(10, 8))],
            t(10, 7),
            CloseReason.PC,
            False,
        ),
        (
            asking_since,
            [("sig", t(10, 30), {"pc_active": True}), ("advance", t(10, 31))],
            t(10, 30),
            CloseReason.PC,
            False,
        ),
        (
            working_since,
            [("act", ActionKind.STOP, t(12, 0))],
            t(12, 0),
            CloseReason.MANUAL,
            True,
        ),
        (
            working_since,
            [("manual_stop", t(12, 5), t(12, 0))],
            t(12, 0),
            CloseReason.MANUAL,
            True,
        ),
        (
            working_since,
            [AWAY_AT_5, ("act", ActionKind.STOP, t(10, 6))],
            t(10, 6),
            CloseReason.MANUAL,
            True,
        ),
        (
            working_since,
            [*IDLE_AT_12, ("act", ActionKind.STOP_LEFT, t(12, 20))],
            t(12, 0),
            CloseReason.LEFT,
            True,
        ),
        (
            working_since,
            [
                ("sig", t(12, 0), {"laptop_online": False, "laptop_in_use": False}),
                ("advance", t(12, 5)),
                ("act", ActionKind.STOP_LEFT, t(12, 20)),
            ],
            t(12, 0),
            CloseReason.LEFT,
            True,
        ),
    ],
)
def test_each_way_out_closes_the_session_at_its_time(start, steps, end, reason, rearm):
    sim = run(start(), steps)

    assert sim.snap.state is IDLE
    assert sim.snap.open_session_id is None
    assert sim.snap.timers == {}
    assert sim.session().end == end
    (close,) = sim.all_of(CloseSession)
    assert close.reason is reason
    assert sim.snap.rearm_required is rearm
    assert len(sim.emitted(EventName.STOPPED, sim.effects)) == 1


@pytest.mark.parametrize(
    ("start", "steps", "breaks", "questions"),
    [
        (
            working_since,
            [
                AWAY_AT_5,
                ("sig", t(10, 9, 59), {"at_desk": True}),
                ("advance", t(10, 30)),
            ],
            [],
            0,
        ),
        (
            working_since,
            [AWAY_AT_5, ("sig", t(10, 10), {"at_desk": True}), ("advance", t(10, 12))],
            [(t(10, 5), t(10, 10))],
            1,
        ),
        (
            working_since,
            [*IDLE_AT_12, ("sig", t(12, 30), {"laptop_in_use": True})],
            [(t(12, 0), t(12, 30))],
            1,
        ),
        (asking_since, [("act", ActionKind.CONTINUE, t(10, 20))], [], 1),
    ],
)
def test_coming_back_keeps_the_session_and_books_a_break_only_after_the_question(
    start, steps, breaks, questions
):
    sim = run(start(), steps)

    assert sim.snap.state is WORKING
    assert sim.snap.timers == {}
    assert [(b.brk.start, b.brk.end) for b in sim.all_of(AddBreak)] == breaks
    assert len(sim.emitted(EventName.LEFT_DESK, sim.effects)) == questions
    sim.act(ActionKind.STOP, t(16, 0))
    assert sim.worked() == h(8)


def answered_twice():
    sim, break_id = eight_to_four_with_break(ActionKind.BREAK_DEDUCT)
    return sim, ("act", ActionKind.BREAK_KEEP, t(11, 0), {"break_id": break_id})


def auto_stopped():
    sim = asking_since()
    sim.fire(TimerName.AUTO_STOP, t(11, 10))
    return sim, ("act", ActionKind.STOP_LEFT, t(11, 30))


def call_running():
    sim = Sim()
    sim.sig(t(19, 0), einsatz_alarm=True)
    sim.sig(t(19, 4), person_home=False)
    return sim, ("act", ActionKind.EINSATZ_ENDED, t(19, 30))


@pytest.mark.parametrize(
    "make",
    [
        lambda: (working_since(), ("manual_start", t(9, 0), t(9, 0))),
        lambda: (working_since(), ("act", ActionKind.CONTINUE, t(9, 0))),
        lambda: (working_since(), ("act", ActionKind.STOP_NOW, t(9, 1))),
        lambda: (Sim(), ("act", ActionKind.STOP, t(12, 0))),
        lambda: (Sim(), ("manual_stop", t(12, 5), t(12, 0))),
        answered_twice,
        auto_stopped,
        call_running,
    ],
)
def test_an_action_that_does_not_fit_the_state_is_ignored_and_logged(make):
    sim, step = make()
    snapshot, sessions = sim.snap, dict(sim.sessions)

    run(sim, [step])

    assert [type(e).__name__ for e in sim.last] == ["Log"]
    assert sim.last[0].kind == "ignored_action"
    assert (sim.snap, sim.sessions) == (snapshot, sessions)


@pytest.mark.parametrize(
    ("answer", "at", "worked", "status"),
    [
        (ActionKind.BREAK_DEDUCT, t(10, 48), h(7, 20), BreakStatus.DEDUCTED),
        (ActionKind.BREAK_KEEP, t(10, 48), h(8), BreakStatus.KEPT),
        (ActionKind.BREAK_DEDUCT, t(18, 0), h(7, 20), BreakStatus.DEDUCTED),
        (None, None, h(8), BreakStatus.PENDING),
    ],
)
def test_the_break_answer_decides_the_worked_time_even_after_the_stop(
    answer, at, worked, status
):
    sim, break_id = eight_to_four_with_break()
    if answer and at < t(16, 0):
        sim.act(answer, at, break_id=break_id)
    sim.act(ActionKind.STOP, t(16, 0))
    if answer and at > t(16, 0):
        sim.act(answer, at, break_id=break_id)

    assert sim.snap.state is IDLE
    assert sim.worked() == worked
    assert sim.session().breaks[0].status is status
    assert sim.snap.pending_breaks == ((break_id,) if answer is None else ())
    if answer:
        (answered,) = sim.emitted(EventName.BREAK_ANSWERED, sim.effects)
        assert answered["status"] == status.value


@pytest.mark.parametrize(
    ("steps", "until", "days"),
    [
        (
            [
                ("sig", t(8, 0), {"in_office_zone": True}),
                ("sig", t(8, 59), {"in_office_zone": False}),
            ],
            t(23, 0),
            [],
        ),
        (
            [
                ("sig", t(8, 0), {"in_office_zone": True}),
                ("advance", t(9, 0)),
                ("sig", t(9, 30), {"in_office_zone": False}),
                ("sig", t(10, 0), {"in_office_zone": True}),
            ],
            t(18, 0),
            [7],
        ),
        (
            [
                ("sig", t(8, 0), {"in_office_zone": True}),
                ("sig", t(8, 40), {"in_office_zone": False}),
                ("sig", t(8, 0, day=8), {"in_office_zone": True}),
                ("sig", t(8, 40, day=8), {"in_office_zone": False}),
            ],
            t(23, 0, day=8),
            [],
        ),
        ([("sig", t(23, 30), {"in_office_zone": True})], t(2, 0, day=8), [8]),
        (
            [
                ("sig", t(8, 0), {"in_office_zone": True}),
                ("sig", t(8, 30), {"in_office_zone": None}),
            ],
            t(9, 0),
            [7],
        ),
        (
            [
                ("sig", t(8, 0), {"in_office_zone": True}),
                ("sig", t(8, 30), {"in_office_zone": False}),
                ("sig", t(12, 0), {"in_office_zone": True}),
                ("restore", t(12, 10)),
                ("sig", t(12, 11), {"in_office_zone": True}),
            ],
            t(12, 45),
            [7],
        ),
    ],
)
def test_an_hour_in_the_office_zone_marks_that_day_once(steps, until, days):
    sim = run(Sim(), [*steps, ("advance", until)])

    assert sim.all_of(MarkBuerotag) == [MarkBuerotag(date(2026, 12, d)) for d in days]


def zone_after_restart(*readings):
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 20), in_office_zone=True)
    sim.restore(t(12, 0))
    for moment, level in readings:
        sim.sig(moment, in_office_zone=level)
    return sim


def test_downtime_before_an_exit_seen_after_the_restart_is_not_zone_time():
    sim = zone_after_restart((t(12, 1), False))
    sim.advance(t(23, 0))

    assert sim.all_of(MarkBuerotag) == []


def test_downtime_is_not_credited_when_the_zone_is_entered_again():
    sim = zone_after_restart((t(12, 1), True))

    assert sim.snap.timers == {TimerName.BUERO_ZONE: t(12, 41)}


def test_downtime_across_midnight_credits_nothing_to_the_new_day():
    sim = Sim()
    sim.sig(t(23, 0), in_office_zone=True)
    sim.sig(t(23, 30), in_office_zone=True)
    sim.restore(t(1, 0, day=8))
    sim.sig(t(1, 1, day=8), in_office_zone=True)

    assert sim.snap.timers == {TimerName.BUERO_ZONE: t(2, 1, day=8)}


def test_a_zone_visit_stored_by_an_older_version_does_not_credit_the_downtime():
    snapshot = TrackerSnapshot(
        zone=OfficeZoneSnapshot(day=date(2026, 12, 7), since=t(8, 0))
    )
    sim = Sim(snapshot=snapshot)
    sim.restore(t(12, 0))
    sim.sig(t(12, 1), in_office_zone=True)

    assert sim.snap.timers == {TimerName.BUERO_ZONE: t(13, 1)}


def test_without_a_location_after_the_restart_no_day_is_awarded():
    sim = zone_after_restart()
    sim.sig(t(12, 1), in_office_zone=None)
    sim.advance(t(18, 0))

    assert sim.all_of(MarkBuerotag) == []


@pytest.mark.parametrize(
    ("levels", "steps", "confirmed"),
    [
        (
            {},
            [
                ("sig", t(18, 0)),
                ("sig", t(19, 0), {"einsatz_alarm": True, "person_home": False}),
            ],
            True,
        ),
        (
            {"person_home": None},
            [
                ("sig", t(19, 0), {"einsatz_alarm": True}),
                ("sig", t(19, 2), {"person_home": True}),
                ("sig", t(19, 4), {"person_home": False}),
            ],
            True,
        ),
        (
            {"person_home": None},
            [
                ("sig", t(19, 0), {"einsatz_alarm": True}),
                ("sig", t(19, 2), {"person_home": False}),
                ("sig", t(19, 3), {"person_home": True}),
                ("sig", t(19, 4), {"person_home": False}),
            ],
            False,
        ),
        (
            {},
            [
                ("sig", t(19, 0), {"einsatz_alarm": True}),
                ("sig", t(19, 10), {"person_home": False}),
            ],
            False,
        ),
        (
            {},
            [
                ("sig", t(19, 0), {"einsatz_alarm": True}),
                ("advance", t(19, 10)),
                ("sig", t(19, 12), {"person_home": False}),
            ],
            False,
        ),
    ],
)
def test_a_call_is_confirmed_by_leaving_home_within_ten_minutes_of_the_alarm(
    levels, steps, confirmed
):
    sim = run(Sim(**levels), steps)

    assert [(s.kind, s.confirmed) for s in sim.sessions.values()] == [
        (SessionKind.EINSATZ, confirmed)
    ]
    if confirmed:
        assert sim.snap.einsatz.phase is EinsatzPhase.ACTIVE


@pytest.mark.parametrize(
    ("alarm_at", "matches"),
    [
        (t(14, 0), True),
        (t(13, 59), True),
        (t(14, 2), True),
        (t(14, 2, 1), False),
        (t(14, 3), False),
    ],
)
def test_a_confirmation_matches_a_call_up_to_two_minutes_off(alarm_at, matches):
    sim = call_while_away_from_home()

    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 0), moment=alarm_at)

    assert sim.session().confirmed is matches
    assert len(sim.of(ConfirmEinsatz)) == int(matches)
    assert len(sim.logged("einsatz_no_match")) == int(not matches)
    sim.act(ActionKind.CONFIRM_EINSATZ, t(18, 1), moment=alarm_at)
    assert sim.of(ConfirmEinsatz) == []


@pytest.mark.parametrize(
    "snapshot",
    [
        TrackerSnapshot(rearm_required=True),
        TrackerSnapshot(einsatz=EinsatzSnapshot(phase=EinsatzPhase.PENDING)),
        TrackerSnapshot(einsatz=EinsatzSnapshot(phase=EinsatzPhase.ACTIVE)),
    ],
)
def test_t1_no_auto_start_while_rearm_is_required_or_a_call_runs(snapshot):
    sim = Sim(
        snapshot=snapshot, einsatz_alarm=snapshot.einsatz.phase is not EinsatzPhase.NONE
    )
    sim.sig(t(8, 0), start_ok=True)
    assert sim.snap.timers == {}
