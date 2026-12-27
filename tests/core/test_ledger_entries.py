from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import AbsenceKind, BalanceBase, Booking

from .test_ledger import (
    MON,
    SAT_NOON,
    TZ,
    WED,
    absence,
    einsatz,
    ledger,
    work,
)
from .tracker_sim import h

FRI_WEEK = [date(2026, 12, d) for d in (7, 8, 10, 11)]
NEXT_MON = date(2026, 12, 14)
THIS_MON = date(2026, 12, 21)
MONDAY_NOON = datetime(2026, 12, 21, 12, 0, tzinfo=TZ)


def booked(monday, hours):
    return Booking(monday, hours * 60)


def test_a_gleittag_adds_nothing_to_the_week_target_but_its_work_counts():
    led = ledger(
        [work(d, 8, 15) for d in FRI_WEEK] + [work(WED, 8, 10)],
        absences=[absence(WED, AbsenceKind.GLEITTAG)],
        now=SAT_NOON,
    )

    assert (led.day(WED).target, led.day(WED).credited) == (h(0), h(2))
    week = led.period(led.week_days(MON))
    assert (week.credited, week.target) == (h(30), h(28))


def test_a_call_on_a_gleittag_is_credited_up_to_the_normal_target():
    led = ledger(
        [work(WED, 8, 10), einsatz(WED, 11, 21)],
        absences=[absence(WED, AbsenceKind.GLEITTAG)],
        now=SAT_NOON,
    )

    assert led.day(WED).credit == h(7)


def test_work_on_a_buerotag_counts_everywhere_and_has_no_target():
    led = ledger(
        [work(WED, 8, 10), einsatz(WED, 11, 13)],
        absences=[absence(WED, AbsenceKind.BUEROTAG)],
        now=SAT_NOON,
    )

    day = led.day(WED)
    assert (day.target, day.worked, day.credit) == (h(0), h(2), h(2))
    assert led.period(led.week_days(MON)).credited == h(4)
    assert led.week_booking(MON)[0] == h(2)
    assert led.month(WED).credited == h(4)


def two_weeks(*bookings, now=MONDAY_NOON, start=MON):
    sessions = [work(d, 8, 15) for d in [*FRI_WEEK, WED]]
    sessions += [work(NEXT_MON, 8, 10), work(THIS_MON, 8, 11)]
    return ledger(sessions, bookings=bookings, now=now, base=BalanceBase(start))


def test_weeks_before_the_start_do_not_count_and_the_start_week_counts_whole():
    before = date(2026, 11, 30)
    led = two_weeks(booked(before, 9), start=WED)

    assert led.totals()[:2] == (h(0), h(37))


def test_nothing_is_counted_before_the_start():
    assert two_weeks(start=date(2027, 1, 1)).totals() == (h(0), h(0), [])


@pytest.mark.parametrize(("seconds", "minutes"), [(29, 1684), (30, 1685), (31, 1685)])
def test_the_hours_to_book_are_whole_minutes_with_half_a_minute_up(seconds, minutes):
    session = work(WED, 0, 1)
    session = replace(
        session, end=session.start + timedelta(minutes=1684, seconds=seconds)
    )
    led = ledger([session], bookings=[Booking(MON, minutes)], now=SAT_NOON)

    assert led.week_booking(MON)[0] == timedelta(minutes=minutes)
    assert led.booked_diff(MON) == timedelta(0)


def test_open_weeks_are_the_finished_weeks_touching_the_month_with_hours_open():
    last_nov, first_dec = date(2026, 11, 23), date(2026, 11, 30)
    sessions = [
        work(date(2026, 11, 24), 8, 9),
        work(date(2026, 12, 1), 8, 11),
        work(MON, 8, 12),
        work(NEXT_MON, 8, 10),
        work(THIS_MON, 8, 11),
    ]
    led = ledger(
        sessions,
        bookings=[booked(MON, 4), booked(NEXT_MON, 3)],
        now=MONDAY_NOON,
        base=BalanceBase(last_nov),
    )

    assert led.open_weeks(date(2026, 12, 1)) == [(first_dec, h(3))]
    assert led.open_weeks(date(2026, 11, 1)) == [(last_nov, h(1)), (first_dec, h(3))]
