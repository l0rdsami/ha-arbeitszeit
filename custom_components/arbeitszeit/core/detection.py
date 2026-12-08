"""Detection: raw sensor readings -> tracker signals (IMPLEMENTATION §6).

Pure: no clock, no Home Assistant, no I/O. `evaluate` takes one reading plus the
detection state kept between readings and returns the signals for the tracker.
`learn` keeps the power baseline up to date from quiet / labelled samples.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

from .tracker import Signals

if TYPE_CHECKING:
    from collections.abc import Mapping
    from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class RawSignals:
    """One reading of every configured input; None = missing / unavailable."""

    at: datetime
    presence: bool | None = None
    # one entry per configured tracker, True = home
    laptop_trackers: tuple[bool | None, ...] = ()
    agent_alive: bool | None = None
    pc_online: bool | None = None
    power_w: float | None = None
    # HA states of the Denon main entity and its network player (`_2`)
    denon_state: str | None = None
    denon_music_state: str | None = None
    kvm: str | None = None  # "pc" | "laptop"
    monitors: Mapping[str, str] | None = None  # serial -> input code or "aus"
    person_home: bool | None = None
    einsatz_alarm: bool | None = None
    einsatz_end: bool | None = None
    in_office_zone: bool | None = None


@dataclass(frozen=True)
class DetectionConfig:
    tz: ZoneInfo
    pc_active_w: float = 275.0
    excess_threshold_w: float = 80.0
    amp_w: float = 40.0
    music_w: float = 20.0
    power_window: timedelta = timedelta(minutes=2)
    kvm_debounce: timedelta = timedelta(seconds=60)
    # polls a monitor may be missing from the JSON before it counts as unknown
    monitor_missing_max: int = 1


@dataclass(frozen=True)
class Calibration:
    base_w: float = 41.0
    sleep_delta_w: float = 93.0
    monitors_w: float | None = None
    pc_use_w: float | None = None
    pc_use_p1_w: float | None = None
    laptop_sleep_max_w: float | None = None
    base_pinned: bool = False
    sleep_delta_pinned: bool = False
    laptop_inputs: Mapping[str, str] = field(default_factory=dict)
    unusable_monitors: frozenset[str] = frozenset()

    @property
    def sleep_w(self) -> float:
        return self.base_w + self.sleep_delta_w


@dataclass(frozen=True)
class DetectionState:
    """What `evaluate` carries from one reading to the next."""

    power: tuple[tuple[datetime, float | None], ...] = ()
    kvm_laptop_since: datetime | None = None
    # serial -> (last value, consecutive polls missing)
    monitors: Mapping[str, tuple[str, int]] = field(default_factory=dict)


@dataclass(frozen=True)
class Evaluation:
    signals: Signals
    reasons: tuple[str, ...]
    monitor_laptop: bool | None
    power_excess: bool | None
    baseline_w: float
    adjusted_w: float | None  # 2-min minimum power minus amp / music offsets
    state: DetectionState


def laptop_threshold_w(calib: Calibration, cfg: DetectionConfig) -> float:
    """Watts above the baseline that mean „laptop in use“ (PC off)."""
    return cfg.excess_threshold_w


def pc_active_threshold_w(calib: Calibration, cfg: DetectionConfig) -> float:
    """Adjusted watts from which the PC counts as active (agent not alive)."""
    return cfg.pc_active_w


def evaluate(
    raw: RawSignals,
    cfg: DetectionConfig,
    calib: Calibration,
    state: DetectionState | None = None,
) -> Evaluation:
    state = state or DetectionState()
    return Evaluation(
        signals=Signals(at=raw.at),
        reasons=(),
        monitor_laptop=None,
        power_excess=None,
        baseline_w=calib.base_w,
        adjusted_w=None,
        state=state,
    )


# -- learning -------------------------------------------------------------------


class PcState(StrEnum):
    OFF = "off"  # agent not alive
    SLEEP = "sleep"  # agent alive, PC not in use (agent sleep)
    ACTIVE = "active"  # agent alive, PC online


@dataclass(frozen=True)
class LearnSample:
    at: datetime
    adjusted_w: float | None = None
    pc_state: PcState | None = None
    at_desk: bool | None = None
    laptop_online: bool | None = None
    monitor_laptop: bool | None = None
    denon_off: bool | None = None


@dataclass(frozen=True)
class LearnerState:
    desk_free_since: datetime | None = None
    last_at: datetime | None = None
    quiet: tuple[float, ...] = ()
    off_samples: tuple[tuple[datetime, float], ...] = ()
    sleep_samples: tuple[tuple[datetime, float], ...] = ()
    monitors: tuple[float, ...] = ()
    pc_use: tuple[tuple[datetime, float], ...] = ()
    laptop_sleep: tuple[tuple[datetime, float], ...] = ()


@dataclass(frozen=True)
class LearnResult:
    calib: Calibration
    learner: LearnerState
    notice: str | None = None


class RelearnPart(StrEnum):
    PC_HARDWARE = "pc_hardware"
    MONITORS = "monitors"


def make_sample(raw: RawSignals, ev: Evaluation) -> LearnSample:
    """Build the learning sample of one reading from its evaluation."""
    return LearnSample(at=raw.at)


def learn(
    calib: Calibration,
    learner: LearnerState,
    sample: LearnSample,
    cfg: DetectionConfig,
) -> LearnResult:
    return LearnResult(calib, learner)


def reset_learning(
    calib: Calibration, learner: LearnerState, part: RelearnPart
) -> tuple[Calibration, LearnerState]:
    """„Neu einlernen“: forget the samples of one part, keep its values for now."""
    return calib, learner


def learn_laptop_inputs(
    calib: Calibration,
    before: Mapping[str, str],
    after: Mapping[str, str],
) -> Calibration:
    """„Laptop-Eingang einlernen“: store the input of every monitor that changed."""
    return calib
