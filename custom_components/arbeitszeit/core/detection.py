import statistics
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

from .tracker import Signals

if TYPE_CHECKING:
    from collections.abc import Mapping
    from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class RawSignals:
    at: datetime
    presence: bool | None = None
    presence_since: datetime | None = None
    laptop_home: bool | None = None
    agent_alive: bool | None = None
    pc_online: bool | None = None
    power_w: float | None = None
    denon_state: str | None = None
    denon_music_state: str | None = None
    kvm: str | None = None
    monitors: Mapping[str, str] | None = None
    person_home: bool | None = None
    person_configured: bool = False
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
    desk_gone_after: timedelta = timedelta(seconds=60)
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

    @property
    def sleep_delta_learned(self) -> bool:
        return (
            not self.sleep_delta_pinned
            and self.sleep_delta_w != Calibration.sleep_delta_w
        )

    @property
    def sleep_delta_known(self) -> bool:
        return self.sleep_delta_pinned or self.sleep_delta_learned

    @property
    def base_known(self) -> bool:
        return (
            self.base_pinned
            or self.base_w != Calibration.base_w
            or self.sleep_delta_learned
        )


@dataclass(frozen=True)
class DetectionState:
    power: tuple[tuple[datetime, float | None], ...] = ()
    kvm_laptop_since: datetime | None = None
    monitors: Mapping[str, tuple[str, int]] = field(default_factory=dict)


@dataclass(frozen=True)
class Evaluation:
    signals: Signals
    reasons: tuple[str, ...]
    monitor_laptop: bool | None
    power_excess: bool | None
    baseline_w: float
    adjusted_w: float | None
    state: DetectionState
    next_at: datetime | None = None


LAPTOP_THRESHOLD_FACTOR = 0.7
UNKNOWN_STATES = (None, "unknown", "unavailable")


def laptop_threshold_w(calib: Calibration, cfg: DetectionConfig) -> float:
    if calib.monitors_w is None:
        return cfg.excess_threshold_w
    return LAPTOP_THRESHOLD_FACTOR * calib.monitors_w


def pc_active_threshold_w(calib: Calibration, cfg: DetectionConfig) -> float:
    if calib.laptop_sleep_max_w is None or calib.pc_use_p1_w is None:
        return cfg.pc_active_w
    return (calib.laptop_sleep_max_w + calib.pc_use_p1_w) / 2


def _and(*values: bool | None) -> bool | None:
    if False in values:
        return False
    if None in values:
        return None
    return True


def _push_power(
    samples: tuple[tuple[datetime, float | None], ...],
    at: datetime,
    watts: float | None,
    window: timedelta,
) -> tuple[tuple[datetime, float | None], ...]:
    if samples and samples[-1][0] == at:
        samples = samples[:-1]
    if not samples or samples[-1][1] != watts:
        samples = (*samples, (at, watts))
    expired = sum(t <= at - window for t, _ in samples)
    return samples[max(expired - 1, 0) :]


def _window_min(
    samples: tuple[tuple[datetime, float | None], ...],
    at: datetime,
    window: timedelta,
) -> float | None:
    if samples[0][0] > at - window:
        return None
    values = [w for _, w in samples]
    if None in values:
        return None
    return min(w for w in values if w is not None)


def _amp_offset(raw: RawSignals, cfg: DetectionConfig) -> float | None:
    if raw.denon_state in UNKNOWN_STATES:
        return None
    if raw.denon_state in ("off", "standby"):
        return 0.0
    if raw.denon_music_state in UNKNOWN_STATES:
        return None
    return cfg.amp_w + (cfg.music_w if raw.denon_music_state == "playing" else 0.0)


def _update_monitors(
    known: Mapping[str, tuple[str, int]],
    monitors: Mapping[str, str] | None,
    missing_max: int,
) -> dict[str, tuple[str, int]]:
    if not monitors:
        return dict(known)
    merged = {serial: (value, 0) for serial, value in monitors.items()}
    for serial, (value, missed) in known.items():
        if serial not in monitors and missed + 1 <= missing_max:
            merged[serial] = (value, missed + 1)
    return merged


def _desk(
    raw: RawSignals, cfg: DetectionConfig
) -> tuple[bool | None, datetime | None, datetime | None]:
    if raw.presence is not False or raw.presence_since is None:
        return raw.presence, None, None
    due = raw.presence_since + cfg.desk_gone_after
    if raw.at >= due:
        return False, raw.presence_since, None
    return True, None, due


def evaluate(
    raw: RawSignals,
    cfg: DetectionConfig,
    calib: Calibration,
    state: DetectionState | None = None,
) -> Evaluation:
    state = state or DetectionState()
    at = raw.at
    power = _push_power(state.power, at, raw.power_w, cfg.power_window)
    if raw.kvm is None:
        kvm_since = state.kvm_laptop_since
    else:
        kvm_since = (state.kvm_laptop_since or at) if raw.kvm == "laptop" else None
    monitors = _update_monitors(state.monitors, raw.monitors, cfg.monitor_missing_max)
    new_state = DetectionState(power, kvm_since, monitors)

    alive = raw.agent_alive
    reasons: list[str] = []

    window_min = _window_min(power, at, cfg.power_window)
    offset = _amp_offset(raw, cfg)
    adjusted = None if window_min is None or offset is None else window_min - offset

    monitor_laptop: bool | None
    if alive is None:
        monitor_laptop = None
    elif not alive:
        monitor_laptop = False
    else:
        polled = bool(raw.monitors)
        kvm_on = (
            raw.kvm is not None
            and kvm_since is not None
            and at - kvm_since >= cfg.kvm_debounce
        )
        usable = {
            s: v
            for s, (v, _) in monitors.items()
            if polled and s not in calib.unusable_monitors
        }
        matches = any(calib.laptop_inputs.get(s) == v for s, v in usable.items())
        if kvm_on or matches:
            monitor_laptop = True
        elif raw.kvm is not None:
            monitor_laptop = False
        else:
            monitor_laptop = None
        for serial in monitors if polled else ():
            if serial in calib.unusable_monitors:
                reasons.append(f"Monitor {serial} nicht auswertbar")
            elif serial not in calib.laptop_inputs:
                reasons.append(f"Laptop-Eingang für Monitor {serial} nicht eingelernt")

    base = calib.base_w
    threshold = laptop_threshold_w(calib, cfg)
    power_excess: bool | None
    pc_active: bool | None
    if alive is None:
        power_excess = pc_active = None
    elif alive:
        power_excess = False
        pc_active = _and(raw.pc_online, monitor_laptop is not True)
    else:
        power_excess = None if adjusted is None else adjusted - base > threshold
        pc_active = (
            None if adjusted is None else adjusted >= pc_active_threshold_w(calib, cfg)
        )

    laptop_online = raw.laptop_home
    working = None if alive is None else monitor_laptop if alive else power_excess
    laptop_in_use = _and(laptop_online, working)
    at_desk, desk_free_since, desk_due = _desk(raw, cfg)
    start_ok = at_desk is True and laptop_in_use is True and pc_active is False
    start_known = (
        start_ok or at_desk is False or laptop_in_use is False or pc_active is True
    )

    if at_desk is False:
        reasons.append("nicht am Schreibtisch")
    elif at_desk is None:
        reasons.append("Anwesenheit unbekannt")
    if laptop_online is False:
        reasons.append("Laptop offline")
    elif laptop_online is None:
        reasons.append("Laptop-Status unbekannt")
    if alive is None:
        reasons.append("PC-Agent unbekannt")
    elif alive and monitor_laptop is False:
        reasons.append("Monitor nicht am Laptop")
    elif alive and monitor_laptop is None:
        reasons.append("Monitor-Eingang unbekannt")
    elif alive is False and adjusted is None:
        reasons.append("Leistung unbekannt")
    elif alive is False and power_excess is False:
        reasons.append(f"Leistung {adjusted:.0f} W < Schwelle {base + threshold:.0f} W")
    if pc_active:
        reasons.append("PC aktiv")

    signals = Signals(
        at=at,
        at_desk=at_desk,
        desk_free_since=desk_free_since,
        desk_due=desk_due,
        laptop_online=laptop_online,
        laptop_in_use=laptop_in_use,
        pc_active=pc_active,
        start_ok=start_ok,
        start_known=start_known,
        person_home=raw.person_home,
        einsatz_alarm=raw.einsatz_alarm,
        einsatz_end=raw.einsatz_end,
        in_office_zone=raw.in_office_zone,
    )
    waits = [desk_due, kvm_since and kvm_since + cfg.kvm_debounce]
    waits += [moment + cfg.power_window for moment, _ in power]
    return Evaluation(
        signals=signals,
        reasons=tuple(reasons),
        monitor_laptop=monitor_laptop,
        power_excess=power_excess,
        baseline_w=calib.sleep_w if alive else base,
        adjusted_w=adjusted,
        state=new_state,
        next_at=min((m for m in waits if m is not None and m > at), default=None),
    )


class PcState(StrEnum):
    OFF = "off"
    SLEEP = "sleep"
    ACTIVE = "active"


@dataclass(frozen=True)
class LearnSample:
    at: datetime
    adjusted_w: float | None = None
    pc_state: PcState | None = None
    at_desk: bool | None = None
    laptop_online: bool | None = None
    monitor_laptop: bool | None = None
    denon_off: bool | None = None
    person_configured: bool = False
    person_home: bool | None = None


@dataclass(frozen=True)
class LearnerState:
    desk_free_since: datetime | None = None
    last_at: datetime | None = None
    quiet: tuple[float, ...] = ()
    quiet_off: tuple[bool, ...] = ()
    provisional_base: float | None = None
    provisional_off: tuple[float, ...] = ()
    step_total: float = 0.0
    pinned_warned: bool = False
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


QUIET_DESK_FREE = timedelta(minutes=10)
SAMPLE_GAP = timedelta(seconds=60)
HISTORY = timedelta(days=30)
HISTORY_CAP = 20000
BASE_WINDOW = 240
STEP_WINDOW = 60
STEP_W = 15.0
MIN_SAMPLES = 60
MIN_OFF = 10
STEP_CONFIRM = 45
PROVISIONAL_MIN = 30
SLEEP_DELTA_MIN = 120
NIGHT_HOURS = range(1, 5)


def _percentile(values: list[float], pct: int) -> float:
    ordered = sorted(values)
    rank = -(-len(ordered) * pct // 100)
    return ordered[max(rank, 1) - 1]


def _recent(
    samples: tuple[tuple[datetime, float], ...], at: datetime, w: float
) -> tuple[tuple[datetime, float], ...]:
    kept = [(t, x) for t, x in samples if t > at - HISTORY]
    return (*kept, (at, w))[-HISTORY_CAP:]


def _is_quiet(sample: LearnSample, learner: LearnerState, cfg: DetectionConfig) -> bool:
    if sample.person_configured and sample.person_home is not True:
        return False
    since = learner.desk_free_since
    if since is None or sample.at - since < QUIET_DESK_FREE:
        return False
    if sample.denon_off is not True or sample.monitor_laptop is True:
        return False
    if sample.pc_state not in (PcState.OFF, PcState.SLEEP):
        return False
    if sample.laptop_online is None:
        return False
    local_hour = sample.at.astimezone(cfg.tz).hour
    return sample.laptop_online is False or local_hour in NIGHT_HOURS


def _shift_sleep(
    quiet: tuple[float, ...], is_off: tuple[bool, ...], shift: float
) -> tuple[float, ...]:
    return tuple(x if off else x - shift for x, off in zip(quiet, is_off, strict=True))


WARNING = "Schlaf-Last weicht vom fixierten Wert ab"


def _beyond(values: tuple[float, ...] | list[float], base: float) -> int:
    return sum(abs(x - base) > STEP_W for x in values)


def _learn_quiet(
    calib: Calibration, learner: LearnerState, sample: LearnSample, w: float
) -> LearnResult:
    asleep = sample.pc_state is PcState.SLEEP
    first = not calib.base_known and not learner.step_total
    base = calib.base_w
    delta = calib.sleep_delta_w
    notice = None
    quiet, is_off = learner.quiet, learner.quiet_off
    if not asleep or calib.sleep_delta_known:
        quiet = (*quiet, w - (delta if asleep else 0.0))[-BASE_WINDOW:]
        is_off = (*is_off, not asleep)[-BASE_WINDOW:]
    steps = learner.step_total
    off, slept = learner.off_samples, learner.sleep_samples
    if asleep:
        slept = _recent(slept, sample.at, w - steps)
    else:
        off = _recent(off, sample.at, w - steps)
    prov = learner.provisional_base
    prov_off = learner.provisional_off
    warned = learner.pinned_warned

    if prov is not None and not asleep:
        prov_off = (*prov_off, w)
        if len(prov_off) >= PROVISIONAL_MIN:
            seen = statistics.median(prov_off)
            if abs(seen - prov) < abs(seen - base):
                shift = base - prov
                notice = (
                    f"Grundlast korrigiert: {base:.0f} → {prov:.0f} W "
                    f"(Schlaf-Last {shift:+.0f} W)"
                )
                base = prov
                steps -= shift
                if calib.sleep_delta_pinned:
                    quiet = tuple(x for x, f in zip(quiet, is_off, strict=True) if f)
                    is_off = (True,) * len(quiet)
                    slept = ()
                    warned = True
                else:
                    delta += shift
                    quiet = _shift_sleep(quiet, is_off, shift)
                    off = slept = ()
            prov, prov_off = None, ()

    if calib.sleep_delta_pinned and off and not calib.base_pinned:
        all_offs = [x for x, f in zip(quiet, is_off, strict=True) if f]
        offs = all_offs[-STEP_WINDOW:]
        if len(offs) >= MIN_SAMPLES:
            latest = statistics.median(offs)
            if _beyond(offs, base) >= STEP_CONFIRM:
                notice = f"Grundlast geändert: {base:.0f} → {latest:.0f} W"
                steps += 0.0 if first else latest - base
                base = latest
                quiet = tuple(offs)
                is_off = (True,) * len(quiet)
            else:
                base = statistics.median(all_offs)
        sleeps = [x for x, f in zip(quiet, is_off, strict=True) if not f]
        if (
            not warned
            and len(sleeps) >= MIN_SAMPLES
            and abs(statistics.median(sleeps[-STEP_WINDOW:]) - base) > STEP_W
        ):
            notice = notice or WARNING
            warned = True
    elif len(quiet) >= MIN_SAMPLES and not calib.base_pinned:
        window = quiet[-STEP_WINDOW:]
        flags = is_off[-STEP_WINDOW:]
        latest = statistics.median(window)
        if abs(latest - base) > STEP_W and _beyond(window, base) >= STEP_CONFIRM:
            offs = [x for x, f in zip(window, flags, strict=True) if f]
            if (
                len(offs) >= MIN_OFF
                and abs(statistics.median(offs) - base) <= STEP_W
                and not calib.sleep_delta_pinned
            ):
                sleeps = [x for x, f in zip(window, flags, strict=True) if not f]
                shift = statistics.median(sleeps) - base
                delta += shift
                quiet = _shift_sleep(quiet, is_off, shift)
                off = slept = ()
            else:
                notice = f"Grundlast geändert: {base:.0f} → {latest:.0f} W"
                if first or len(offs) >= MIN_OFF:
                    prov, prov_off = None, ()
                elif prov is None:
                    prov, prov_off = base, ()
                steps += 0.0 if first else latest - base
                base = latest
                quiet, is_off = window, flags
        else:
            base = statistics.median(quiet)

    if (
        not calib.sleep_delta_pinned
        and len(off) >= SLEEP_DELTA_MIN
        and len(slept) >= SLEEP_DELTA_MIN
    ):
        delta = statistics.median(x for _, x in slept) - statistics.median(
            x for _, x in off
        )
    learner = replace(
        learner,
        quiet=quiet,
        quiet_off=is_off,
        off_samples=off,
        sleep_samples=slept,
        provisional_base=prov,
        provisional_off=prov_off,
        step_total=steps,
        pinned_warned=warned,
    )
    calib = replace(calib, base_w=base, sleep_delta_w=delta)
    return LearnResult(calib, learner, notice)


def _learn_labelled(
    calib: Calibration, learner: LearnerState, sample: LearnSample, w: float
) -> LearnResult:
    monitors = learner.monitors
    laptop_sleep = learner.laptop_sleep
    pc_use = learner.pc_use
    if sample.pc_state is PcState.SLEEP and sample.monitor_laptop is True:
        if calib.base_known and calib.sleep_delta_known:
            monitors = (*monitors, w - calib.sleep_w)[-BASE_WINDOW:]
        if sample.laptop_online is True:
            laptop_sleep = _recent(laptop_sleep, sample.at, w)
    elif sample.pc_state is PcState.ACTIVE:
        pc_use = _recent(pc_use, sample.at, w)
    if len(monitors) >= MIN_SAMPLES:
        calib = replace(calib, monitors_w=statistics.median(monitors))
    if len(pc_use) >= MIN_SAMPLES:
        values = [x for _, x in pc_use]
        calib = replace(
            calib,
            pc_use_w=statistics.median(values[-BASE_WINDOW:]),
            pc_use_p1_w=_percentile(values, 1),
        )
    if len(laptop_sleep) >= MIN_SAMPLES:
        calib = replace(
            calib,
            laptop_sleep_max_w=_percentile([x for _, x in laptop_sleep], 99),
        )
    learner = replace(
        learner, monitors=monitors, laptop_sleep=laptop_sleep, pc_use=pc_use
    )
    return LearnResult(calib, learner)


def make_sample(raw: RawSignals, ev: Evaluation) -> LearnSample:
    pc_state: PcState | None
    if raw.agent_alive is None:
        pc_state = None
    elif not raw.agent_alive:
        pc_state = PcState.OFF
    elif raw.pc_online is None:
        pc_state = None
    else:
        pc_state = PcState.ACTIVE if raw.pc_online else PcState.SLEEP
    denon_off = (
        None
        if raw.denon_state in UNKNOWN_STATES
        else raw.denon_state in ("off", "standby")
    )
    return LearnSample(
        at=raw.at,
        adjusted_w=ev.adjusted_w,
        pc_state=pc_state,
        at_desk=ev.signals.at_desk,
        laptop_online=ev.signals.laptop_online,
        monitor_laptop=ev.monitor_laptop,
        denon_off=denon_off,
        person_configured=raw.person_configured,
        person_home=raw.person_home,
    )


def learn(
    calib: Calibration,
    learner: LearnerState,
    sample: LearnSample,
    cfg: DetectionConfig,
) -> LearnResult:
    since = (learner.desk_free_since or sample.at) if sample.at_desk is False else None
    learner = replace(learner, desk_free_since=since)
    if learner.last_at is not None and sample.at - learner.last_at < SAMPLE_GAP:
        return LearnResult(calib, learner)
    learner = replace(learner, last_at=sample.at)
    w = sample.adjusted_w
    if w is None or sample.pc_state is None:
        return LearnResult(calib, learner)
    if _is_quiet(sample, learner, cfg):
        return _learn_quiet(calib, learner, sample, w)
    if sample.at_desk is True:
        return _learn_labelled(calib, learner, sample, w)
    return LearnResult(calib, learner)


def reset_learning(
    calib: Calibration, learner: LearnerState, part: RelearnPart
) -> tuple[Calibration, LearnerState]:
    if part is RelearnPart.MONITORS:
        return calib, replace(learner, monitors=())
    return calib, replace(
        learner,
        off_samples=(),
        sleep_samples=(),
        pc_use=(),
        laptop_sleep=(),
        provisional_base=None,
        provisional_off=(),
        step_total=0.0,
        pinned_warned=False,
    )


def learn_laptop_inputs(
    calib: Calibration,
    before: Mapping[str, str],
    after: Mapping[str, str],
) -> Calibration:
    inputs = dict(calib.laptop_inputs)
    unusable = set(calib.unusable_monitors)
    for serial, was in before.items():
        value = after.get(serial, "aus")
        if was == value:
            continue
        if value == "aus":
            inputs.pop(serial, None)
            unusable.add(serial)
        else:
            inputs[serial] = value
            unusable.discard(serial)
    return replace(calib, laptop_inputs=inputs, unusable_monitors=frozenset(unusable))
