from dataclasses import replace

import pytest

from custom_components.arbeitszeit.core.model import Adjustment, BalanceBase

from .test_ledger import FRI, MON, SAT, TUE, WED, einsatz, h, ledger, work


def crossing(**kw):
    return einsatz(MON, (21, 30), (23, 20), **kw)


def test_a_call_over_22_oclock_asks_while_one_of_its_days_has_room():
    call = crossing()

    assert ledger([call]).credit_questions() == [call]
    assert ledger([call, work(MON, 8, 16)]).credit_questions() == [call]
    assert ledger([call, work(TUE, 8, 16)]).credit_questions() == [call]


def test_a_call_asks_nothing_when_both_days_are_already_full():
    call = crossing()

    assert ledger([call, work(MON, 8, 16), work(TUE, 8, 16)]).credit_questions() == []


def test_a_call_asks_nothing_when_both_days_have_no_target():
    call = einsatz(SAT, (21, 30), (23, 20))

    assert ledger([call]).credit_questions() == []


def test_a_call_on_a_full_friday_into_the_weekend_asks_nothing_but_with_room_it_asks():
    call = einsatz(FRI, (21, 30), (23, 20))

    assert ledger([call, work(FRI, 8, 16)]).credit_questions() == []
    assert ledger([call, work(FRI, 8, 10)]).credit_questions() == [call]


def test_hours_stated_by_the_employer_are_credited_even_on_full_days():
    full = [work(MON, 8, 16), work(TUE, 8, 16)]
    stated = crossing(employer_credit_minutes=30)
    zero = crossing(employer_credit_minutes=0)

    assert ledger([stated, *full]).credit_questions() == [stated]
    assert ledger([zero, *full]).credit_questions() == []


def test_earlier_calls_that_fill_the_day_leave_no_room_for_the_question():
    filler = einsatz(MON, 19, 21, employer_credit_minutes=420)
    call = crossing()
    tuesday_full = work(TUE, 8, 16)

    assert ledger([filler, call, tuesday_full]).credit_questions() == []


@pytest.mark.parametrize(
    "kw",
    [
        {"credit_next_day": True},
        {"credit_next_day": False},
        {"no_credit": True},
        {"confirmed": False},
    ],
)
def test_a_decided_declined_or_unconfirmed_call_asks_nothing(kw):
    assert ledger([crossing(**kw)]).credit_questions() == []


def test_a_call_that_is_too_long_for_a_credit_day_asks_nothing():
    long = einsatz(MON, 20, 2, end_day=WED)

    assert ledger([long]).credit_questions() == []


def test_nothing_is_asked_while_crediting_is_off():
    assert ledger([crossing()], crediting=False).credit_questions() == []


def test_a_call_credits_only_what_the_day_has_room_for():
    call = einsatz(MON, 19, (20, 28))

    led = ledger([work(MON, 8, (14, 17)), call])

    assert led.credited(call) == h(minutes=43)


def test_a_call_inside_the_room_is_credited_whole():
    call = einsatz(MON, 19, (20, 28))

    assert ledger([work(MON, 8, 12), call]).credited(call) == h(1, 28)


def test_a_call_over_22_oclock_is_credited_on_the_chosen_day_only():
    first = crossing(credit_next_day=False)
    second = crossing(credit_next_day=True)
    tuesday = work(TUE, 8, (14, 30))

    assert ledger([first, tuesday]).credited(first) == h(1, 50)
    assert ledger([second, tuesday]).credited(second) == h(minutes=30)


def test_an_undecided_or_unconfirmed_call_is_credited_nothing():
    undecided = crossing()
    assert ledger([undecided]).credited(undecided) == h()
    unconfirmed = einsatz(MON, 19, 20, confirmed=False)
    assert ledger([unconfirmed]).credited(unconfirmed) == h()


def test_the_export_shows_the_correction_of_each_day_and_the_balance_adds_up():
    corrections = [
        Adjustment("a", MON, -75, "synthetic"),
        Adjustment("b", MON, 15, "synthetic"),
    ]
    led = ledger([work(MON, 8, 16), work(TUE, 8, 15)], adjustments=corrections)

    monday, tuesday = led.export_days(MON, TUE)

    assert monday.correction == h(minutes=-60)
    assert tuesday.correction is None
    assert monday.balance == h()
    assert tuesday.balance == monday.balance


def test_a_call_that_still_runs_asks_nothing_until_it_has_ended():
    running = replace(crossing(), end=None)

    assert ledger([running]).credit_questions() == []


def test_a_call_before_the_start_of_the_balance_asks_nothing():
    call = crossing()
    base = BalanceBase(start_date=TUE, start_minutes=0)

    assert ledger([call], base=base).credit_questions() == []
    assert ledger([call], base=BalanceBase(MON, 0)).credit_questions() == [call]
