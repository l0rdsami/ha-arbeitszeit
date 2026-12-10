"""Compact JSON form of the learned calibration and its sample histories.

Pure. The histories of `LearnerState` are capped at `HISTORY_CAP` (20 000)
samples each. Samples come at most once a minute and only while the desk is
free, so 20 000 are about 14 days at the very most (one sample every minute round
the clock) and usually more: that is the effective window of the 30-day
`sleep_delta` and `pc_use` statistics. Written as `[time, watt]` pairs they would
be several MB, so a history is stored as two flat integer lists: the gaps in
seconds between the samples (the first one absolute, as epoch seconds) and the
power in tenths of a watt. All power values are kept to 0.1 W; that is below
what the sensors resolve.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .detection import Calibration, LearnerState

if TYPE_CHECKING:
    from collections.abc import Sequence

VERSION = 2
_CALIB_FLOATS = (
    "base_w",
    "sleep_delta_w",
    "monitors_w",
    "pc_use_w",
    "pc_use_p1_w",
    "laptop_sleep_max_w",
)
_HISTORIES = ("off_samples", "sleep_samples", "pc_use", "laptop_sleep")
_SERIES = ("quiet", "provisional_off", "monitors")


# fed by quiet samples; before version 2 these also took samples while the person
# was away, which can't be told apart afterwards. Dropped like „Neu einlernen“ does
# (the step total and the pin warning belong to the dropped samples); the learned
# values stay.
_QUIET_FED = (
    "quiet",
    "quiet_off",
    "provisional_base",
    "provisional_off",
    "off_samples",
    "sleep_samples",
    "step_total",
    "pinned_warned",
)


def migrate_v1(data: dict[str, Any]) -> dict[str, Any]:
    """Drop the quiet-sample histories, keep the learned values and the rest."""
    held = data.get("learner")
    if not isinstance(held, dict):
        return data
    return {
        **data,
        "version": VERSION,
        "learner": {k: v for k, v in held.items() if k not in _QUIET_FED},
    }


def _tenths(value: float) -> int:
    return round(value * 10)


def _encode_history(samples: Sequence[tuple[datetime, float]]) -> dict[str, Any]:
    gaps: list[int] = []
    previous = 0
    for moment, _ in samples:
        seconds = int(moment.timestamp())
        gaps.append(seconds - previous)
        previous = seconds
    return {"t": gaps, "w": [_tenths(w) for _, w in samples]}


def _decode_history(data: dict[str, Any]) -> tuple[tuple[datetime, float], ...]:
    out: list[tuple[datetime, float]] = []
    seconds = 0
    for gap, tenths in zip(data["t"], data["w"], strict=True):
        seconds += int(gap)
        out.append((datetime.fromtimestamp(seconds, UTC), int(tenths) / 10))
    return tuple(out)


def _encode_moment(moment: datetime | None) -> int | None:
    return None if moment is None else int(moment.timestamp())


def _decode_moment(seconds: int | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(seconds, UTC)


def _scalar(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def encode(calib: Calibration, learner: LearnerState) -> dict[str, Any]:
    """The JSON-able content of the learner file."""
    return {
        "version": VERSION,
        "calibration": {
            **{name: _scalar(getattr(calib, name)) for name in _CALIB_FLOATS},
            "laptop_inputs": dict(calib.laptop_inputs),
            "unusable_monitors": sorted(calib.unusable_monitors),
        },
        "learner": {
            "desk_free_since": _encode_moment(learner.desk_free_since),
            "last_at": _encode_moment(learner.last_at),
            "quiet": [_tenths(x) for x in learner.quiet],
            "quiet_off": [int(x) for x in learner.quiet_off],
            "provisional_base": _scalar(learner.provisional_base),
            "provisional_off": [_tenths(x) for x in learner.provisional_off],
            "step_total": _scalar(learner.step_total),
            "pinned_warned": learner.pinned_warned,
            "monitors": [_tenths(x) for x in learner.monitors],
            **{name: _encode_history(getattr(learner, name)) for name in _HISTORIES},
        },
    }


def decode(data: dict[str, Any]) -> tuple[Calibration, LearnerState]:
    """Inverse of `encode`; anything unusable gives the defaults, never an error."""
    try:
        return _decode(data)
    except KeyError, TypeError, ValueError, AttributeError, OverflowError, OSError:
        return Calibration(), LearnerState()


def _decode(data: dict[str, Any]) -> tuple[Calibration, LearnerState]:
    stored = data.get("calibration")
    held = data.get("learner")
    if not isinstance(stored, dict) or not isinstance(held, dict):
        return Calibration(), LearnerState()
    defaults = Calibration()
    calib = Calibration(
        **{
            name: _float(stored.get(name), getattr(defaults, name))
            for name in _CALIB_FLOATS
        },
        laptop_inputs={
            str(k): str(v) for k, v in stored.get("laptop_inputs", {}).items()
        },
        unusable_monitors=frozenset(map(str, stored.get("unusable_monitors", ()))),
    )
    series = {name: tuple(int(x) / 10 for x in held.get(name, ())) for name in _SERIES}
    learner = LearnerState(
        desk_free_since=_decode_moment(held.get("desk_free_since")),
        last_at=_decode_moment(held.get("last_at")),
        quiet=series["quiet"],
        quiet_off=tuple(bool(x) for x in held.get("quiet_off", ())),
        provisional_base=_float(held.get("provisional_base"), None),
        provisional_off=series["provisional_off"],
        step_total=_float(held.get("step_total"), 0.0) or 0.0,
        pinned_warned=bool(held.get("pinned_warned", False)),
        monitors=series["monitors"],
        **{name: _decode_history(held[name]) for name in _HISTORIES if name in held},
    )
    return calib, learner


def _float(value: Any, default: float | None) -> float | None:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"not a number: {value!r}")
    return float(value)
