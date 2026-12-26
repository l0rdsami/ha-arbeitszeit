from dataclasses import replace
from datetime import date

from custom_components.arbeitszeit.core.tracker import EventName, TimerName

from .tracker_sim import Sim, t

ASK = EventName.OFFICE_HOURS_QUESTION
MON = date(2026, 12, 7)
FRI = date(2026, 12, 4)


def asked(sim):
    return [e for e in sim.effects if type(e).__name__ == "Emit" and e.event == ASK]


def days(sim):
    return [e.payload["day"] for e in asked(sim)]


def work(sim, at):
    sim.sig(at, in_office_zone=True, person_home=False)


def away(sim, at):
    sim.sig(at, in_office_zone=False, person_home=False)


def home(sim, at):
    sim.sig(at, in_office_zone=False, person_home=True)


def unknown(sim, at):
    sim.sig(at, in_office_zone=None, person_home=None)


def visit(sim, arrive=(8, 0), leave=(9, 30)):
    work(sim, t(*arrive))
    away(sim, t(*leave))


def commute(sim):
    visit(sim)
    home(sim, t(10, 0))


def test_leaving_the_office_zone_alone_arms_nothing():
    sim = Sim()
    visit(sim)
    sim.advance(t(18, 0))

    assert sim.snap.timers == {}
    assert asked(sim) == []


def test_one_hour_after_getting_home_the_question_is_due():
    sim = Sim()
    commute(sim)

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 0)}
    sim.advance(t(10, 59, 59))
    assert asked(sim) == []
    sim.advance(t(11, 0))
    assert days(sim) == [MON]
    assert sim.snap.timers == {}


def test_leaving_the_zone_straight_into_home_starts_the_hour_at_once():
    sim = Sim()
    work(sim, t(8, 0))
    home(sim, t(9, 30))

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(10, 30)}


def test_staying_home_does_not_push_the_hour_back():
    sim = Sim()
    commute(sim)
    home(sim, t(10, 30))

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 0)}


def test_leaving_home_again_within_the_hour_does_not_cancel_it():
    sim = Sim()
    commute(sim)
    away(sim, t(10, 20))
    home(sim, t(10, 50))
    sim.advance(t(11, 0))

    assert days(sim) == [MON]


def test_returning_to_the_zone_cancels_and_the_next_homecoming_starts_anew():
    sim = Sim()
    commute(sim)
    work(sim, t(10, 30))

    assert TimerName.OFFICE_ASK not in sim.snap.timers
    sim.advance(t(12, 0))
    away(sim, t(12, 0))
    sim.advance(t(13, 0))
    assert asked(sim) == []
    home(sim, t(13, 30))
    sim.advance(t(14, 30))
    assert days(sim) == [MON]


def test_after_the_question_a_new_visit_and_homecoming_asks_again():
    sim = Sim()
    commute(sim)
    sim.advance(t(11, 0))
    work(sim, t(12, 0))
    home(sim, t(15, 0))
    sim.advance(t(16, 0))

    assert days(sim) == [MON, MON]


def test_getting_home_after_midnight_asks_nothing():
    sim = Sim()
    visit(sim, (15, 0), (22, 0))
    away(sim, t(23, 59))
    home(sim, t(0, 1, day=8))
    sim.advance(t(12, 0, day=8))

    assert asked(sim) == []
    assert sim.snap.timers == {}


def test_getting_home_the_next_day_without_readings_in_between_asks_nothing():
    sim = Sim()
    visit(sim)
    home(sim, t(7, 0, day=8))
    sim.advance(t(12, 0, day=8))

    assert asked(sim) == []


def test_the_missed_question_does_not_come_back_with_a_later_homecoming():
    sim = Sim()
    visit(sim)
    away(sim, t(7, 0, day=8))
    home(sim, t(8, 0, day=8))
    away(sim, t(9, 0, day=8))
    home(sim, t(10, 0, day=8))
    sim.advance(t(20, 0, day=8))

    assert asked(sim) == []


def test_an_unknown_location_decides_nothing():
    sim = Sim()
    visit(sim)
    unknown(sim, t(10, 0))
    assert sim.snap.timers == {}
    home(sim, t(11, 0))
    unknown(sim, t(11, 30))
    sim.advance(t(12, 0))

    assert days(sim) == [MON]


def test_a_visit_ending_after_midnight_asks_for_the_day_it_began():
    sim = Sim()
    work(sim, t(15, 0))
    away(sim, t(0, 20, day=8))
    home(sim, t(1, 0, day=8))
    sim.advance(t(2, 0, day=8))

    assert days(sim) == [MON]


def test_a_zone_that_was_unknown_overnight_still_asks_for_the_day_of_the_visit():
    sim = Sim()
    work(sim, t(15, 0))
    unknown(sim, t(16, 0))
    home(sim, t(7, 0, day=8))
    sim.advance(t(8, 0, day=8))

    assert days(sim) == [MON]


def test_the_hour_survives_a_restart():
    sim = Sim()
    commute(sim)
    sim.restore(t(10, 10))

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 0)}
    sim.advance(t(11, 0))
    assert days(sim) == [MON]


def test_waiting_for_the_homecoming_survives_a_restart():
    sim = Sim()
    visit(sim)
    sim.restore(t(10, 0))
    away(sim, t(10, 5))
    home(sim, t(12, 0))
    sim.advance(t(13, 0))

    assert days(sim) == [MON]


def test_a_homecoming_during_downtime_starts_the_hour_at_the_first_known_home():
    sim = Sim()
    visit(sim)
    sim.restore(t(18, 0))
    unknown(sim, t(18, 1))
    home(sim, t(18, 5))

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(19, 5)}


def test_a_start_the_next_morning_with_the_person_home_still_asks():
    sim = Sim()
    visit(sim)
    sim.restore(t(7, 0, day=8))
    home(sim, t(7, 5, day=8))
    sim.advance(t(8, 5, day=8))

    assert days(sim) == [MON]


def test_after_a_start_away_from_home_the_next_day_the_question_is_dropped():
    sim = Sim()
    visit(sim)
    sim.restore(t(7, 0, day=8))
    away(sim, t(7, 5, day=8))
    home(sim, t(9, 0, day=8))
    sim.advance(t(12, 0, day=8))

    assert asked(sim) == []


def test_leaving_the_zone_during_downtime_asks_one_hour_after_the_homecoming():
    sim = Sim()
    work(sim, t(8, 0))
    sim.restore(t(10, 0))
    away(sim, t(10, 5))

    assert sim.snap.timers == {}
    home(sim, t(11, 0))
    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(12, 0)}
    sim.advance(t(12, 0))
    assert days(sim) == [MON]


def test_still_being_in_the_zone_after_the_restart_arms_nothing():
    sim = Sim()
    work(sim, t(8, 0))
    sim.restore(t(10, 0))
    work(sim, t(10, 5))
    work(sim, t(10, 10))

    assert TimerName.OFFICE_ASK not in sim.snap.timers


def test_a_day_that_ended_less_than_24_hours_before_the_start_is_still_asked():
    sim = Sim()
    work(sim, t(8, 0, day=4))
    sim.restore(t(23, 0, day=5))
    home(sim, t(23, 5, day=5))
    sim.advance(t(0, 5, day=6))

    assert days(sim) == [FRI]


def test_a_day_that_ended_more_than_24_hours_before_the_start_is_not_asked():
    sim = Sim()
    work(sim, t(8, 0, day=4))
    sim.restore(t(0, 30, day=6))
    home(sim, t(0, 35, day=6))
    sim.advance(t(4, 0, day=6))

    assert asked(sim) == []
    assert sim.snap.timers == {}


def armed_by_the_old_version():
    sim = Sim()
    visit(sim)
    sim.snap = replace(sim.snap, timers={TimerName.OFFICE_ASK: t(11, 30)})
    return sim


def test_a_question_armed_by_the_old_version_keeps_its_time_and_comes_once():
    sim = armed_by_the_old_version()
    sim.restore(t(10, 0))
    home(sim, t(10, 30))

    assert sim.snap.timers == {TimerName.OFFICE_ASK: t(11, 30)}
    sim.advance(t(11, 30))
    home(sim, t(11, 40))
    sim.advance(t(20, 0))
    assert days(sim) == [MON]


def test_a_question_of_the_old_version_that_fell_due_while_down_is_asked_at_the_start():
    sim = armed_by_the_old_version()
    sim.restore(t(13, 0))

    assert days(sim) == [MON]
    home(sim, t(13, 5))
    sim.advance(t(20, 0))
    assert days(sim) == [MON]


def test_a_deadline_more_than_24_hours_old_is_dropped_silently():
    sim = Sim()
    commute(sim)
    sim.restore(t(11, 1, day=8))

    assert asked(sim) == []
    assert sim.snap.timers == {}


def test_a_deadline_just_under_24_hours_old_is_still_asked():
    sim = Sim()
    commute(sim)
    sim.restore(t(10, 59, day=8))

    assert days(sim) == [MON]


def test_without_a_zone_reading_nothing_is_armed():
    sim = Sim()
    unknown(sim, t(8, 0))
    unknown(sim, t(9, 0))

    assert sim.snap.timers == {}
    assert asked(sim) == []


def test_the_zone_hour_marker_still_works_after_a_homecoming():
    sim = Sim()
    work(sim, t(8, 0))
    home(sim, t(8, 30))
    work(sim, t(12, 0))
    sim.advance(t(12, 30))

    assert len(sim.emitted(EventName.BUEROTAG_DETECTED, sim.effects)) == 1
