from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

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
    overlapping,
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
        ("7.3", 438),
        ("0.333", 20),
        (" 7:15 ", 435),
        ("12:00", 720),
        (",5", 30),
        (".5", 30),
        (",25", 15),
    ],
)
def test_hours_are_parsed_to_minutes(text, minutes):
    assert parse_hours(text) == minutes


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
        parse_hours(text)
    assert err.value.key == "invalid_hours"


@pytest.mark.parametrize("text", ["-1", "-0:30", "-7,25"])
def test_negative_hours_are_rejected_unless_allowed(text):
    with pytest.raises(ValidationError) as err:
        parse_hours(text)
    assert err.value.key == "negative_hours"


def test_end_must_be_after_start():
    check_times(at(8), at(12))
    check_times(at(8), None)
    for end in (at(8), at(7, 59)):
        with pytest.raises(ValidationError) as err:
            check_times(at(8), end)
        assert err.value.key == "end_before_start"


@pytest.mark.parametrize(
    ("start", "end", "overlaps"),
    [
        (at(7), at(8), False),
        (at(12), at(13), False),
        (at(7), at(8, 1), True),
        (at(11, 59), at(13), True),
        (at(9), at(10), True),
        (at(7), at(13), True),
        (at(8), at(12), True),
        (at(13), None, False),
        (at(11), None, True),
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


@pytest.mark.parametrize(("seconds", "found"), [(15, 0), (60, 1)])
def test_two_running_sessions_overlap_from_one_minute_on(seconds, found):
    started = datetime(2026, 12, 7, 10, tzinfo=UTC)
    running = Session("e", SessionKind.EINSATZ, started)
    entered = Session("w", SessionKind.WORK, started - timedelta(hours=1))
    now = started + timedelta(seconds=seconds)

    assert len(overlapping([running], entered, "w", now)) == found


def test_an_overlap_across_the_spring_clock_change_is_measured_in_real_time():
    berlin = ZoneInfo("Europe/Berlin")

    def at(hour, minute, second=0):
        return datetime(2026, 3, 29, hour, minute, second, tzinfo=berlin)

    other = Session("w", SessionKind.WORK, at(1, 0), at(3, 0, 20))
    entered = Session("e", SessionKind.EINSATZ, at(1, 59, 50), at(3, 30))

    assert overlapping([other], entered, None, at(4, 0)) == []
