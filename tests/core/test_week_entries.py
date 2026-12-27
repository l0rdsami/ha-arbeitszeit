from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import (
    AbsenceKind,
    BalanceBase,
    Booking,
    Schedule,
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
    local,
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


def of_wednesday(sessions):
    return [e for e in entries(sessions) if e[0] == WED]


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
        (MON, TUE, "full", 840),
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


@pytest.mark.parametrize(
    ("alarm", "wednesday"),
    [
        ((1, 0, 0, 6, 0, 0), 120),
        ((1, 0, 0, 6, 0, 29), None),
    ],
)
def test_the_five_hours_are_compared_exactly(alarm, wednesday):
    call = replace(
        einsatz(WED, 1, 6), end=local(WED, alarm[3]) + timedelta(seconds=alarm[5])
    )

    assert of_wednesday([minutes(WED, 430), call]) == (
        [(WED, WED, "after", wednesday)] if wednesday else []
    )


def test_seconds_of_work_before_an_alarm_are_still_before_the_call():
    early = replace(work(WED, 2, 3), end=local(WED, 2) + timedelta(seconds=20))
    sessions = [early, einsatz(WED, 3, 4), work(WED, 8, 15)]

    assert of_wednesday(sessions) == []


@pytest.mark.parametrize(
    ("before", "entered"), [(170, ("call", 170)), (360, ("call", 170))]
)
def test_a_night_call_caps_the_work_before_a_later_call(before, entered):
    sessions = [
        einsatz(TUE, (23, 50), 4, end_day=WED),
        work(WED, 8, divmod(8 * 60 + before, 60)),
        einsatz(WED, 14, 15),
    ]

    assert of_wednesday(sessions) == [(WED, WED, *entered)]


@pytest.mark.parametrize(
    ("before", "entered"),
    [
        (404, ("call", 404)),
        (405, ("full", 420)),
        (435, ("full", 420)),
        (436, ("call", 436)),
    ],
)
def test_work_before_a_call_close_to_the_target_is_a_full_day(before, entered):
    sessions = [minutes(WED, before), einsatz(WED, (20, 30), (21, 30))]

    assert of_wednesday(sessions) == [(WED, WED, *entered)]


def test_a_full_day_before_an_evening_call_joins_the_others():
    sessions = [*week(355, (THU, 425)), einsatz(THU, (20, 30), (23, 30))]

    assert entries(sessions)[0][:3] == (MON, THU, "full")


@pytest.mark.parametrize(("before", "shown"), [(4, False), (5, True)])
def test_nothing_under_five_minutes_is_suggested_for_a_day(before, shown):
    sessions = [minutes(WED, before), einsatz(WED, 14, 15)]

    assert bool(of_wednesday(sessions)) is shown


@pytest.mark.parametrize(("friday", "shown"), [(4, False), (5, True)])
def test_nothing_under_five_minutes_is_listed_for_the_balance(friday, shown):
    sessions = [minutes(MON, 420), minutes(FRI, friday)]

    assert ((FRI, FRI, "rest", friday) in entries(sessions)) is shown


def test_the_entries_stay_for_a_week_booked_too_high():
    figures = ledger(week(420), bookings=[Booking(date=MON, minutes=2200)])

    assert figures.shown_entries(MON)


@pytest.mark.parametrize(
    ("absences", "day"),
    [
        ([], FRI),
        ([(FRI, AbsenceKind.BUEROTAG)], FRI),
        ([(FRI, AbsenceKind.GLEITTAG)], THU),
        ([(d, AbsenceKind.BUEROTAG) for d in (MON, TUE, WED, THU, FRI)], FRI),
        ([(d, AbsenceKind.URLAUB) for d in (MON, TUE, WED, THU, FRI)], None),
    ],
)
def test_the_day_to_book_on_is_the_balance_day(absences, day):
    figures = ledger([], absences=[absence(d, k) for d, k in absences])

    assert figures.booking_day(MON) == day


def test_the_night_call_cap_wins_over_the_full_day():
    sessions = [
        einsatz(TUE, (23, 50), 0, end_day=WED),
        work(WED, 8, (14, 50)),
        einsatz(WED, 15, (15, 5)),
    ]

    assert of_wednesday(sessions) == [(WED, WED, "call", 410)]


def test_a_long_call_from_the_evening_before_leaves_no_entry_at_all():
    sessions = [
        einsatz(TUE, (22, 30), (4, 30), end_day=WED),
        work(WED, 8, 14),
        einsatz(WED, 14, 15),
    ]

    assert of_wednesday(sessions) == []


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (4, [(FRI, FRI, "rest", 64)]),
        (5, [(MON, MON, "full", 5), (FRI, FRI, "rest", 59)]),
    ],
)
def test_a_target_under_five_minutes_is_no_full_day(target, expected):
    plan = [Schedule(date(2000, 1, 1), (target, 0, 0, 0, 420, 0, 0))]

    assert entries([minutes(MON, 60), minutes(FRI, 4)], schedules=plan) == expected


def test_a_target_under_five_minutes_on_the_balance_day_leaves_the_hours():
    plan = [Schedule(date(2000, 1, 1), (420, 0, 0, 0, 4, 0, 0))]

    assert entries([minutes(FRI, 19)], schedules=plan) == [(FRI, FRI, "rest", 19)]
    assert entries([minutes(FRI, 3)], schedules=plan) == []


def test_work_before_a_call_is_entered_beside_a_target_under_five_minutes():
    plan = [Schedule(date(2000, 1, 1), (4, 0, 0, 0, 420, 0, 0))]
    sessions = [work(MON, 8, (8, 10)), einsatz(MON, 9, 10), minutes(FRI, 60)]

    assert entries(sessions, schedules=plan) == [
        (MON, MON, "call", 10),
        (FRI, FRI, "rest", 60),
    ]
