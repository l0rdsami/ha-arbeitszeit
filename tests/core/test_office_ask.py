from datetime import date

from custom_components.arbeitszeit.core.tracker import EventName, TimerName

from .tracker_sim import Sim, t

ASK = EventName.OFFICE_HOURS_QUESTION
MON = date(2026, 12, 7)


def asked(sim):
    return [e for e in sim.effects if type(e).__name__ == "Emit" and e.event == ASK]


def visit(sim, arrive=(8, 0), leave=(9, 30)):
    sim.sig(t(*arrive), in_office_zone=True)
    sim.sig(t(*leave), in_office_zone=False)


def test_two_hours_after_leaving_the_zone_the_question_is_due():
    sim = Sim()
    visit(sim)

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 30)}
    sim.advance(t(11, 29, 59))
    assert asked(sim) == []
    sim.advance(t(11, 30))
    assert [e.payload for e in asked(sim)] == [{"day": MON}]
    assert TimerName.OFFICE_ASK not in sim.snap.timers


def test_returning_before_the_two_hours_cancels_it_and_the_next_leaving_starts_anew():
    sim = Sim()
    visit(sim)
    sim.sig(t(10, 30), in_office_zone=True)

    assert TimerName.OFFICE_ASK not in sim.snap.timers
    sim.advance(t(12, 0))
    assert asked(sim) == []
    sim.sig(t(12, 0), in_office_zone=False)
    assert sim.snap.timers[TimerName.OFFICE_ASK] == t(14, 0)
    sim.advance(t(13, 59))
    assert asked(sim) == []
    sim.advance(t(14, 0))
    assert len(asked(sim)) == 1


def test_returning_after_it_was_asked_and_leaving_again_asks_again_two_hours_later():
    sim = Sim()
    visit(sim)
    sim.advance(t(11, 30))
    sim.sig(t(13, 0), in_office_zone=True)
    sim.sig(t(15, 0), in_office_zone=False)
    sim.advance(t(16, 59))
    assert len(asked(sim)) == 1
    sim.advance(t(17, 0))
    assert len(asked(sim)) == 2


def test_the_deadline_survives_a_restart():
    sim = Sim()
    visit(sim)
    sim.restore(t(10, 0))

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 30)}
    sim.advance(t(11, 30))
    assert len(asked(sim)) == 1


def test_a_deadline_that_fell_due_during_downtime_is_asked_at_the_start():
    sim = Sim()
    visit(sim)
    sim.restore(t(13, 0))

    assert len(asked(sim)) == 1
    assert sim.snap.timers == {}


def test_a_deadline_more_than_24_hours_old_is_dropped_silently():
    sim = Sim()
    visit(sim)
    sim.restore(t(11, 31, day=8))

    assert asked(sim) == []
    assert sim.snap.timers == {}


def test_a_deadline_just_under_24_hours_old_is_still_asked():
    sim = Sim()
    visit(sim)
    sim.restore(t(11, 29, day=8))

    assert len(asked(sim)) == 1


def test_leaving_late_in_the_evening_asks_for_the_day_of_the_visit():
    sim = Sim()
    visit(sim, (15, 0), (23, 30))
    sim.advance(t(1, 30, day=8))

    assert [e.payload for e in asked(sim)] == [{"day": MON}]


def test_without_a_zone_reading_nothing_is_armed():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=None)
    sim.sig(t(9, 0), in_office_zone=None)

    assert sim.snap.timers == {}
    assert asked(sim) == []


def test_the_zone_hour_marker_still_works_with_the_question_timer_pending():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.sig(t(8, 30), in_office_zone=False)
    sim.sig(t(12, 0), in_office_zone=True)
    sim.advance(t(12, 30))

    assert len(sim.emitted(EventName.BUEROTAG_DETECTED, sim.effects)) == 1


def test_leaving_the_zone_during_downtime_asks_two_hours_after_the_start():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.restore(t(10, 0))
    sim.sig(t(10, 5), in_office_zone=False)

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(12, 5)}
    sim.advance(t(12, 5))
    assert [e.payload for e in asked(sim)] == [{"day": MON}]


def test_still_being_in_the_zone_after_the_restart_arms_nothing():
    sim = Sim()
    sim.sig(t(8, 0), in_office_zone=True)
    sim.restore(t(10, 0))
    sim.sig(t(10, 5), in_office_zone=True)
    sim.sig(t(10, 10), in_office_zone=True)

    assert sim.snap.timers.get(TimerName.OFFICE_ASK) is None


def test_an_old_visit_that_was_already_left_is_not_armed_twice_by_a_restart():
    sim = Sim()
    visit(sim)
    sim.restore(t(10, 0))
    sim.sig(t(10, 5), in_office_zone=False)

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 30)}


def test_a_visit_ending_after_midnight_asks_for_the_day_it_began():
    sim = Sim()
    sim.sig(t(15, 0), in_office_zone=True)
    sim.sig(t(0, 20, day=8), in_office_zone=False)
    sim.advance(t(2, 20, day=8))

    assert [e.payload for e in asked(sim)] == [{"day": MON}]


def test_a_zone_that_was_unknown_overnight_still_asks_for_the_day_of_the_visit():
    sim = Sim()
    sim.sig(t(15, 0), in_office_zone=True)
    sim.sig(t(16, 0), in_office_zone=None)
    sim.sig(t(7, 0, day=8), in_office_zone=False)
    sim.advance(t(9, 0, day=8))

    assert [e.payload for e in asked(sim)] == [{"day": MON}]


def test_a_long_downtime_over_the_weekend_asks_nothing():
    sim = Sim()
    sim.sig(t(8, 0, day=4), in_office_zone=True)
    sim.restore(t(8, 0, day=7))
    sim.sig(t(8, 5, day=7), in_office_zone=False)
    sim.advance(t(12, 0, day=7))

    assert asked(sim) == []
    assert sim.snap.timers == {}


def test_a_day_that_ended_less_than_24_hours_before_the_start_is_still_asked():
    sim = Sim()
    sim.sig(t(8, 0, day=4), in_office_zone=True)
    sim.restore(t(23, 0, day=5))
    sim.sig(t(23, 5, day=5), in_office_zone=False)
    sim.advance(t(1, 5, day=6))

    assert [e.payload for e in asked(sim)] == [{"day": date(2026, 12, 4)}]


def test_a_day_that_ended_more_than_24_hours_before_the_start_is_not_asked():
    sim = Sim()
    sim.sig(t(8, 0, day=4), in_office_zone=True)
    sim.restore(t(0, 30, day=6))
    sim.sig(t(0, 35, day=6), in_office_zone=False)
    sim.advance(t(4, 0, day=6))

    assert asked(sim) == []


def test_after_the_question_was_sent_it_is_not_repeated_every_two_hours():
    sim = Sim()
    visit(sim)
    sim.advance(t(11, 30))
    sim.sig(t(12, 0), in_office_zone=False)
    sim.advance(t(20, 0))

    assert len(asked(sim)) == 1
    assert sim.snap.timers == {}
