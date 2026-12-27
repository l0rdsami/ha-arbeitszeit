from datetime import date, datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import (
    AbsenceKind,
    BalanceBase,
    Booking,
)

from .test_ledger import (
    FRI,
    MON,
    SAT,
    THU,
    TUE,
    TZ,
    WED,
    absence,
    einsatz,
    ledger,
    work,
)

SUN = date(2026, 12, 13)


def minutes(day, total):
    return work(day, 8, divmod(8 * 60 + total, 60))


def entries(sessions, **kw):
    return [
        (e.first, e.last, e.kind, e.minutes)
        for e in ledger(sessions, **kw).entries(MON)
    ]


def week(fri, *days):
    totals = dict(zip((MON, TUE, WED, THU), (420, 420, 420, 420), strict=True))
    totals.update(days)
    return [*(minutes(d, m) for d, m in totals.items()), minutes(FRI, fri)]


def test_full_days_the_day_of_a_call_and_the_rest_of_the_week():
    sessions = [
        minutes(MON, 440),
        minutes(TUE, 410),
        work(WED, 8, (10, 30)),
        einsatz(WED, (10, 30), (11, 30)),
        work(WED, 12, (13, 30)),
        minutes(THU, 60),
        minutes(FRI, 355),
    ]

    assert entries(sessions, absences=[absence(THU, AbsenceKind.BUEROTAG)]) == [
        (MON, TUE, "full", 840),
        (WED, WED, "call", 150),
        (FRI, FRI, "rest", 515),
    ]


@pytest.mark.parametrize(("friday", "kind"), [(404, "rest"), (436, "rest")])
def test_a_balance_far_from_the_target_is_entered_in_part(friday, kind):
    assert entries(week(friday)) == [
        (MON, THU, "full", 1680),
        (FRI, FRI, kind, friday),
    ]


@pytest.mark.parametrize("friday", [405, 435])
def test_a_balance_within_a_quarter_hour_is_a_full_day(friday):
    assert entries(week(friday)) == [(MON, FRI, "full", 2100)]


def test_full_days_may_exceed_the_week_by_a_quarter_hour():
    assert entries([minutes(MON, 420), minutes(TUE, 405)]) == [(MON, TUE, "full", 840)]


def test_full_days_exceeding_the_week_by_more_drop_the_one_with_least_work():
    assert entries([minutes(MON, 404), minutes(TUE, 420)]) == [
        (TUE, TUE, "full", 420),
        (FRI, FRI, "rest", 404),
    ]


def test_a_free_friday_moves_the_balance_to_the_day_before():
    sessions = [minutes(d, 420) for d in (MON, TUE, WED)] + [minutes(THU, 180)]

    assert entries(sessions, absences=[absence(FRI, AbsenceKind.URLAUB)]) == [
        (MON, WED, "full", 1260),
        (THU, THU, "rest", 180),
    ]


def test_an_office_friday_keeps_the_balance():
    assert entries(week(120), absences=[absence(FRI, AbsenceKind.BUEROTAG)]) == [
        (MON, THU, "full", 1680),
        (FRI, FRI, "rest", 120),
    ]


def test_a_call_on_the_balance_day_changes_nothing_there():
    sessions = [*week(355), einsatz(FRI, 10, 11)]

    assert entries(sessions) == [
        (MON, THU, "full", 1680),
        (FRI, FRI, "rest", 355),
    ]


def test_after_a_night_call_the_day_is_the_target_less_the_call():
    sessions = [*week(420), einsatz(WED, 3, 4)]

    assert entries(sessions) == [
        (MON, TUE, "full", 840),
        (WED, WED, "after", 360),
        (THU, THU, "full", 420),
        (FRI, FRI, "rest", 480),
    ]


@pytest.mark.parametrize(
    ("call_end", "work_done", "entered"),
    [
        ((1, 32), 430, 388),
        (4, 430, 240),
        (4, 60, 60),
        (6, 430, 120),
        ((6, 1), 430, None),
        (4, 0, None),
    ],
)
def test_the_entry_after_a_night_call_depends_on_its_length(
    call_end, work_done, entered
):
    sessions = [einsatz(WED, 1, call_end)]
    if work_done:
        sessions.append(minutes(WED, work_done))

    wednesday = [e for e in entries(sessions) if e[0] == WED]

    assert wednesday == ([(WED, WED, "after", entered)] if entered else [])


def test_the_lengths_of_two_night_calls_count_together():
    sessions = [minutes(WED, 430), einsatz(WED, 1, 4), einsatz(WED, 5, (7, 1))]

    assert [e for e in entries(sessions) if e[0] == WED] == []


def test_a_call_over_the_cut_off_belongs_to_both_days():
    sessions = [*week(420), einsatz(TUE, (21, 30), 23)]

    assert entries(sessions) == [
        (MON, MON, "full", 420),
        (TUE, TUE, "call", 420),
        (WED, WED, "after", 360),
        (THU, THU, "full", 420),
        (FRI, FRI, "rest", 480),
    ]


def test_the_day_a_late_call_starts_is_a_normal_day():
    sessions = [*week(420), einsatz(TUE, (23, 33), (0, 5), end_day=WED)]

    assert entries(sessions) == [
        (MON, TUE, "full", 840),
        (WED, WED, "after", 388),
        (THU, THU, "full", 420),
        (FRI, FRI, "rest", 452),
    ]


def test_work_before_an_alarm_counts_also_after_a_late_call():
    sessions = [
        minutes(WED, 430),
        einsatz(TUE, (23, 33), (0, 5), end_day=WED),
        einsatz(WED, 10, 11),
    ]

    assert [e for e in entries(sessions) if e[0] == WED] == [(WED, WED, "call", 120)]


def test_of_two_calls_the_first_counts():
    sessions = [
        minutes(MON, 240),
        einsatz(MON, 10, 11),
        einsatz(MON, 14, 15),
    ]

    assert entries(sessions) == [
        (MON, MON, "call", 120),
        (FRI, FRI, "rest", 120),
    ]


@pytest.mark.parametrize(
    ("day", "booked", "shown"),
    [(10, None, False), (11, None, True), (14, None, True), (14, 2100, False)],
)
def test_the_entries_show_from_the_balance_day_on_until_booked(day, booked, shown):
    figures = ledger(
        week(420),
        now=datetime(2026, 12, day, 15, 0, tzinfo=TZ),
        bookings=[] if booked is None else [Booking(date=MON, minutes=booked)],
    )

    assert bool(figures.shown_entries(MON)) is shown


def test_weekend_work_only_reaches_the_balance():
    sessions = [*week(420), work(SAT, 10, 12)]

    assert entries(sessions) == [
        (MON, THU, "full", 1680),
        (FRI, FRI, "rest", 540),
    ]


def test_a_summer_time_change_counts_the_real_hours():
    monday = date(2026, 3, 23)
    days = [monday + timedelta(days=i) for i in range(5)]
    sessions = [minutes(d, 420) for d in days] + [work(date(2026, 3, 29), 1, 4)]
    booked = ledger(
        sessions,
        base=BalanceBase(start_date=monday),
        now=datetime(2026, 4, 2, 12, 0, tzinfo=TZ),
    )

    assert [(e.kind, e.minutes) for e in booked.entries(monday)] == [
        ("full", 1680),
        ("rest", 540),
    ]


@pytest.mark.parametrize(
    ("booked", "left"),
    [(2085, 0), (2115, 0), (2084, 16), (2116, -16), (None, 2100)],
)
def test_a_booking_within_a_quarter_hour_leaves_nothing_open(booked, left):
    bookings = [] if booked is None else [Booking(date=MON, minutes=booked)]
    figures = ledger(week(420), bookings=bookings)

    assert figures.left(MON) == timedelta(minutes=left)
    short = figures.totals()[2]
    assert [s for _, s in short] == ([timedelta(minutes=left)] if left > 0 else [])
    assert [-s for _, s in figures.over([MON])] == (
        [timedelta(minutes=left)] if left < 0 else []
    )
    assert figures.totals()[1] == timedelta(minutes=2100)


@pytest.mark.parametrize(
    ("work_done", "call_at", "estimate"),
    [
        ([(8, 10), (13, 20)], (11, 12), 60),
        ([(8, 14), (15, 17)], (14, 15), 60),
        ([(8, 15)], (16, 17), 0),
    ],
)
def test_a_call_is_estimated_up_to_what_is_not_entered_for_the_day(
    work_done, call_at, estimate
):
    call = einsatz(MON, *call_at)
    sessions = [*(work(MON, *span) for span in work_done), call]

    assert ledger(sessions).credited(call) == timedelta(minutes=estimate)


@pytest.mark.parametrize(("call_end", "estimate"), [(3, 120), (7, 360)])
def test_a_night_call_keeps_its_estimate(call_end, estimate):
    call = einsatz(MON, 1, call_end)

    assert ledger([work(MON, 8, 16), call]).credited(call) == timedelta(
        minutes=estimate
    )


def test_at_the_office_the_call_counts_in_full():
    call = einsatz(MON, 16, 18)

    assert ledger(
        [work(MON, 8, 15), call], absences=[absence(MON, AbsenceKind.BUEROTAG)]
    ).credited(call) == timedelta(hours=2)


def test_the_balance_entered_on_the_balance_day_takes_the_room():
    call = einsatz(FRI, 6, 8)
    sessions = [*week(360), call]

    assert ledger(sessions).credited(call) == timedelta(hours=1)
