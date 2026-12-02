"""Per-day / week / month figures, Einsatz credit and balance (IMPLEMENTATION §4).

Every expected value is a hand-calculated constant. Dates (2026):
Mo 7 Dec, Di 8, Mi 9, Do 10, Fr 11, Sa 12, So 13 Dec; Fr 25 Dec = holiday.
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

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
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=TZ)  # everything before is closed
SAT_NOON = datetime(2026, 12, 12, 12, 0, tzinfo=TZ)  # Mon-Fri closed, nothing after
TUE_NOON = datetime(2026, 12, 8, 12, 0, tzinfo=TZ)  # only Monday closed

MON, TUE, WED, THU, FRI, SAT = (date(2026, 12, d) for d in (7, 8, 9, 10, 11, 12))


def h(hours=0, minutes=0):
    return timedelta(hours=hours, minutes=minutes)


def local(day, hour, minute=0):
    """Local wall time as stored: timezone-aware UTC."""
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=TZ).astimezone(
        UTC
    )


_counter = 0


def work(day, start, end, **kw):
    """WORK session on `day` from `start` to `end` (hour or (hour, minute))."""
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
    """Mon-Fri 08:00-15:00 = 7:00 each, so the balance stays 0."""
    days = (MON, TUE, WED, THU, FRI)
    return [work(d, 8, 15) for d in days if d not in kw.get("skip", ())]


# --- S-L1 .. S-L4: working time and Einsatz credit ------------------------


def test_sl1_seven_hours_worked_gives_delta_zero():
    day = ledger([work(MON, 8, 15)]).day(MON)
    assert day.worked == h(7)
    assert day.target == h(7)
    assert day.credited == h(7)
    assert day.delta == h(0)


def test_sl2_einsatz_fills_up_to_the_target():
    day = ledger([work(MON, 8, (14, 30)), einsatz(MON, 18, 20)]).day(MON)
    assert day.einsatz == h(2)
    assert day.credit == h(0, 30)
    assert day.credited == h(7)
    assert day.delta == h(0)


def test_sl3_einsatz_adds_nothing_when_target_is_already_met():
    day = ledger([work(MON, 8, 16), einsatz(MON, 18, 19)]).day(MON)
    assert day.worked == h(8)
    assert day.einsatz == h(1)
    assert day.credit == h(0)
    assert day.delta == h(1)


def test_sl4_holiday_with_einsatz_is_not_credited():
    day = ledger(
        [einsatz(date(2026, 12, 25), 10, 13)], holidays=frozenset({date(2026, 12, 25)})
    ).day(date(2026, 12, 25))
    assert day.target == h(0)
    assert day.einsatz == h(3)
    assert day.credit == h(0)
    assert day.delta == h(0)


# --- S-L5, S-L5b: Bürotag ------------------------------------------------


def test_sl5_buerotag_work_changes_neither_week_nor_balance():
    # Mon is a Bürotag with 2:00 home work, Tue-Fri 7:00 each.
    sessions = [work(MON, 8, 10), *full_week(skip=(MON,))]
    led = ledger(sessions, absences=[absence(MON, AbsenceKind.BUEROTAG)], now=SAT_NOON)
    assert led.day(MON).excluded
    assert led.day(MON).worked == h(2)  # stays visible
    assert led.week(MON).credited == h(28)
    assert led.week(MON).target == h(28)
    assert led.balance() == h(0)


def test_sl5b_buerotag_booked_diff_counts_but_balance_does_not():
    sessions = [work(MON, 8, 12), *full_week(skip=(MON,))]
    led = ledger(
        sessions,
        absences=[absence(MON, AbsenceKind.BUEROTAG)],
        bookings=[Booking(date=MON, minutes=180)],
        now=SAT_NOON,
    )
    assert led.booked_diff(MON) == -h(1)
    assert led.booked_diff_week(MON) == -h(1)
    assert led.balance() == h(0)


# --- S-L6: Gleittag ------------------------------------------------------


def test_sl6_gleittag_costs_the_target_from_the_balance():
    led = ledger(
        [work(d, 8, 15) for d in (TUE, WED, THU, FRI)],
        absences=[absence(MON, AbsenceKind.GLEITTAG)],
        now=SAT_NOON,
    )
    assert led.day(MON).target == h(7)
    assert led.day(MON).delta == -h(7)
    assert led.balance() == -h(7)


# --- S-L7, S-L8: midnight and DST ------------------------------------------


def test_sl7_session_over_midnight_counts_on_both_days():
    led = ledger([work(MON, 22, 2, end_day=TUE)])
    assert led.day(MON).worked == h(2)
    assert led.day(TUE).worked == h(2)


def test_sl8_dst_end_night_counts_real_elapsed_time():
    # Sun 25 Oct 2026: 01:30 CEST (23:30 UTC) to 03:30 CET (02:30 UTC)
    session = Session(
        id="dst",
        kind=SessionKind.WORK,
        start=datetime(2026, 10, 24, 23, 30, tzinfo=UTC),
        end=datetime(2026, 10, 25, 2, 30, tzinfo=UTC),
    )
    assert ledger([session]).day(date(2026, 10, 25)).worked == h(3)


def test_dst_end_day_has_25_hours():
    session = Session(
        id="dst-full",
        kind=SessionKind.WORK,
        start=datetime(2026, 10, 24, 22, 0, tzinfo=UTC),  # Sun 00:00 CEST
        end=datetime(2026, 10, 25, 23, 0, tzinfo=UTC),  # Mon 00:00 CET
    )
    led = ledger([session])
    assert led.day(date(2026, 10, 25)).worked == h(25)
    assert led.day(date(2026, 10, 24)).worked == h(0)
    assert led.day(date(2026, 10, 26)).worked == h(0)


# --- S-L9: schedule change -------------------------------------------------


def test_sl9_schedule_change_moves_the_targets():
    new = Schedule(date(2026, 3, 1), (525, 525, 525, 525, 0, 0, 0))
    led = ledger(schedules=[STANDARD, new], base=BalanceBase(date(2026, 2, 1), 0))
    assert led.day(date(2026, 2, 27)).target == h(7)  # Fri, old model
    assert led.day(date(2026, 3, 2)).target == h(8, 45)  # Mon, new model
    assert led.day(date(2026, 3, 6)).target == h(0)  # Fri, now free


# --- S-L10: balance vs. today ----------------------------------------------


def test_sl10_balance_excludes_today_and_incl_today_adds_it():
    # Mon 8:00 worked (+1:00); Tue is today, session open since 08:00, now 13:00.
    now = datetime(2026, 12, 8, 13, 0, tzinfo=TZ)
    open_today = Session(
        id="open", kind=SessionKind.WORK, start=local(TUE, 8), end=None
    )
    led = ledger(
        [work(MON, 8, 16), open_today],
        now=now,
        base=BalanceBase(MON, 30),
    )
    assert led.day(TUE).worked == h(5)  # open session counts up to now
    assert led.balance() == h(1, 30)  # 0:30 start + 1:00 (Mon)
    assert led.balance_incl_today() == -h(0, 30)  # + (5:00 - 7:00)


def test_balance_ignores_days_before_the_start_date_and_adds_adjustments():
    now = datetime(2026, 12, 8, 12, 0, tzinfo=TZ)  # Tue
    led = ledger(
        [work(date(2026, 12, 4), 8, 10), work(MON, 8, 15)],
        now=now,
        adjustments=[
            Adjustment(id="x1", date=date(2026, 12, 3), minutes=60, reason="old"),
            Adjustment(id="x2", date=MON, minutes=15, reason="fix"),
        ],
    )
    # Mon delta 0 + adjustment 0:15; 4 Dec and the 3 Dec adjustment are before start.
    assert led.balance() == h(0, 15)


# --- S-L11 .. S-L15: Einsatz credit rules ------------------------------------


def test_sl11_crediting_off_gives_no_credit():
    led = ledger([work(MON, 8, (14, 30)), einsatz(MON, 18, 20)], crediting=False)
    day = led.day(MON)
    assert day.credit == h(0)
    assert day.credited == h(6, 30)
    assert day.delta == -h(0, 30)


def test_sl12_call_over_22_oclock_is_displayed_split_but_not_credited_yet():
    led = ledger([einsatz(MON, 20, (23, 30))])
    assert led.day(MON).einsatz == h(2)
    assert led.day(TUE).einsatz == h(1, 30)
    # the user has not picked the credit day yet
    assert led.day(MON).credit == h(0)
    assert led.day(TUE).credit == h(0)


def test_sl12b_einsatz_friday_night_lands_on_saturday_without_credit():
    led = ledger([einsatz(FRI, (22, 30), 1, end_day=SAT)])
    assert led.day(FRI).einsatz == h(0)
    assert led.day(SAT).einsatz == h(2, 30)
    assert led.day(SAT).credit == h(0)  # Saturday target 0


def test_sl13_no_credit_flag_excludes_the_call():
    led = ledger(
        [work(MON, 8, (14, 30)), einsatz(MON, 18, 20, no_credit=True)],
    )
    day = led.day(MON)
    assert day.credited == h(6, 30)
    assert day.delta == -h(0, 30)


def test_sl14_employer_credit_beats_the_cap():
    led = ledger(
        [
            work(MON, 8, (14, 30)),
            einsatz(MON, 18, 20, employer_credit_minutes=60),
        ]
    )
    day = led.day(MON)
    assert day.credit == h(1)
    assert day.credited == h(7, 30)
    assert day.delta == h(0, 30)


def test_sl15_employer_credit_reduces_what_is_left_for_other_calls():
    led = ledger(
        [
            work(MON, 8, 14),
            einsatz(MON, 18, (18, 45), employer_credit_minutes=20),
            einsatz(MON, 20, 21),
        ]
    )
    day = led.day(MON)
    # 0:20 employer + min(1:00, 7:00 - 6:00 - 0:20 = 0:40) = 1:00
    assert day.credit == h(1)
    assert day.credited == h(7)


def test_unconfirmed_einsatz_is_not_credited():
    led = ledger([work(MON, 8, (14, 30)), einsatz(MON, 18, 20, confirmed=False)])
    day = led.day(MON)
    assert day.einsatz == h(2)
    assert day.credit == h(0)
    assert day.delta == -h(0, 30)


# --- S-L16 .. S-L18: bookings ----------------------------------------------


def test_sl16_booked_less_than_tracked_is_negative():
    led = ledger([work(MON, 8, (15, 40))], bookings=[Booking(date=MON, minutes=420)])
    assert led.booked_diff(MON) == -h(0, 40)


def test_sl17_week_diff_only_counts_days_with_a_booking():
    led = ledger(
        [
            work(MON, 8, (15, 15)),  # 7:15
            work(TUE, 8, 15),  # 7:00
            work(WED, 8, (14, 45)),  # 6:45
            work(THU, 8, 15),
            work(FRI, 8, 15),
        ],
        bookings=[
            Booking(date=MON, minutes=420),  # -0:15
            Booking(date=TUE, minutes=405),  # -0:15
            Booking(date=WED, minutes=420),  # +0:15
        ],
    )
    assert led.booked_diff(THU) is None
    assert led.booked_diff_week(MON) == -h(0, 15)


def test_booked_diff_total_runs_from_the_start_date():
    led = ledger(
        [work(MON, 8, (15, 30)), work(date(2026, 12, 14), 8, 15)],
        bookings=[
            Booking(date=date(2026, 12, 3), minutes=60),  # before start: ignored
            Booking(date=MON, minutes=420),  # -0:30
            Booking(date=date(2026, 12, 14), minutes=450),  # +0:30
            Booking(date=date(2026, 12, 15), minutes=420),  # +7:00, nothing worked
        ],
    )
    assert led.booked_diff_total() == h(7)


def test_sl18_bookings_never_change_the_balance():
    sessions = [work(MON, 8, (15, 40))]
    plain = ledger(sessions, now=TUE_NOON)
    booked = ledger(sessions, bookings=[Booking(date=MON, minutes=300)], now=TUE_NOON)
    assert plain.balance() == h(0, 40)
    assert booked.balance() == h(0, 40)


# --- Breaks, periods --------------------------------------------------------


def _with_break(status):
    br = Break(id="b", start=local(MON, 10, 5), end=local(MON, 10, 45), status=status)
    return ledger([work(MON, 8, 16, breaks=[br])]).day(MON).worked


def test_deducted_break_reduces_worked_time():
    assert _with_break(BreakStatus.DEDUCTED) == h(7, 20)


def test_kept_and_pending_breaks_count_as_work():
    assert _with_break(BreakStatus.KEPT) == h(8)
    assert _with_break(BreakStatus.PENDING) == h(8)


def test_week_runs_monday_to_sunday_and_sums_credited_time():
    led = ledger(
        [
            work(date(2026, 12, 6), 8, 12),  # Sunday of the previous week
            work(MON, 8, 15),
            work(TUE, 8, 12),
            work(date(2026, 12, 14), 8, 15),  # next week
        ]
    )
    week = led.week(WED)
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
    # 23 weekdays in Dec 2026, minus Fri 25 Dec = 22 days x 7 h
    assert month.target == h(154)


def test_crossing_call_is_credited_whole_on_the_chosen_day():
    # Mon 20:00 - Tue 01:00 = 5:00 in one piece
    call = einsatz(MON, 20, 1, end_day=TUE, credit_next_day=True)
    led = ledger([call])
    assert led.day(TUE).einsatz == h(5)
    assert led.day(TUE).credit == h(5)
    assert led.day(MON).einsatz == h(0)
    assert led.day(MON).credit == h(0)


def test_crossing_call_can_be_credited_on_the_first_day():
    led = ledger([einsatz(MON, 20, 1, end_day=TUE, credit_next_day=False)])
    assert led.day(MON).einsatz == h(5)
    assert led.day(MON).credit == h(5)
    assert led.day(TUE).credit == h(0)


def test_crossing_call_employer_credit_applies_on_the_chosen_day_only():
    led = ledger(
        [
            einsatz(
                MON,
                20,
                1,
                end_day=TUE,
                credit_next_day=True,
                employer_credit_minutes=30,
            )
        ]
    )
    assert led.day(TUE).credit == h(0, 30)
    assert led.day(MON).credit == h(0)


def test_crossing_calls_without_a_chosen_day_are_listed():
    crossing = einsatz(MON, 20, 1, end_day=TUE)
    inside = einsatz(WED, 18, 20)
    chosen = einsatz(THU, 20, 1, end_day=FRI, credit_next_day=False)
    assert ledger([crossing, inside, chosen]).needs_credit_day() == [crossing]


def test_open_crossing_call_needs_a_day_once_now_is_past_22_oclock():
    open_call = Session(id="open", kind=SessionKind.EINSATZ, start=local(MON, 20))
    before = ledger([open_call], now=datetime(2026, 12, 7, 21, 0, tzinfo=TZ))
    after = ledger([open_call], now=datetime(2026, 12, 7, 23, 0, tzinfo=TZ))
    assert before.needs_credit_day() == []
    assert after.needs_credit_day() == [open_call]


def test_sl12_full_scenario_call_credited_on_the_start_day_up_to_the_cap():
    # Mon 6:00 worked, call Mon 20:00-23:30 (3:30), start day chosen
    led = ledger([work(MON, 8, 14), einsatz(MON, 20, (23, 30), credit_next_day=False)])
    assert led.day(MON).credit == h(1)  # cap: 7:00 - 6:00
    assert led.day(MON).credited == h(7)
    assert led.day(TUE).credit == h(0)
    # once the day is picked, the call counts whole on that day
    assert led.day(MON).einsatz == h(3, 30)
    assert led.day(TUE).einsatz == h(0)


def test_needs_credit_day_skips_calls_that_are_not_credited_anyway():
    waiting = einsatz(MON, 20, 1, end_day=TUE)
    no_credit = einsatz(WED, 20, 1, end_day=THU, no_credit=True)
    unconfirmed = einsatz(THU, 20, 1, end_day=FRI, confirmed=False)
    led = ledger([waiting, no_credit, unconfirmed])
    assert led.needs_credit_day() == [waiting]


def test_start_day_means_the_calendar_day_the_call_started():
    # Mon 23:00 - Tue 22:30 starts on Monday, although its Einsatz day is Tuesday
    on_start_day = ledger(
        [einsatz(MON, 23, (22, 30), end_day=TUE, credit_next_day=False)]
    )
    assert on_start_day.day(MON).credit == h(7)  # capped at the target
    assert on_start_day.day(TUE).credit == h(0)
    next_day = ledger([einsatz(MON, 23, (22, 30), end_day=TUE, credit_next_day=True)])
    assert next_day.day(TUE).credit == h(7)
    assert next_day.day(MON).credit == h(0)
    assert next_day.needs_manual_handling() == []


def test_call_over_more_than_two_calendar_days_needs_manual_handling():
    call = einsatz(MON, 20, 2, end_day=WED, credit_next_day=False)
    led = ledger([call])
    assert led.needs_manual_handling() == [call]
    assert led.needs_credit_day() == []
    for day in (MON, TUE, WED):
        assert led.day(day).credit == h(0)


def test_26_hour_call_is_not_credited_to_one_day():
    # Mon 21:00 - Tue 23:00 crosses two 22:00 marks, so one flag cannot place it
    call = einsatz(MON, 21, 23, end_day=TUE, credit_next_day=False)
    led = ledger([call])
    assert led.needs_manual_handling() == [call]
    assert led.day(MON).credit == h(0)
    assert led.day(TUE).credit == h(0)


def test_buerotag_booked_diff_ignores_employer_credit():
    led = ledger(
        [work(MON, 8, 12), einsatz(MON, 18, 19, employer_credit_minutes=60)],
        absences=[absence(MON, AbsenceKind.BUEROTAG)],
        bookings=[Booking(date=MON, minutes=240)],
    )
    assert led.booked_diff(MON) == h(0)


def test_sl10b_adjustment_dated_today_counts_in_both_balances_once():
    # Tue: 7:00 worked (delta 0), adjustment +2:00 dated today
    now = datetime(2026, 12, 8, 16, 0, tzinfo=TZ)
    led = ledger(
        [work(TUE, 8, 15)],
        now=now,
        base=BalanceBase(TUE, 0),
        adjustments=[Adjustment(id="today", date=TUE, minutes=120, reason="fix")],
    )
    assert led.balance() == h(2)
    assert led.balance_incl_today() == h(2)


# --- PR 6 follow-up: balance start in the future ----------------------------


def test_incl_today_adds_nothing_while_the_balance_start_is_in_the_future():
    # Mon 7 Dec is a workday (target 7:00), nothing worked, but the balance only
    # starts on Tue 8 Dec: neither balance has anything to show yet.
    now = datetime(2026, 12, 7, 12, 0, tzinfo=TZ)
    led = ledger([], now=now, base=BalanceBase(TUE, 0))

    assert led.balance() == h(0)
    assert led.balance_incl_today() == h(0)


def test_incl_today_keeps_the_start_balance_while_the_start_is_in_the_future():
    now = datetime(2026, 12, 7, 12, 0, tzinfo=TZ)
    led = ledger([], now=now, base=BalanceBase(TUE, 90))

    assert led.balance() == h(1, 30)
    assert led.balance_incl_today() == h(1, 30)


def test_incl_today_counts_today_when_the_balance_starts_today():
    now = datetime(2026, 12, 7, 12, 0, tzinfo=TZ)
    led = ledger([work(MON, 8, 11)], now=now, base=BalanceBase(MON, 0))

    assert led.balance() == h(0)
    assert led.balance_incl_today() == -h(4)  # 3:00 worked - 7:00 target
