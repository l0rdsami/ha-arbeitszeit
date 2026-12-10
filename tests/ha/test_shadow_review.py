"""PR 10: reviewing detected sessions (IMPLEMENTATION §5.5).

`arbeitszeit.review_shadow` is what the review notification's actions call:
„Stimmt“ = confirm, „Korrigieren“ = correct (new start / end), „Stimmt nicht“ =
reject. Open reviews stay answerable later.
"""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from ._detect import (
    at,
    exactly,
    real_sessions,
    run_to,
    setup_detection,
    shadow_sessions,
    simulate_day,
    span,
    utc,
)
from ._helpers import call, hours, state
from ._store_data import KEY


def ids(hass_storage) -> list[str]:
    return [s["id"] for s in shadow_sessions(hass_storage)]


async def review(hass, session_id, decision, **extra):
    return await call(
        hass, "review_shadow", session_id=session_id, decision=decision, **extra
    )


async def test_confirm_creates_a_real_session_with_identical_times(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)

    await review(hass, second, "confirm")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("14:00"), utc("16:00"))
    assert real["kind"] == "work"
    assert real["source"] == "detected"
    assert hours(hass, entry, "today") == pytest.approx(2.0)
    shadow = shadow_sessions(hass_storage)[1]
    assert shadow["review"] == "confirmed"
    assert shadow["result_id"] == real["id"]
    assert (shadow["start_deviation_s"], shadow["end_deviation_s"]) == (0, 0)


async def test_confirming_a_session_with_a_break_deducts_the_break(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    first, _ = exactly(ids(hass_storage), 2)

    await review(hass, first, "confirm")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("08:02"), utc("12:00"))
    assert [(b["start"], b["end"], b["status"]) for b in real["breaks"]] == [
        (utc("10:00"), utc("10:30"), "deducted")
    ]
    # 08:02-12:00 is 3:58, the 0:30 break is deducted: 3:28
    assert hours(hass, entry, "today") == pytest.approx(3 + 28 / 60, abs=1e-3)


async def test_correct_with_a_new_end_creates_the_corrected_session(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)

    result = await review(hass, second, "correct", end="2026-12-07 16:05:00")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("14:00"), utc("16:05"))
    assert real["source"] == "edited"
    assert result["session_id"] == real["id"]
    shadow = shadow_sessions(hass_storage)[1]
    assert shadow["review"] == "corrected"
    # the deviation is recorded: reviewed minus detected
    assert (shadow["start_deviation_s"], shadow["end_deviation_s"]) == (0, 300)
    assert shadow["end"] == utc("16:00")  # the detection itself stays as it was
    assert hours(hass, entry, "today") == pytest.approx(2 + 5 / 60, abs=1e-3)


async def test_correct_with_a_new_start_records_a_negative_deviation(
    hass, hass_storage, freezer
):
    await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)

    await review(hass, second, "correct", start="2026-12-07 13:50:00")

    shadow = shadow_sessions(hass_storage)[1]
    assert (shadow["start_deviation_s"], shadow["end_deviation_s"]) == (-600, 0)


async def test_reject_creates_nothing_and_is_logged_as_a_false_positive(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)

    await review(hass, second, "reject")

    assert real_sessions(hass_storage) == []
    assert hours(hass, entry, "today") == 0.0
    shadow = shadow_sessions(hass_storage)[1]
    assert shadow["review"] == "rejected"
    assert shadow["result_id"] is None
    log = hass_storage[KEY]["data"]["detection_log"]
    assert [e["verdict"] for e in log].count("false_positive") == 1


async def test_a_session_can_only_be_reviewed_once(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)
    await review(hass, second, "reject")

    for decision in ("confirm", "reject"):
        with pytest.raises(ServiceValidationError):
            await review(hass, second, decision)
    assert real_sessions(hass_storage) == []


async def test_an_unknown_session_is_refused(hass, hass_storage, freezer):
    await simulate_day(hass, freezer, until="08:10")
    with pytest.raises(ServiceValidationError):
        await review(hass, "does-not-exist", "confirm")


async def test_a_session_that_is_still_running_cannot_be_reviewed(
    hass, hass_storage, freezer
):
    await simulate_day(hass, freezer, until="09:00")
    (running,) = exactly(shadow_sessions(hass_storage), 1)
    assert running["end"] is None

    with pytest.raises(ServiceValidationError):
        await review(hass, running["id"], "confirm")


async def test_correct_without_any_change_is_refused(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)
    with pytest.raises(ServiceValidationError):
        await review(hass, second, "correct")
    assert shadow_sessions(hass_storage)[1]["review"] == "pending"


async def test_a_confirmation_that_overlaps_a_real_session_is_refused(
    hass, hass_storage, freezer
):
    await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="14:30:00",
        end="15:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError):
        await review(hass, second, "confirm")

    assert shadow_sessions(hass_storage)[1]["review"] == "pending"
    assert len(real_sessions(hass_storage)) == 1


async def test_open_reviews_are_listed_and_stay_answerable_later(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    first, second = exactly(ids(hass_storage), 2)
    listing = state(hass, entry, "shadow_open_reviews")
    assert listing.state == "2"
    assert [r["id"] for r in listing.attributes["sitzungen"]] == [first, second]
    assert listing.attributes["sitzungen"][0]["text"].startswith("Erkannt: Mo 08:02")

    await review(hass, second, "confirm")
    assert state(hass, entry, "shadow_open_reviews").state == "1"

    await run_to(hass, freezer, "2026-12-09 09:00", step=900)  # two days later
    await review(hass, first, "confirm")
    assert state(hass, entry, "shadow_open_reviews").state == "0"
    assert len(real_sessions(hass_storage)) == 2


# -- shadow_report -------------------------------------------------------------


async def three_sessions(hass, freezer):
    """Three short detected sessions: 08:00-08:30, 10:00-10:20, 12:00-12:10."""
    entry = await setup_detection(hass, freezer, power="160.0")
    for when, presence in (
        ("08:00", "on"),
        ("08:30", "off"),
        ("10:00", "on"),
        ("10:20", "off"),
        ("12:00", "on"),
        ("12:10", "off"),
    ):
        await at(hass, freezer, when, presence=presence)
    await run_to(hass, freezer, "13:20")
    return entry


async def test_shadow_report_counts_and_deviations(hass, hass_storage, freezer):
    await three_sessions(hass, freezer)
    a, b, c = exactly(ids(hass_storage), 3)
    assert [span(s) for s in shadow_sessions(hass_storage)] == [
        (utc("08:00"), utc("08:30")),
        (utc("10:00"), utc("10:20")),
        (utc("12:00"), utc("12:10")),
    ]

    await review(hass, a, "confirm")
    await review(hass, b, "correct", end="2026-12-07 10:25:00")
    await review(hass, c, "reject")
    # work the detection missed: nothing detected between 14:00 and 15:00
    await run_to(hass, freezer, "15:30")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="14:00:00",
        end="15:00:00",
        kind="work",
    )

    report = await call(
        hass, "shadow_report", **{"from": "2026-12-07", "to": "2026-12-07"}
    )

    assert report["confirmed"] == 1
    assert report["corrected"] == 1
    assert report["rejected"] == 1
    assert report["pending"] == 0
    assert report["missed"] == 1
    # confirmed counts as 0: (0 + 0) / 2 and (0 + 5) / 2 minutes
    assert report["average_start_deviation_min"] == pytest.approx(0.0)
    assert report["average_end_deviation_min"] == pytest.approx(2.5)
    # the rejected session ended by the unanswered question timing out
    assert report["false_positive_causes"] == {"auto": 1}


async def test_shadow_report_only_covers_the_asked_days(hass, hass_storage, freezer):
    await three_sessions(hass, freezer)

    report = await call(
        hass, "shadow_report", **{"from": "2026-12-08", "to": "2026-12-09"}
    )

    assert (report["confirmed"], report["corrected"], report["rejected"]) == (0, 0, 0)
    assert report["pending"] == report["missed"] == 0
    assert report["average_start_deviation_min"] is None
    assert report["average_end_deviation_min"] is None
    assert report["false_positive_causes"] == {}


async def test_open_reviews_count_as_pending_in_the_report(hass, hass_storage, freezer):
    await three_sessions(hass, freezer)
    report = await call(
        hass, "shadow_report", **{"from": "2026-12-07", "to": "2026-12-07"}
    )
    assert report["pending"] == 3


async def test_a_manual_session_inside_a_detected_one_is_not_a_missed_detection(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer, power="160.0")
    await at(hass, freezer, "08:00", presence="on")
    await at(hass, freezer, "08:30", presence="off")
    await run_to(hass, freezer, "09:40")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:05:00",
        end="08:15:00",
        kind="work",
    )
    report = await call(
        hass, "shadow_report", **{"from": "2026-12-07", "to": "2026-12-07"}
    )
    assert report["missed"] == 0

    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="09:00:00",
        end="09:30:00",
        kind="work",
    )
    report = await call(
        hass, "shadow_report", **{"from": "2026-12-07", "to": "2026-12-07"}
    )
    assert report["missed"] == 1


async def test_a_call_out_added_by_hand_is_no_missed_detection(
    hass, hass_storage, freezer
):
    await setup_detection(hass, freezer)
    await run_to(hass, freezer, "20:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="18:00:00",
        end="19:00:00",
        kind="einsatz",
    )
    report = await call(
        hass, "shadow_report", **{"from": "2026-12-07", "to": "2026-12-07"}
    )
    assert report["missed"] == 0


async def test_correct_refuses_an_end_in_the_future(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)  # the clock stands at 17:10
    _, second = exactly(ids(hass_storage), 2)

    with pytest.raises(ServiceValidationError) as err:
        await review(hass, second, "correct", end="2026-12-07 23:30:00")

    assert err.value.translation_key == "in_future"
    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[1]["review"] == "pending"


async def test_correct_refuses_a_start_in_the_future(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)
    _, second = exactly(ids(hass_storage), 2)

    with pytest.raises(ServiceValidationError) as err:
        await review(
            hass,
            second,
            "correct",
            start="2026-12-07 18:00:00",
            end="2026-12-07 19:00:00",
        )

    assert err.value.translation_key == "in_future"


async def test_correct_clips_a_partly_overlapping_break_to_the_new_span(
    hass, hass_storage, freezer
):
    """The break 10:00-10:30 reaches into a session corrected to start at 10:15."""
    await simulate_day(hass, freezer)
    first, _ = exactly(ids(hass_storage), 2)

    await review(hass, first, "correct", start="2026-12-07 10:15:00")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("10:15"), utc("12:00"))
    assert [(b["start"], b["end"], b["status"]) for b in real["breaks"]] == [
        (utc("10:15"), utc("10:30"), "deducted")
    ]


async def test_correct_drops_a_break_outside_the_new_span(hass, hass_storage, freezer):
    await simulate_day(hass, freezer)
    first, _ = exactly(ids(hass_storage), 2)

    await review(hass, first, "correct", start="2026-12-07 10:45:00")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert real["breaks"] == []
