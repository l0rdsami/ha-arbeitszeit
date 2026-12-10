"""The learner's compact JSON form (PR 9 review finding 4)."""

import json
from datetime import UTC, datetime, timedelta

from custom_components.arbeitszeit.core.detection import (
    HISTORY_CAP,
    Calibration,
    LearnerState,
)
from custom_components.arbeitszeit.core.learner_codec import decode, encode

T0 = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)


def series(count, start_w=40.0, step_min=1):
    """One reading per `step_min` minutes with watts in 0.1 W steps."""
    return tuple(
        (T0 + timedelta(minutes=i * step_min), start_w + (i % 37) / 10)
        for i in range(count)
    )


def full_state():
    calib = Calibration(
        base_w=61.5,
        sleep_delta_w=93.0,
        monitors_w=115.0,
        pc_use_w=336.5,
        pc_use_p1_w=300.0,
        laptop_sleep_max_w=253.0,
        laptop_inputs={"S1": "0x11", "S2": "0x0f"},
        unusable_monitors=frozenset({"S3"}),
    )
    learner = LearnerState(
        desk_free_since=T0,
        last_at=T0 + timedelta(minutes=5),
        quiet=(41.0, 41.5, 42.0),
        quiet_off=(True, False, True),
        provisional_base=41.0,
        provisional_off=(41.2, 41.4),
        step_total=20.5,
        pinned_warned=True,
        off_samples=series(50),
        sleep_samples=series(40, 134.0),
        monitors=(115.0, 114.5),
        pc_use=series(30, 336.0),
        laptop_sleep=series(20, 250.0),
    )
    return calib, learner


def test_a_full_state_survives_the_round_trip():
    calib, learner = full_state()

    assert decode(encode(calib, learner)) == (calib, learner)


def test_the_default_state_survives_the_round_trip():
    calib, learner = Calibration(), LearnerState()

    assert decode(encode(calib, learner)) == (calib, learner)


def test_the_encoded_form_is_plain_json():
    encoded = encode(*full_state())

    assert json.loads(json.dumps(encoded)) == encoded


def test_a_full_history_stays_compact():
    """Four histories at the cap: a few hundred kB, not several MB.

    Tried with a tenth of the cap and a tenth of the budget (it grows linearly), so
    the test takes milliseconds instead of a sixth of a second.
    """
    calib, _ = full_state()
    count = HISTORY_CAP // 10
    learner = LearnerState(
        off_samples=series(count),
        sleep_samples=series(count, 134.0),
        pc_use=series(count, 336.0),
        laptop_sleep=series(count, 250.0),
    )

    size = len(json.dumps(encode(calib, learner)))

    assert size < 80_000
    assert decode(encode(calib, learner))[1] == learner


def test_readings_are_kept_to_a_tenth_of_a_watt():
    calib = Calibration()
    learner = LearnerState(off_samples=((T0, 41.23),), monitors=(115.04,))

    _, back = decode(encode(calib, learner))

    assert back.off_samples == ((T0, 41.2),)
    assert back.monitors == (115.0,)


def test_garbage_decodes_to_the_defaults():
    for data in ({}, {"garbage": True}, {"base_w": "x"}, {"off_samples": [[1]]}):
        assert decode(data) == (Calibration(), LearnerState())


def test_irregular_gaps_between_samples_are_kept():
    learner = LearnerState(
        off_samples=(
            (T0, 41.0),
            (T0 + timedelta(minutes=1), 41.1),
            (T0 + timedelta(hours=7), 41.2),
        )
    )

    assert decode(encode(Calibration(), learner))[1] == learner
