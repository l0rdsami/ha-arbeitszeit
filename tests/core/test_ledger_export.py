from datetime import date

from custom_components.arbeitszeit.core.model import (
    AbsenceKind,
    Adjustment,
    BalanceBase,
    Break,
    BreakStatus,
    Session,
    SessionKind,
)

from .test_ledger import (
    FRI,
    MON,
    THU,
    TUE,
    WED,
    absence,
    einsatz,
    h,
    ledger,
    local,
    work,
)


def at(day, hour, minute=0):
    return local(day, hour, minute)


def test_a_work_day_shows_first_start_last_end_and_only_deducted_breaks():
    session = work(
        MON,
        8,
        (16, 30),
        breaks=[
            Break("b1", local(MON, 12), local(MON, 12, 30), BreakStatus.DEDUCTED),
            Break("b2", local(MON, 10), local(MON, 10, 15), BreakStatus.KEPT),
            Break("b3", local(MON, 14), local(MON, 14, 10), BreakStatus.PENDING),
        ],
    )

    (row,) = ledger([session]).export_days(MON, MON)

    assert row.begin == at(MON, 8)
    assert row.end == at(MON, 16, 30)
    assert row.breaks == h(minutes=30)
    assert row.figures.worked == h(8)


def test_two_sessions_on_a_day_give_the_first_start_and_the_last_end():
    sessions = [work(MON, 13, 15), work(MON, 8, 10)]

    (row,) = ledger(sessions).export_days(MON, MON)

    assert row.begin == at(MON, 8)
    assert row.end == at(MON, 15)
    assert row.figures.worked == h(4)


def test_a_day_without_work_has_no_times_and_no_breaks():
    (row,) = ledger().export_days(MON, MON)

    assert (row.begin, row.end, row.breaks) == (None, None, None)


def test_a_session_over_midnight_is_cut_at_midnight_on_both_days():
    session = work(MON, 22, 2, end_day=TUE)

    mon, tue = ledger([session]).export_days(MON, TUE)

    assert (mon.begin, mon.end) == (at(MON, 22), at(TUE, 0))
    assert (tue.begin, tue.end) == (at(TUE, 0), at(TUE, 2))
    assert (mon.figures.worked, tue.figures.worked) == (h(2), h(2))


def test_the_balance_runs_from_the_closing_balance_before_the_first_day():
    base = BalanceBase(start_date=MON, start_minutes=60)
    sessions = [work(MON, 8, 16), work(WED, 9, 11)]
    adjustments = [
        Adjustment("j1", TUE, 30),
        Adjustment("j2", THU, 120),
    ]
    absences = [absence(WED, AbsenceKind.BUEROTAG)]

    rows = ledger(
        sessions, base=base, adjustments=adjustments, absences=absences
    ).export_days(WED, FRI)

    assert [r.balance for r in rows] == [h(minutes=-270), h(minutes=-570), h(-16.5)]


def test_the_balance_of_a_day_is_the_closing_balance_of_that_day():
    base = BalanceBase(start_date=MON, start_minutes=-45)
    sessions = [work(MON, 8, 17), work(THU, 8, 12)]
    adjustments = [Adjustment("j1", WED, -90), Adjustment("j2", FRI, 15)]
    book = ledger(sessions, base=base, adjustments=adjustments)

    for row in book.export_days(MON, FRI):
        assert row.balance == book.closing_balance(row.figures.day)


def test_holiday_and_absence_are_reported_per_day():
    rows = ledger(
        holidays=frozenset({THU}),
        absences=[absence(FRI, AbsenceKind.URLAUB)],
    ).export_days(WED, FRI)

    assert [(r.holiday, r.absence) for r in rows] == [
        (False, None),
        (True, None),
        (False, AbsenceKind.URLAUB),
    ]


def test_a_year_of_days_is_one_row_per_day():
    book = ledger(base=BalanceBase(start_date=date(2026, 1, 1)))

    rows = book.export_days(date(2026, 1, 1), date(2026, 12, 7))

    assert len(rows) == 341
    assert rows[-1].figures.day == date(2026, 12, 7)


def test_a_running_session_has_no_end_but_its_hours_so_far_count():
    running = Session("run", SessionKind.WORK, local(MON, 13))
    now = local(MON, 15)
    book = ledger([work(MON, 8, 10), running], now=now)

    (row,) = book.export_days(MON, MON)

    assert row.begin == at(MON, 8)
    assert row.end is None
    assert row.figures.worked == h(4)


def test_a_session_open_since_yesterday_still_ends_at_midnight_yesterday():
    running = Session("run", SessionKind.WORK, local(MON, 22))
    book = ledger([running], now=local(TUE, 1))

    mon, tue = book.export_days(MON, TUE)

    assert mon.end == at(TUE, 0)
    assert tue.end is None


def deducted(start, end):
    return Break("b", start, end, BreakStatus.DEDUCTED)


def test_a_deducted_break_outside_a_shortened_session_deducts_nothing():
    session = work(MON, 8, 11, breaks=[deducted(local(MON, 12), local(MON, 13))])

    (row,) = ledger([session]).export_days(MON, MON)

    assert row.figures.worked == h(3)
    assert row.breaks == h()


def test_a_deducted_break_partly_outside_its_session_deducts_only_the_inside():
    session = work(
        MON, 8, 12, breaks=[deducted(local(MON, 11, 30), local(MON, 12, 30))]
    )

    (row,) = ledger([session]).export_days(MON, MON)

    assert row.figures.worked == h(3, 30)
    assert row.breaks == h(minutes=30)


def test_a_break_past_the_end_of_an_overnight_session_never_gives_negative_work():
    session = work(
        MON,
        22,
        2,
        end_day=TUE,
        breaks=[deducted(local(MON, 23), local(TUE, 4))],
    )

    mon, tue = ledger([session]).export_days(MON, TUE)

    assert (mon.figures.worked, mon.breaks) == (h(1), h(1))
    assert (tue.figures.worked, tue.breaks) == (h(), h(2))


def test_a_call_lasting_several_days_shows_its_hours_on_every_day_it_covers():
    call = einsatz(MON, 20, 10, end_day=FRI)

    days = ledger([call]).days(MON, 5)

    assert [d.einsatz for d in days] == [h(2), h(24), h(24), h(24), h(12)]
