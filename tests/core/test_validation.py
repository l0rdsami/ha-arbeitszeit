"""Rules for manual edits (IMPLEMENTATION §7.2, §9 row 4); hand-written values.

Dates (2026): Mo 7 Dec, Di 8, Mi 9, Do 10, Fr 11, Sa 12, So 13 Dec.
"""

from datetime import UTC, date, datetime

import pytest

from custom_components.arbeitszeit.core.model import (
    AbsenceKind,
    Schedule,
    Session,
    SessionKind,
)
from custom_components.arbeitszeit.core.validation import (
    ValidationError,
    check_no_overlap,
    check_times,
    parse_hours,
    split_absence_days,
)

STANDARD = Schedule(
    valid_from=date(2026, 1, 1), minutes=(420, 420, 420, 420, 420, 0, 0)
)


def at(hour, minute=0, day=7):
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


def session(sid, start, end, kind=SessionKind.WORK):
    return Session(id=sid, kind=kind, start=start, end=end)


@pytest.mark.parametrize(
    ("text", "minutes"),
    [
        ("7:15", 435),
        ("7,25", 435),
        ("7.25", 435),
        ("7", 420),
        ("0", 0),
        ("0:30", 30),
        ("1,5", 90),
        ("7.3", 438),  # 7.3 h = 438 min exactly
        ("0.333", 20),  # 19.98 min, rounded to the nearest minute
        (" 7:15 ", 435),
        ("12:00", 720),
    ],
)
def test_hours_are_parsed_to_minutes(text, minutes):
    assert parse_hours(text) == minutes


@pytest.mark.parametrize(
    ("text", "minutes"),
    [("-0:30", -30), ("+2:00", 120), ("-1,5", -90), ("2", 120)],
)
def test_signed_hours_are_parsed_when_negative_is_allowed(text, minutes):
    assert parse_hours(text, allow_negative=True) == minutes


@pytest.mark.parametrize(("text", "minutes"), [(",5", 30), (".5", 30), (",25", 15)])
def test_hours_without_a_leading_digit_are_parsed(text, minutes):
    assert parse_hours(text) == minutes


def test_a_signed_fraction_without_a_leading_digit_is_parsed():
    assert parse_hours("-,5", allow_negative=True) == -30
    assert parse_hours("+.5", allow_negative=True) == 30


@pytest.mark.parametrize(
    "text",
    [
        "abc",
        "",
        "  ",
        "7:",
        ":30",
        "7:5",
        "12:60",
        "1.2.3",
        "7,2,5",
        "7h",
        ",",
        ".",
        "-",
    ],
)
def test_unparseable_hours_are_rejected(text):
    with pytest.raises(ValidationError) as err:
        parse_hours(text, allow_negative=True)
    assert err.value.key == "invalid_hours"


@pytest.mark.parametrize("text", ["-1", "-0:30", "-7,25"])
def test_negative_hours_are_rejected_unless_allowed(text):
    with pytest.raises(ValidationError) as err:
        parse_hours(text)
    assert err.value.key == "negative_hours"


def test_end_must_be_after_start():
    check_times(at(8), at(12))
    check_times(at(8), None)  # open session
    for end in (at(8), at(7, 59)):
        with pytest.raises(ValidationError) as err:
            check_times(at(8), end)
        assert err.value.key == "end_before_start"


@pytest.mark.parametrize(
    ("start", "end", "overlaps"),
    [
        (at(7), at(8), False),  # ends exactly where the other starts
        (at(12), at(13), False),  # starts exactly where the other ends
        (at(7), at(8, 1), True),  # one minute inside
        (at(11, 59), at(13), True),
        (at(9), at(10), True),  # fully inside
        (at(7), at(13), True),  # fully around
        (at(8), at(12), True),  # identical
        (at(13), None, False),  # open start after the other ended
        (at(11), None, True),  # open start inside
    ],
)
def test_overlap_with_an_existing_session(start, end, overlaps):
    existing = [session("a", at(8), at(12))]
    if overlaps:
        with pytest.raises(ValidationError) as err:
            check_no_overlap(existing, SessionKind.WORK, start, end)
        assert err.value.key == "session_overlap"
    else:
        check_no_overlap(existing, SessionKind.WORK, start, end)


def test_an_open_session_blocks_everything_after_its_start():
    existing = [session("open", at(8), None)]
    with pytest.raises(ValidationError):
        check_no_overlap(existing, SessionKind.WORK, at(15), at(16))
    check_no_overlap(existing, SessionKind.WORK, at(6), at(8))


def test_the_edited_session_does_not_overlap_itself():
    existing = [session("a", at(8), at(12))]
    check_no_overlap(existing, SessionKind.WORK, at(9), at(13), ignore_id="a")


def test_only_sessions_of_the_same_kind_overlap():
    existing = [session("call", at(8), at(12), SessionKind.EINSATZ)]
    check_no_overlap(existing, SessionKind.WORK, at(9), at(10))
    with pytest.raises(ValidationError):
        check_no_overlap(existing, SessionKind.EINSATZ, at(9), at(10))


def test_a_range_skips_free_days_and_holidays():
    # Mon 4 - Sun 10 Jan 2027, Wed 6 Jan is a holiday
    bookable, skipped = split_absence_days(
        date(2027, 1, 4),
        date(2027, 1, 10),
        [STANDARD],
        frozenset({date(2027, 1, 6)}),
    )
    assert bookable == [
        date(2027, 1, 4),
        date(2027, 1, 5),
        date(2027, 1, 7),
        date(2027, 1, 8),
    ]
    assert skipped == [date(2027, 1, 6), date(2027, 1, 9), date(2027, 1, 10)]


def test_a_single_day_range_is_allowed_and_a_reversed_one_is_not():
    bookable, skipped = split_absence_days(
        date(2026, 12, 7), date(2026, 12, 7), [STANDARD], frozenset()
    )
    assert (bookable, skipped) == ([date(2026, 12, 7)], [])
    with pytest.raises(ValidationError) as err:
        split_absence_days(
            date(2026, 12, 8), date(2026, 12, 7), [STANDARD], frozenset()
        )
    assert err.value.key == "range_end_before_start"


def test_a_buerotag_range_keeps_weekends_and_holidays():
    # Fri 8 - Mon 11 Jan 2027 with Fri 8 Jan a holiday: a Bürotag is a day on which
    # you worked from the office, whatever the calendar says
    bookable, skipped = split_absence_days(
        date(2027, 1, 8),
        date(2027, 1, 11),
        [STANDARD],
        frozenset({date(2027, 1, 8)}),
        AbsenceKind.BUEROTAG,
    )
    assert bookable == [
        date(2027, 1, 8),
        date(2027, 1, 9),
        date(2027, 1, 10),
        date(2027, 1, 11),
    ]
    assert skipped == []


def test_other_kinds_still_skip_free_days_when_the_kind_is_given():
    bookable, skipped = split_absence_days(
        date(2027, 1, 8),
        date(2027, 1, 11),
        [STANDARD],
        frozenset({date(2027, 1, 8)}),
        AbsenceKind.URLAUB,
    )
    assert bookable == [date(2027, 1, 11)]
    assert skipped == [date(2027, 1, 8), date(2027, 1, 9), date(2027, 1, 10)]
