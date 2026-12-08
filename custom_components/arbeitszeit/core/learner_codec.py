"""Compact JSON form of the learned calibration and its sample histories.

Pure. STUB: behaviour follows with the tests.
"""

from __future__ import annotations

from typing import Any

from .detection import Calibration, LearnerState


def encode(calib: Calibration, learner: LearnerState) -> dict[str, Any]:
    return {}


def decode(data: dict[str, Any]) -> tuple[Calibration, LearnerState]:
    return Calibration(), LearnerState()
