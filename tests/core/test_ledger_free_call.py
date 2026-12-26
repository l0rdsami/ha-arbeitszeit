from datetime import date

import pytest

from custom_components.arbeitszeit.core.model import AbsenceKind

from .test_ledger import FRI, SAT, THU, WED, absence, einsatz, ledger

SUN = date(2026, 12, 13)
NEXT_MON = date(2026, 12, 14)


def free(call, *absences, holidays=()):
    return ledger(
        [call], absences=list(absences), holidays=frozenset(holidays)
    ).on_free_days(call)


def test_a_friday_holiday_evening_before_a_saturday_is_free():
    assert free(einsatz(FRI, 19, (19, 40)), holidays=[FRI])


def test_a_friday_holiday_call_past_22_is_free_with_the_weekend_after_it():
    assert free(einsatz(FRI, (21, 30), (22, 30)), holidays=[FRI])


def test_a_sunday_evening_before_a_working_monday_is_kept():
    assert not free(einsatz(SUN, 20, (20, 30)))


def test_a_friday_working_day_is_kept():
    assert not free(einsatz(FRI, 18, (18, 30)))


def test_a_saturday_is_free():
    assert free(einsatz(SAT, 10, (10, 30)))


def test_a_sunday_morning_before_an_urlaub_monday_is_free():
    assert free(einsatz(SUN, 9, (9, 30)), absence(NEXT_MON, AbsenceKind.URLAUB))


def test_urlaub_followed_by_urlaub_is_free():
    assert free(
        einsatz(WED, 20, (20, 30)),
        absence(WED, AbsenceKind.URLAUB),
        absence(THU, AbsenceKind.URLAUB),
    )


def test_urlaub_followed_by_a_working_day_is_kept():
    assert not free(einsatz(THU, 20, (20, 30)), absence(THU, AbsenceKind.URLAUB))


@pytest.mark.parametrize("kind", [AbsenceKind.KRANK, AbsenceKind.SONSTIGES])
def test_krank_and_sonstiges_followed_by_the_same_are_free(kind):
    assert free(einsatz(WED, 20, (20, 30)), absence(WED, kind), absence(THU, kind))


def test_a_buerotag_on_the_alarm_day_keeps_the_call_although_its_target_is_zero():
    assert not free(einsatz(SAT, 10, (10, 30)), absence(SAT, AbsenceKind.BUEROTAG))


def test_a_buerotag_on_the_next_day_keeps_the_call():
    assert not free(einsatz(SAT, 10, (10, 30)), absence(SUN, AbsenceKind.BUEROTAG))


def test_a_gleittag_keeps_the_call_although_it_adds_no_target():
    assert not free(
        einsatz(WED, 19, (19, 30)),
        absence(WED, AbsenceKind.GLEITTAG),
        absence(THU, AbsenceKind.URLAUB),
    )


def test_a_saturday_call_past_22_ends_in_the_free_einsatz_day_of_the_sunday():
    assert free(einsatz(SAT, (21, 30), (22, 30)))


def test_a_call_past_22_on_a_sunday_before_an_urlaub_monday_is_free():
    assert free(einsatz(SUN, (21, 30), (22, 30)), absence(NEXT_MON, AbsenceKind.URLAUB))


def test_a_saturday_call_past_midnight_is_free():
    assert free(einsatz(SAT, (23, 30), (0, 30), end_day=SUN))


def test_a_thursday_call_past_midnight_into_a_free_friday_is_kept():
    assert not free(
        einsatz(THU, (23, 30), (0, 30), end_day=FRI), absence(FRI, AbsenceKind.URLAUB)
    )


def test_a_call_from_saturday_evening_into_the_working_monday_einsatz_day_is_kept():
    assert not free(einsatz(SAT, (21, 0), (22, 30), end_day=SUN))


def test_a_gleittag_is_never_free_even_when_its_target_is_zero():
    assert not free(einsatz(SAT, 10, (10, 30)), absence(SAT, AbsenceKind.GLEITTAG))
