"""Target hours per date: schedules, holidays, absences (IMPLEMENTATION §4)."""

from datetime import date

import pytest

from custom_components.arbeitszeit.core.model import AbsenceKind, Schedule
from custom_components.arbeitszeit.core.schedule import (
    resolve_holidays,
    scheduled_minutes,
    target_minutes,
)

# Mo-Fr 7:00 h = 420 min
STANDARD = Schedule(
    valid_from=date(2026, 1, 1), minutes=(420, 420, 420, 420, 420, 0, 0)
)
# Mo-Do 8:45 h = 525 min, Friday free, from 1 March 2026
FOUR_DAYS = Schedule(valid_from=date(2026, 3, 1), minutes=(525, 525, 525, 525, 0, 0, 0))

MON = date(2026, 12, 7)
FRI = date(2026, 12, 11)
SAT = date(2026, 12, 12)

# Shape of the feiertage-api.de response (?nur_land=BY)
PAYLOAD_2026 = {
    "Neujahrstag": {"datum": "2026-01-01", "hinweis": ""},
    "Augsburger Friedensfest": {
        "datum": "2026-08-08",
        "hinweis": "Gilt nur in Augsburg",
    },
    "Mariä Himmelfahrt": {
        "datum": "2026-08-15",
        "hinweis": "Gilt nur in Gemeinden mit überwiegend katholischer Bevölkerung",
    },
    "Buß- und Bettag": {
        "datum": "2026-11-18",
        "hinweis": "Kein gesetzlicher Feiertag",
    },
}
# The integration fetches one payload per year: {year: payload}
PAYLOAD = {2026: PAYLOAD_2026}


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (MON, 420),
        (FRI, 420),
        (SAT, 0),
        (date(2026, 12, 13), 0),
    ],
)
def test_scheduled_minutes_follow_the_weekday(day, expected):
    assert scheduled_minutes(day, [STANDARD]) == expected


def test_no_schedule_valid_yet_means_zero():
    assert scheduled_minutes(date(2025, 12, 31), [STANDARD]) == 0


def test_schedule_change_applies_from_its_date_on():
    schedules = [STANDARD, FOUR_DAYS]
    # Fri 27 Feb: still the old week; Mon 2 Mar and Fri 6 Mar: the new one.
    assert scheduled_minutes(date(2026, 2, 27), schedules) == 420
    assert scheduled_minutes(date(2026, 3, 2), schedules) == 525
    assert scheduled_minutes(date(2026, 3, 6), schedules) == 0


def test_schedule_order_in_the_list_does_not_matter():
    assert scheduled_minutes(date(2026, 3, 2), [FOUR_DAYS, STANDARD]) == 525


def test_holiday_sets_target_to_zero():
    assert target_minutes(FRI, [STANDARD], holidays=frozenset({FRI})) == 0


@pytest.mark.parametrize(
    "kind", [AbsenceKind.URLAUB, AbsenceKind.KRANK, AbsenceKind.SONSTIGES]
)
def test_full_day_absences_set_target_to_zero(kind):
    assert target_minutes(MON, [STANDARD], absence=kind) == 0


def test_buerotag_sets_target_to_zero():
    assert target_minutes(MON, [STANDARD], absence=AbsenceKind.BUEROTAG) == 0


def test_gleittag_keeps_the_target():
    assert target_minutes(MON, [STANDARD], absence=AbsenceKind.GLEITTAG) == 420


def test_plain_workday_and_weekend_targets():
    assert target_minutes(MON, [STANDARD]) == 420
    assert target_minutes(SAT, [STANDARD]) == 0


def test_regional_holidays_default_switches_for_bavaria():
    holidays = resolve_holidays(PAYLOAD, None)
    assert date(2026, 1, 1) in holidays  # national
    assert date(2026, 8, 15) in holidays  # Mariä Himmelfahrt: on
    assert date(2026, 8, 8) not in holidays  # Friedensfest: off
    assert date(2026, 11, 18) not in holidays  # Buß- und Bettag: off


def test_buss_und_bettag_is_a_normal_workday_by_default():
    holidays = resolve_holidays(PAYLOAD, None)
    assert target_minutes(date(2026, 11, 18), [STANDARD], holidays=holidays) == 420


def test_holiday_switches_can_be_overridden():
    holidays = resolve_holidays(
        PAYLOAD, None, overrides={"Buß- und Bettag": True, "Mariä Himmelfahrt": False}
    )
    assert date(2026, 11, 18) in holidays
    assert date(2026, 8, 15) not in holidays
    assert target_minutes(date(2026, 11, 18), [STANDARD], holidays=holidays) == 0


def test_unreachable_api_falls_back_to_cached_holidays():
    holidays = resolve_holidays(None, PAYLOAD)
    assert date(2026, 1, 1) in holidays
    assert date(2026, 8, 15) in holidays


def test_fresh_data_wins_over_the_cache_for_the_same_year():
    fresh = {2026: {"Neujahrstag": {"datum": "2026-01-01", "hinweis": ""}}}
    assert resolve_holidays(fresh, PAYLOAD) == frozenset({date(2026, 1, 1)})


def test_sl20_fresh_next_year_and_cached_this_year_are_both_used():
    fresh = {2027: {"Neujahrstag": {"datum": "2027-01-01", "hinweis": ""}}}
    holidays = resolve_holidays(fresh, PAYLOAD)
    assert date(2027, 1, 1) in holidays
    assert date(2026, 1, 1) in holidays
    assert date(2026, 8, 15) in holidays


@pytest.mark.parametrize("empty", [{}, {2026: {}}])
def test_empty_payload_counts_as_a_failed_fetch(empty):
    holidays = resolve_holidays(empty, PAYLOAD)
    assert date(2026, 1, 1) in holidays


def test_no_data_at_all_means_no_holidays():
    assert resolve_holidays(None, None) == frozenset()
    assert resolve_holidays({}, {2026: {}}) == frozenset()
