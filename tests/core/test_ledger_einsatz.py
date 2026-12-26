from datetime import date, datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import AbsenceKind, BalanceBase, Booking

from .test_ledger import (
    MON,
    SAT,
    SAT_NOON,
    THU,
    TUE,
    TZ,
    WED,
    absence,
    einsatz,
    ledger,
    work,
)
from .tracker_sim import h

SUN, NEXT_MON = date(2026, 12, 13), date(2026, 12, 14)


def minutes(count):
    return timedelta(minutes=count)


def on(day, calls, *kind, sessions=()):
    absences = [absence(day, k) for k in kind]
    return ledger([*sessions, *calls], absences=absences, now=SAT_NOON)


def figures(led, day):
    f = led.day(day)
    return f.worked, f.credit, f.estimated


def test_an_open_call_on_a_home_day_is_estimated_up_to_the_target():
    call = einsatz(WED, 17, 20)
    led = on(WED, [call], sessions=[work(WED, 8, 13)])

    assert figures(led, WED) == (h(5), h(2), h(2))
    assert led.open_calls() == [call]


def test_an_open_call_on_a_full_day_is_estimated_at_nothing_and_stays_open():
    call = einsatz(WED, 17, 18)
    led = on(WED, [call], sessions=[work(WED, 8, 15)])

    assert figures(led, WED) == (h(7), h(0), h(0))
    assert led.open_calls() == [call]


def test_two_open_calls_share_the_room_in_the_order_they_began():
    first = einsatz(WED, 16, (16, 40))
    second = einsatz(WED, 18, 19)
    led = on(WED, [second, first], sessions=[work(WED, 8, 14)])

    assert led.credited(first) == minutes(40)
    assert led.credited(second) == minutes(20)
    assert figures(led, WED) == (h(6), h(1), h(1))


def test_the_employers_hours_take_their_room_from_the_open_calls():
    stated = einsatz(WED, 16, 17, employer_credit_minutes=90)
    open_ = einsatz(WED, 18, 20)
    led = on(WED, [stated, open_], sessions=[work(WED, 8, 13)])

    assert led.credited(open_) == minutes(30)
    assert figures(led, WED) == (h(5), h(2), minutes(30))


def test_an_open_call_on_a_buerotag_is_estimated_at_its_full_duration():
    call = einsatz(WED, 1, (9, 30))
    led = on(WED, [call], AbsenceKind.BUEROTAG, sessions=[work(WED, 18, 20)])

    assert figures(led, WED) == (h(2), minutes(510), minutes(510))


def test_an_open_call_on_a_gleittag_is_estimated_up_to_the_normal_target():
    led = on(WED, [einsatz(WED, 11, 21)], AbsenceKind.GLEITTAG)

    assert figures(led, WED) == (h(0), h(7), h(7))


@pytest.mark.parametrize("kind", [(), (AbsenceKind.URLAUB,)])
def test_an_open_call_on_another_day_without_target_counts_nothing(kind):
    day = WED if kind else SAT
    call = einsatz(day, 9, 10)
    led = ledger([call], absences=[absence(day, k) for k in kind], now=SAT_NOON)

    assert led.day(day).credit == h(0)


@pytest.mark.parametrize(
    ("kind", "stated"),
    [((), 45), ((), 600), ((AbsenceKind.BUEROTAG,), 45), ((), 0)],
)
def test_the_employers_hours_replace_the_estimate_exactly(kind, stated):
    call = einsatz(WED, 17, 19, employer_credit_minutes=stated)
    led = on(WED, [call], *kind, sessions=[work(WED, 8, 15)])

    assert figures(led, WED) == (h(7), minutes(stated), h(0))
    assert led.open_calls() == []


def test_a_call_that_is_not_credited_counts_nothing_and_is_settled():
    call = einsatz(WED, 17, 19, no_credit=True)
    led = on(WED, [call], AbsenceKind.BUEROTAG)

    assert figures(led, WED) == (h(0), h(0), h(0))
    assert led.open_calls() == []


def later(*calls, **kw):
    return ledger(calls, now=datetime(2026, 12, 15, 12, 0, tzinfo=TZ), **kw)


def credits_(led, *days):
    return [led.day(day).credit for day in days]


@pytest.mark.parametrize(
    ("call", "days", "expected"),
    [
        (einsatz(MON, 20, (23, 30)), (MON, TUE), [h(2), h(1, 30)]),
        (einsatz(TUE, (21, 30), (23, 30)), (TUE, WED), [h(0, 30), h(1, 30)]),
        (einsatz(WED, (23, 33), (0, 5), end_day=THU), (WED, THU), [h(0), h(0, 32)]),
        (einsatz(SUN, 23, (23, 40)), (SUN, NEXT_MON), [h(0), h(0, 40)]),
        (einsatz(SUN, 21, 23), (SUN, NEXT_MON), [h(0), h(1)]),
    ],
)
def test_the_estimate_is_split_at_22_oclock(call, days, expected):
    assert credits_(later(call), *days) == expected


def test_each_part_of_a_split_estimate_has_the_room_of_its_own_day():
    led = later(work(MON, 8, 15), einsatz(MON, 20, (23, 30)))
    assert credits_(led, MON, TUE) == [h(0), h(1, 30)]
    led = later(
        work(MON, 8, 15),
        einsatz(MON, 20, (23, 30)),
        absences=[absence(MON, AbsenceKind.BUEROTAG)],
    )
    assert credits_(led, MON, TUE) == [h(2), h(1, 30)]


def test_the_estimate_of_a_sunday_evening_counts_in_the_new_week():
    led = later(einsatz(SUN, 23, (23, 40)))

    assert led.period(led.week_days(NEXT_MON)).estimated == h(0, 40)
    assert led.period(led.week_days(SUN)).estimated == h(0)


def test_the_employers_hours_replace_both_parts_on_the_day_the_call_ends():
    call = einsatz(MON, 20, (23, 30), employer_credit_minutes=45)
    led = later(call)

    assert credits_(led, MON, TUE) == [h(0), h(0, 45)]
    assert led.credit_date(call) == TUE


def test_a_split_estimate_names_no_single_day():
    split, whole = einsatz(MON, 20, (23, 30)), einsatz(WED, 17, 18)
    led = later(split, whole)

    assert (led.credit_date(split), led.credit_date(whole)) == (None, WED)


@pytest.mark.parametrize(
    "kw",
    [{"confirmed": False}, {"no_credit": True}, {"employer_credit_minutes": 0}],
)
def test_only_an_unsettled_confirmed_call_is_open(kw):
    assert ledger([einsatz(WED, 17, 18, **kw)]).open_calls() == []


def test_a_running_call_and_one_before_the_start_are_not_asked_about():
    running = einsatz(WED, 17, 18)
    running = type(running)(**{**vars(running), "end": None})
    assert ledger([running]).open_calls() == []
    call = einsatz(MON, 17, 18)
    assert ledger([call], base=BalanceBase(TUE)).open_calls() == []


def test_with_crediting_off_nothing_is_asked_and_nothing_counts():
    call = einsatz(WED, 17, 18)
    led = ledger([call], crediting=False)

    assert (led.open_calls(), led.day(WED).credit) == ([], h(0))


def test_a_call_is_never_part_of_the_hours_to_book():
    stated = einsatz(TUE, 17, 18, employer_credit_minutes=45)
    led = on(
        WED,
        [stated, einsatz(WED, 17, 19)],
        AbsenceKind.BUEROTAG,
        sessions=[work(WED, 8, 10)],
    )

    assert led.week_booking(MON)[0] == h(2)
    assert led.period(led.week_days(MON)).credited == h(2) + minutes(165)


def three_weeks(*bookings, now=datetime(2026, 12, 21, 12, 0, tzinfo=TZ)):
    sessions = [
        work(MON, 8, 18),
        einsatz(MON, 19, 20),
        work(NEXT_MON, 8, 15),
        work(date(2026, 12, 21), 8, 11),
    ]
    return ledger(sessions, bookings=bookings, now=now)


def test_a_week_booked_too_much_does_not_hide_one_booked_too_little():
    led = three_weeks(Booking(MON, 12 * 60), Booking(NEXT_MON, 5 * 60))

    assert led.totals() == (h(17), h(17), [(NEXT_MON, h(2))])
    assert led.booked_diff_total() == h(0)


def test_the_total_takes_the_current_week_only_once_it_has_a_total():
    this = date(2026, 12, 21)
    led = three_weeks(Booking(MON, 600))
    assert led.totals() == (h(10), h(17), [(NEXT_MON, h(7))])
    assert led.booked_diff_total() == -h(7)

    led = three_weeks(Booking(MON, 600), Booking(this, 60))
    assert led.totals() == (h(11), h(20), [(NEXT_MON, h(7)), (this, h(2))])
