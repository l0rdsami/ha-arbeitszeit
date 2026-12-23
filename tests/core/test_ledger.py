from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.arbeitszeit.core.ledger import Ledger
from custom_components.arbeitszeit.core.model import (
    Absence,
    AbsenceKind,
    Adjustment,
    BalanceBase,
    Booking,
    Break,
    BreakStatus,
    Schedule,
    Session,
    SessionKind,
)

TZ = ZoneInfo("Europe/Berlin")
STANDARD = Schedule(
    valid_from=date(2026, 1, 1), minutes=(420, 420, 420, 420, 420, 0, 0)
)
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=TZ)
SAT_NOON = datetime(2026, 12, 12, 12, 0, tzinfo=TZ)
TUE_NOON = datetime(2026, 12, 8, 12, 0, tzinfo=TZ)

MON, TUE, WED, THU, FRI, SAT = (date(2026, 12, d) for d in (7, 8, 9, 10, 11, 12))


def h(hours=0, minutes=0):
    return timedelta(hours=hours, minutes=minutes)


def local(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=TZ).astimezone(
        UTC
    )


_counter = 0


def work(day, start, end, **kw):
    return _session(SessionKind.WORK, day, start, end, **kw)


def einsatz(day, start, end, **kw):
    return _session(SessionKind.EINSATZ, day, start, end, **kw)


def _session(kind, day, start, end, *, end_day=None, **kw):
    global _counter
    _counter += 1
    sh, sm = start if isinstance(start, tuple) else (start, 0)
    eh, em = end if isinstance(end, tuple) else (end, 0)
    return Session(
        id=f"s{_counter}",
        kind=kind,
        start=local(day, sh, sm),
        end=local(end_day or day, eh, em),
        **kw,
    )


def ledger(sessions=(), **kw):
    kw.setdefault("schedules", [STANDARD])
    kw.setdefault("tz", TZ)
    kw.setdefault("now", NOW)
    kw.setdefault("base", BalanceBase(start_date=MON, start_minutes=0))
    return Ledger(sessions=list(sessions), **kw)


def absence(day, kind):
    return Absence(id=f"a-{day}", date=day, kind=kind)


def full_week(**kw):
    days = (MON, TUE, WED, THU, FRI)
    return [work(d, 8, 15) for d in days if d not in kw.get("skip", ())]


def dst(start, end):
    return Session(id="dst", kind=SessionKind.WORK, start=start, end=end)


def with_break(status):
    br = Break(id="b", start=local(MON, 10, 5), end=local(MON, 10, 45), status=status)
    return [work(MON, 8, 16, breaks=[br])]


NEW = Schedule(date(2026, 3, 1), (525, 525, 525, 525, 0, 0, 0))
OCT24, OCT25, OCT26 = (date(2026, 10, d) for d in (24, 25, 26))
FULL_DST = dst(
    datetime(2026, 10, 24, 22, tzinfo=UTC), datetime(2026, 10, 25, 23, tzinfo=UTC)
)
SHIFT = {"schedules": [STANDARD, NEW], "base": BalanceBase(date(2026, 2, 1), 0)}
CROSS_NEXT = [einsatz(MON, 20, 1, end_day=TUE, credit_next_day=True)]
CROSS_FIRST = [einsatz(MON, 20, 1, end_day=TUE, credit_next_day=False)]
CROSS_EMPLOYER = [
    einsatz(MON, 20, 1, end_day=TUE, credit_next_day=True, employer_credit_minutes=30)
]
LATE = [work(MON, 8, 14), einsatz(MON, 20, (23, 30), credit_next_day=False)]
DAY_LONG_FIRST = [einsatz(MON, 23, (22, 30), end_day=TUE, credit_next_day=False)]
DAY_LONG_NEXT = [einsatz(MON, 23, (22, 30), end_day=TUE, credit_next_day=True)]
THREE_DAYS = [einsatz(MON, 20, 2, end_day=WED, credit_next_day=False)]
HOURS_26 = [einsatz(MON, 21, 23, end_day=TUE, credit_next_day=False)]


@pytest.mark.parametrize(
    ("sessions", "kw", "day", "expected"),
    [
        (
            [work(MON, 8, 15)],
            {},
            MON,
            {"worked": h(7), "target": h(7), "credited": h(7), "delta": h(0)},
        ),
        (
            [work(MON, 8, (14, 30)), einsatz(MON, 18, 20)],
            {},
            MON,
            {"einsatz": h(2), "credit": h(0, 30), "credited": h(7), "delta": h(0)},
        ),
        (
            [work(MON, 8, 16), einsatz(MON, 18, 19)],
            {},
            MON,
            {"worked": h(8), "einsatz": h(1), "credit": h(0), "delta": h(1)},
        ),
        (
            [einsatz(date(2026, 12, 25), 10, 13)],
            {"holidays": frozenset({date(2026, 12, 25)})},
            date(2026, 12, 25),
            {"target": h(0), "einsatz": h(3), "credit": h(0), "delta": h(0)},
        ),
        ([work(MON, 22, 2, end_day=TUE)], {}, MON, {"worked": h(2)}),
        ([work(MON, 22, 2, end_day=TUE)], {}, TUE, {"worked": h(2)}),
        (
            [
                dst(
                    datetime(2026, 10, 24, 23, 30, tzinfo=UTC),
                    datetime(2026, 10, 25, 2, 30, tzinfo=UTC),
                )
            ],
            {},
            OCT25,
            {"worked": h(3)},
        ),
        ([FULL_DST], {}, OCT25, {"worked": h(25)}),
        ([FULL_DST], {}, OCT24, {"worked": h(0)}),
        ([FULL_DST], {}, OCT26, {"worked": h(0)}),
        ([], SHIFT, date(2026, 2, 27), {"target": h(7)}),
        ([], SHIFT, date(2026, 3, 2), {"target": h(8, 45)}),
        ([], SHIFT, date(2026, 3, 6), {"target": h(0)}),
        (
            [work(MON, 8, (14, 30)), einsatz(MON, 18, 20)],
            {"crediting": False},
            MON,
            {"credit": h(0), "credited": h(6, 30), "delta": -h(0, 30)},
        ),
        ([einsatz(MON, 20, (23, 30))], {}, MON, {"einsatz": h(2), "credit": h(0)}),
        ([einsatz(MON, 20, (23, 30))], {}, TUE, {"einsatz": h(1, 30), "credit": h(0)}),
        ([einsatz(FRI, (22, 30), 1, end_day=SAT)], {}, FRI, {"einsatz": h(0)}),
        (
            [einsatz(FRI, (22, 30), 1, end_day=SAT)],
            {},
            SAT,
            {"einsatz": h(2, 30), "credit": h(0)},
        ),
        (
            [work(MON, 8, (14, 30)), einsatz(MON, 18, 20, no_credit=True)],
            {},
            MON,
            {"credited": h(6, 30), "delta": -h(0, 30)},
        ),
        (
            [work(MON, 8, (14, 30)), einsatz(MON, 18, 20, employer_credit_minutes=60)],
            {},
            MON,
            {"credit": h(1), "credited": h(7, 30), "delta": h(0, 30)},
        ),
        (
            [
                work(MON, 8, 14),
                einsatz(MON, 18, (18, 45), employer_credit_minutes=20),
                einsatz(MON, 20, 21),
            ],
            {},
            MON,
            {"credit": h(1), "credited": h(7)},
        ),
        (
            [work(MON, 8, (14, 30)), einsatz(MON, 18, 20, confirmed=False)],
            {},
            MON,
            {"einsatz": h(2), "credit": h(0), "delta": -h(0, 30)},
        ),
        (CROSS_NEXT, {}, TUE, {"einsatz": h(5), "credit": h(5)}),
        (CROSS_NEXT, {}, MON, {"einsatz": h(0), "credit": h(0)}),
        (CROSS_FIRST, {}, MON, {"einsatz": h(5), "credit": h(5)}),
        (CROSS_FIRST, {}, TUE, {"credit": h(0)}),
        (CROSS_EMPLOYER, {}, TUE, {"credit": h(0, 30)}),
        (CROSS_EMPLOYER, {}, MON, {"credit": h(0)}),
        (LATE, {}, MON, {"credit": h(1), "credited": h(7), "einsatz": h(3, 30)}),
        (LATE, {}, TUE, {"credit": h(0), "einsatz": h(0)}),
        (DAY_LONG_FIRST, {}, MON, {"credit": h(7)}),
        (DAY_LONG_FIRST, {}, TUE, {"credit": h(0)}),
        (DAY_LONG_NEXT, {}, TUE, {"credit": h(7)}),
        (DAY_LONG_NEXT, {}, MON, {"credit": h(0)}),
        (THREE_DAYS, {}, MON, {"credit": h(0)}),
        (THREE_DAYS, {}, TUE, {"credit": h(0)}),
        (THREE_DAYS, {}, WED, {"credit": h(0)}),
        (HOURS_26, {}, MON, {"credit": h(0)}),
        (HOURS_26, {}, TUE, {"credit": h(0)}),
        (with_break(BreakStatus.DEDUCTED), {}, MON, {"worked": h(7, 20)}),
        (with_break(BreakStatus.KEPT), {}, MON, {"worked": h(8)}),
        (with_break(BreakStatus.PENDING), {}, MON, {"worked": h(8)}),
    ],
)
def test_the_day_values(sessions, kw, day, expected):
    got = ledger(sessions, **kw).day(day)

    assert {name: getattr(got, name) for name in expected} == expected


@pytest.mark.parametrize(
    ("sessions", "kw", "manual", "needs_day"),
    [
        (THREE_DAYS, {}, THREE_DAYS, []),
        (HOURS_26, {}, HOURS_26, []),
        (DAY_LONG_NEXT, {}, [], []),
        (
            [
                waiting := einsatz(MON, 20, 1, end_day=TUE),
                einsatz(WED, 18, 20),
                einsatz(THU, 20, 1, end_day=FRI, credit_next_day=False),
                einsatz(WED, 20, 1, end_day=THU, no_credit=True),
                einsatz(THU, 20, 1, end_day=FRI, confirmed=False),
            ],
            {},
            [],
            [waiting],
        ),
        (
            [
                opened := Session(
                    id="open", kind=SessionKind.EINSATZ, start=local(MON, 20)
                )
            ],
            {"now": datetime(2026, 12, 7, 21, 0, tzinfo=TZ)},
            [],
            [],
        ),
        ([opened], {"now": datetime(2026, 12, 7, 23, 0, tzinfo=TZ)}, [], [opened]),
    ],
)
def test_which_calls_need_a_credit_day_or_manual_handling(
    sessions, kw, manual, needs_day
):
    led = ledger(sessions, **kw)

    assert led.needs_manual_handling() == manual
    assert led.needs_credit_day() == needs_day


@pytest.mark.parametrize(
    ("sessions", "kw", "balance", "incl_today"),
    [
        (
            [
                work(MON, 8, 16),
                Session(id="open", kind=SessionKind.WORK, start=local(TUE, 8)),
            ],
            {
                "now": datetime(2026, 12, 8, 13, 0, tzinfo=TZ),
                "base": BalanceBase(MON, 30),
            },
            h(1, 30),
            -h(0, 30),
        ),
        (
            [work(date(2026, 12, 4), 8, 10), work(MON, 8, 15)],
            {
                "now": TUE_NOON,
                "adjustments": [
                    Adjustment(
                        id="x1", date=date(2026, 12, 3), minutes=60, reason="old"
                    ),
                    Adjustment(id="x2", date=MON, minutes=15, reason="fix"),
                ],
            },
            h(0, 15),
            None,
        ),
        (
            [work(TUE, 8, 15)],
            {
                "now": datetime(2026, 12, 8, 16, 0, tzinfo=TZ),
                "base": BalanceBase(TUE, 0),
                "adjustments": [
                    Adjustment(id="t", date=TUE, minutes=120, reason="fix")
                ],
            },
            h(2),
            h(2),
        ),
        (
            [],
            {
                "now": datetime(2026, 12, 7, 12, 0, tzinfo=TZ),
                "base": BalanceBase(TUE, 0),
            },
            h(0),
            h(0),
        ),
        (
            [],
            {
                "now": datetime(2026, 12, 7, 12, 0, tzinfo=TZ),
                "base": BalanceBase(TUE, 90),
            },
            h(1, 30),
            h(1, 30),
        ),
        (
            [work(MON, 8, 11)],
            {"now": datetime(2026, 12, 7, 12, 0, tzinfo=TZ)},
            h(0),
            -h(4),
        ),
        ([work(MON, 8, (15, 40))], {"now": TUE_NOON}, h(0, 40), None),
        (
            [work(MON, 8, (15, 40))],
            {"now": TUE_NOON, "bookings": [Booking(date=MON, minutes=300)]},
            h(0, 40),
            None,
        ),
        (
            [work(d, 8, 15) for d in (TUE, WED, THU, FRI)],
            {"now": SAT_NOON, "absences": [absence(MON, AbsenceKind.GLEITTAG)]},
            -h(7),
            None,
        ),
        (
            [work(MON, 8, 10), *full_week(skip=(MON,))],
            {"now": SAT_NOON, "absences": [absence(MON, AbsenceKind.BUEROTAG)]},
            h(0),
            None,
        ),
    ],
)
def test_the_balance(sessions, kw, balance, incl_today):
    led = ledger(sessions, **kw)

    prior, incl = led.balances()
    assert prior == balance
    if incl_today is not None:
        assert incl == incl_today


def test_a_buerotag_is_left_out_of_the_week_and_a_gleittag_costs_the_target():
    led = ledger(
        [work(MON, 8, 10), *full_week(skip=(MON, TUE))],
        absences=[
            absence(MON, AbsenceKind.BUEROTAG),
            absence(TUE, AbsenceKind.GLEITTAG),
        ],
        now=SAT_NOON,
    )

    assert led.day(MON).excluded
    assert led.day(MON).worked == h(2)
    assert (led.day(TUE).target, led.day(TUE).delta) == (h(7), -h(7))
    week = led.period(led.week_days(MON))
    assert (week.credited, week.target) == (h(21), h(28))


@pytest.mark.parametrize(
    ("sessions", "kw", "day", "diff", "week"),
    [
        (
            [work(MON, 8, 12), *full_week(skip=(MON,))],
            {
                "absences": [absence(MON, AbsenceKind.BUEROTAG)],
                "bookings": [Booking(date=MON, minutes=180)],
            },
            MON,
            -h(1),
            -h(1),
        ),
        (
            [work(MON, 8, 12), einsatz(MON, 18, 19, employer_credit_minutes=60)],
            {
                "absences": [absence(MON, AbsenceKind.BUEROTAG)],
                "bookings": [Booking(date=MON, minutes=240)],
            },
            MON,
            h(0),
            h(0),
        ),
        (
            [work(MON, 8, (15, 40))],
            {"bookings": [Booking(date=MON, minutes=420)]},
            MON,
            -h(0, 40),
            -h(0, 40),
        ),
        (
            [
                work(MON, 8, (15, 15)),
                work(TUE, 8, 15),
                work(WED, 8, (14, 45)),
                work(THU, 8, 15),
                work(FRI, 8, 15),
            ],
            {
                "bookings": [
                    Booking(date=MON, minutes=420),
                    Booking(date=TUE, minutes=405),
                    Booking(date=WED, minutes=420),
                ]
            },
            THU,
            None,
            -h(0, 15),
        ),
    ],
)
def test_the_booked_difference_counts_only_booked_days(sessions, kw, day, diff, week):
    led = ledger(sessions, **kw)

    assert led.day(day).diff == diff
    assert led.booked_diff(led.week_days(day)) == week


def test_booked_diff_total_runs_from_the_start_date():
    led = ledger(
        [work(MON, 8, (15, 30)), work(date(2026, 12, 14), 8, 15)],
        bookings=[
            Booking(date=date(2026, 12, 3), minutes=60),
            Booking(date=MON, minutes=420),
            Booking(date=date(2026, 12, 14), minutes=450),
            Booking(date=date(2026, 12, 15), minutes=420),
        ],
    )
    assert led.booked_diff_total() == h(7)


def test_week_runs_monday_to_sunday_and_sums_credited_time():
    led = ledger(
        [
            work(date(2026, 12, 6), 8, 12),
            work(MON, 8, 15),
            work(TUE, 8, 12),
            work(date(2026, 12, 14), 8, 15),
        ]
    )
    week = led.period(led.week_days(WED))
    assert week.worked == h(11)
    assert week.credited == h(11)
    assert week.target == h(35)
    assert week.delta == -h(24)


def test_month_sums_the_calendar_month():
    led = ledger(
        [work(date(2026, 11, 30), 8, 11), work(MON, 8, 15)],
        holidays=frozenset({date(2026, 12, 25), date(2026, 12, 26)}),
    )
    month = led.month(date(2026, 12, 15))
    assert month.worked == h(7)
    assert month.target == h(154)
