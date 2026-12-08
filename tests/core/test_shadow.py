"""Shadow-mode review rules and report (IMPLEMENTATION §5.5), pure."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from custom_components.arbeitszeit.core.model import (
    Break,
    BreakStatus,
    ReviewStatus,
    Session,
    SessionKind,
    SessionSource,
    ShadowSession,
)
from custom_components.arbeitszeit.core.shadow import (
    confirm,
    correct,
    reject,
    report,
    review_text,
)
from custom_components.arbeitszeit.core.validation import ValidationError

from .tracker_sim import TZ, t

AT = t(17, 0)


def detected(start=(8, 2), end=(12, 0), breaks=(), **extra):
    """A detected session on Mon 7 Dec 2026, local times."""
    return ShadowSession(
        session=Session(
            id="sh1",
            kind=SessionKind.WORK,
            start=t(*start),
            end=t(*end) if end else None,
            source=SessionSource.DETECTED,
            breaks=[
                Break(f"b{i}", t(*a), t(*b), BreakStatus.PENDING)
                for i, (a, b) in enumerate(breaks)
            ],
        ),
        **{"cause": "auto", **extra},
    )


# -- confirm ----------------------------------------------------------------------


def test_confirm_gives_a_real_session_with_identical_times():
    shadow, session = confirm(detected(), "real1", AT)

    assert session.id == "real1"
    assert (session.kind, session.source) == (SessionKind.WORK, SessionSource.DETECTED)
    assert (session.start, session.end) == (t(8, 2), t(12, 0))
    assert session.breaks == []
    assert shadow.review is ReviewStatus.CONFIRMED
    assert shadow.result_id == "real1"
    assert shadow.reviewed_at == AT
    assert (shadow.start_deviation_s, shadow.end_deviation_s) == (0, 0)
    assert shadow.session == detected().session  # the detection is kept as it was


def test_confirm_deducts_the_breaks_the_review_text_showed():
    _, session = confirm(detected(breaks=[((10, 0), (10, 30))]), "real1", AT)

    assert [(b.start, b.end, b.status) for b in session.breaks] == [
        (t(10, 0), t(10, 30), BreakStatus.DEDUCTED)
    ]


# -- correct ----------------------------------------------------------------------


def test_correct_the_end_records_the_deviation():
    shadow, session = correct(detected(), "real1", AT, None, t(12, 5))

    assert (session.start, session.end) == (t(8, 2), t(12, 5))
    assert session.source is SessionSource.EDITED
    assert shadow.review is ReviewStatus.CORRECTED
    assert (shadow.start_deviation_s, shadow.end_deviation_s) == (0, 300)
    assert shadow.result_id == "real1"


def test_correct_the_start_earlier_is_a_negative_deviation():
    shadow, session = correct(detected(), "real1", AT, t(7, 52), None)

    assert session.start == t(7, 52)
    assert (shadow.start_deviation_s, shadow.end_deviation_s) == (-600, 0)


def test_correct_keeps_only_the_breaks_inside_the_new_span():
    shadow = detected(breaks=[((9, 0), (9, 10)), ((11, 40), (11, 50))])

    _, session = correct(shadow, "real1", AT, None, t(11, 30))

    assert [(b.start, b.end) for b in session.breaks] == [(t(9, 0), t(9, 10))]
    assert {b.status for b in session.breaks} == {BreakStatus.DEDUCTED}


def test_correct_needs_a_change():
    with pytest.raises(ValidationError) as err:
        correct(detected(), "real1", AT, None, None)
    assert err.value.key == "nothing_to_change"


def test_correct_with_the_end_before_the_start_is_refused():
    with pytest.raises(ValidationError) as err:
        correct(detected(), "real1", AT, None, t(8, 0))
    assert err.value.key == "end_before_start"


def test_correct_works_on_times_given_in_another_zone():
    utc_end = t(12, 5).astimezone(UTC)

    shadow, session = correct(detected(), "real1", AT, None, utc_end)

    assert shadow.end_deviation_s == 300
    assert session.end == t(12, 5)


# -- reject -------------------------------------------------------------------------


def test_reject_marks_the_detection_and_makes_no_session():
    shadow = reject(detected(), AT)

    assert shadow.review is ReviewStatus.REJECTED
    assert shadow.reviewed_at == AT
    assert shadow.result_id is None
    assert (shadow.start_deviation_s, shadow.end_deviation_s) == (None, None)


# -- guards -------------------------------------------------------------------------


@pytest.mark.parametrize("review", [ReviewStatus.CONFIRMED, ReviewStatus.REJECTED])
def test_a_reviewed_detection_cannot_be_reviewed_again(review):
    done = detected(review=review)
    for act in (
        lambda: confirm(done, "x", AT),
        lambda: correct(done, "x", AT, None, t(12, 5)),
        lambda: reject(done, AT),
    ):
        with pytest.raises(ValidationError) as err:
            act()
        assert err.value.key == "shadow_already_reviewed"


def test_a_running_detection_cannot_be_reviewed():
    running = detected(end=None)
    for act in (
        lambda: confirm(running, "x", AT),
        lambda: correct(running, "x", AT, None, t(12, 5)),
        lambda: reject(running, AT),
    ):
        with pytest.raises(ValidationError) as err:
            act()
        assert err.value.key == "shadow_still_open"


# -- the review text ------------------------------------------------------------------


def test_review_text_names_the_times_and_the_breaks():
    text = review_text(detected(breaks=[((10, 0), (10, 30))]), TZ)

    assert text == "Erkannt: Mo 08:02–12:00 (Weg 10:00–10:30). Stimmt das?"


def test_review_text_lists_several_breaks_and_omits_none():
    two = detected(breaks=[((9, 0), (9, 10)), ((10, 0), (10, 30))])
    assert review_text(two, TZ) == (
        "Erkannt: Mo 08:02–12:00 (Weg 09:00–09:10, 10:00–10:30). Stimmt das?"
    )
    assert review_text(detected(), TZ) == "Erkannt: Mo 08:02–12:00. Stimmt das?"


def test_review_text_uses_local_time_whatever_the_zone_of_the_value():
    shadow = detected()
    utc_session = replace(
        shadow.session,
        start=shadow.session.start.astimezone(UTC),
        end=shadow.session.end.astimezone(UTC),
    )

    text = review_text(replace(shadow, session=utc_session), TZ)

    assert text == "Erkannt: Mo 08:02–12:00. Stimmt das?"


# -- report ---------------------------------------------------------------------------

DAY = date(2026, 12, 7)


def reviewed(review, start_dev=None, end_dev=None, cause="auto", at=(8, 0)):
    return detected(
        start=at,
        end=(at[0], at[1] + 30),
        review=review,
        cause=cause,
        start_deviation_s=start_dev,
        end_deviation_s=end_dev,
    )


def test_an_empty_report_is_zero_without_averages():
    result = report([], [], DAY, DAY, TZ)

    assert (result.confirmed, result.corrected, result.rejected) == (0, 0, 0)
    assert (result.pending, result.missed) == (0, 0)
    assert result.average_start_deviation_min is None
    assert result.average_end_deviation_min is None
    assert result.false_positive_causes == {}


def test_report_counts_averages_and_causes():
    shadows = [
        reviewed(ReviewStatus.CONFIRMED, 0, 0),
        reviewed(ReviewStatus.CORRECTED, -60, 300),
        reviewed(ReviewStatus.REJECTED, cause="auto"),
        reviewed(ReviewStatus.REJECTED, cause="auto"),
        reviewed(ReviewStatus.REJECTED, cause="pc"),
        reviewed(ReviewStatus.PENDING),
    ]

    result = report(shadows, [], DAY, DAY, TZ)

    assert (result.confirmed, result.corrected, result.rejected) == (1, 1, 3)
    assert result.pending == 1
    # confirmed counts as 0 deviation: (0 - 60) / 2 s and (0 + 300) / 2 s
    assert result.average_start_deviation_min == pytest.approx(-0.5)
    assert result.average_end_deviation_min == pytest.approx(2.5)
    assert result.false_positive_causes == {"auto": 2, "pc": 1}


def test_report_selects_by_the_local_start_day():
    late = replace(
        reviewed(ReviewStatus.CONFIRMED, 0, 0),
        session=replace(
            reviewed(ReviewStatus.CONFIRMED, 0, 0).session,
            start=datetime(2026, 12, 6, 23, 30, tzinfo=UTC),  # 00:30 local on the 7th
            end=datetime(2026, 12, 7, 0, 30, tzinfo=UTC),
        ),
    )

    assert report([late], [], DAY, DAY, TZ).confirmed == 1
    assert (
        report(
            [late], [], DAY - timedelta(days=1), DAY - timedelta(days=1), TZ
        ).confirmed
        == 0
    )


def test_report_counts_missed_detections_in_range_by_local_day():
    missed = [t(14, 0), datetime(2026, 12, 8, 9, 0, tzinfo=TZ)]

    assert report([], missed, DAY, DAY, TZ).missed == 1
    assert report([], missed, DAY, date(2026, 12, 8), TZ).missed == 2
