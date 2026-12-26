from dataclasses import replace
from datetime import timedelta

import pytest

from custom_components.arbeitszeit.core.model import Absence, AbsenceKind, Booking

from .test_ledger import (
    FRI,
    MON,
    SAT_NOON,
    THU,
    TUE,
    WED,
    absence,
    einsatz,
    ledger,
    work,
)
from .tracker_sim import h


def office(day, minutes):
    return Absence(f"o-{day}", day, AbsenceKind.BUEROTAG, office_minutes=minutes)


def test_a_buerotag_with_hours_has_its_target_and_counts_the_office_and_home_work():
    day = ledger([work(WED, 8, 9)], absences=[office(WED, 360)], now=SAT_NOON).day(WED)

    assert not day.excluded
    assert (day.target, day.worked, day.delta) == (h(7), h(7), h(0))
    assert day.office == h(6)


def test_office_hours_short_of_the_target_cost_the_rest():
    day = ledger([work(WED, 8, 9)], absences=[office(WED, 300)], now=SAT_NOON).day(WED)

    assert (day.worked, day.delta) == (h(6), -h(1))


def test_an_explicit_zero_counts_as_entered():
    day = ledger(absences=[office(WED, 0)], now=SAT_NOON).day(WED)

    assert not day.excluded
    assert (day.target, day.worked, day.delta) == (h(7), h(0), -h(7))


def test_a_buerotag_without_hours_stays_out_as_before():
    day = ledger([work(WED, 8, 10)], absences=[absence(WED, AbsenceKind.BUEROTAG)]).day(
        WED
    )

    assert day.excluded
    assert (day.target, day.worked, day.office) == (h(0), h(2), None)


def test_office_hours_count_in_the_week_the_month_and_the_balance():
    led = ledger(
        [work(MON, 8, 15), work(TUE, 8, 15), work(THU, 8, 15), work(FRI, 8, 15)],
        absences=[office(WED, 330)],
        now=SAT_NOON,
    )

    week = led.period(led.week_days(MON))
    assert (week.worked, week.target, week.delta) == (h(33.5), h(35), -h(1.5))
    assert led.closing_balance(FRI) == -h(1.5)
    assert led.balances()[0] == -h(1.5)


def test_without_hours_the_same_week_leaves_the_day_out_of_the_balance():
    led = ledger(
        [work(MON, 8, 15), work(TUE, 8, 15), work(THU, 8, 15), work(FRI, 8, 15)],
        absences=[absence(WED, AbsenceKind.BUEROTAG)],
        now=SAT_NOON,
    )

    assert led.closing_balance(FRI) == h(0)


def test_an_einsatz_on_a_buerotag_with_hours_is_credited_up_to_the_room_left():
    led = ledger([einsatz(WED, 20, 21)], absences=[office(WED, 300)], now=SAT_NOON).day(
        WED
    )

    assert (led.worked, led.credit, led.delta) == (h(5), h(1), -h(1))


def test_an_einsatz_longer_than_the_room_is_cut_at_the_target():
    led = ledger([einsatz(WED, 18, 22)], absences=[office(WED, 300)], now=SAT_NOON).day(
        WED
    )

    assert (led.credit, led.delta) == (h(2), h(0))


def test_an_einsatz_on_a_buerotag_without_hours_credits_nothing():
    led = ledger(
        [einsatz(WED, 18, 20)],
        absences=[absence(WED, AbsenceKind.BUEROTAG)],
        now=SAT_NOON,
    ).day(WED)

    assert (led.credit, led.excluded) == (h(0), True)


def test_a_buerotag_on_a_holiday_with_hours_adds_them_to_the_balance():
    led = ledger(
        holidays=frozenset({WED}), absences=[office(WED, 120)], now=SAT_NOON
    ).day(WED)

    assert (led.target, led.worked, led.delta) == (h(0), h(2), h(2))


def test_the_booking_is_compared_with_the_home_work_only():
    led = ledger(
        [work(WED, 8, 10)],
        absences=[office(WED, 300)],
        bookings=[Booking(MON, 120)],
        now=SAT_NOON,
    )

    assert led.booked_diff(MON) == h(0)


@pytest.mark.parametrize(("booked", "diff"), [(90, -h(0.5)), (150, h(0.5))])
def test_a_booking_over_or_under_the_home_work_shows_the_difference(booked, diff):
    led = ledger(
        [work(WED, 8, 10)],
        absences=[office(WED, 300)],
        bookings=[Booking(MON, booked)],
        now=SAT_NOON,
    )

    assert led.booked_diff(MON) == diff


def test_a_booking_on_a_buerotag_without_hours_compares_with_the_work_as_before():
    led = ledger(
        [work(WED, 8, 10)],
        absences=[absence(WED, AbsenceKind.BUEROTAG)],
        bookings=[Booking(MON, 90)],
        now=SAT_NOON,
    )

    assert led.booked_diff(MON) == -h(0.5)


def test_the_export_row_of_a_buerotag_with_hours_counts_in_the_balance():
    rows = ledger(
        [work(WED, 8, 9)], absences=[office(WED, 360)], now=SAT_NOON
    ).export_days(WED, THU)

    assert [r.balance for r in rows] == [-h(14), -h(21)]
    assert rows[0].figures.office == h(6)


@pytest.mark.parametrize(("seconds", "minutes"), [(29, 1684), (30, 1685), (31, 1685)])
def test_the_hours_to_book_are_whole_minutes_with_half_a_minute_up(seconds, minutes):
    session = work(WED, 0, 1)
    session = replace(
        session, end=session.start + timedelta(minutes=1684, seconds=seconds)
    )
    led = ledger([session], bookings=[Booking(MON, minutes)], now=SAT_NOON)

    assert led.week_booking(MON)[0] == timedelta(minutes=minutes)
    assert led.booked_diff(MON) == timedelta(0)
