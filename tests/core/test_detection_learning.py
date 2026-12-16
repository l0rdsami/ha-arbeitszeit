from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.arbeitszeit.core.detection import (
    Calibration,
    DetectionConfig,
    LearnerState,
    LearnSample,
    PcState,
    RelearnPart,
    learn,
    learn_laptop_inputs,
    reset_learning,
)

TZ = ZoneInfo("Europe/Berlin")
CFG = DetectionConfig(tz=TZ)
NIGHT = datetime(2026, 12, 8, 2, 0, tzinfo=TZ)
NOON = datetime(2026, 12, 8, 14, 0, tzinfo=TZ)


def sample(at, **over):
    fields = {
        "adjusted_w": 41.0,
        "pc_state": PcState.OFF,
        "at_desk": False,
        "laptop_online": False,
        "monitor_laptop": False,
        "denon_off": True,
        "person_configured": True,
        "person_home": True,
    }
    return LearnSample(at=at, **{**fields, **over})


def feed(samples, calib=None, learner=None):
    calib = calib or Calibration()
    learner = learner or LearnerState()
    notices = []
    for s in samples:
        result = learn(calib, learner, s, CFG)
        calib, learner = result.calib, result.learner
        if result.notice:
            notices.append(result.notice)
    return calib, learner, notices


def quiet(n, w=41.0, state=PcState.OFF, start=NIGHT, lead=10, **over):
    fields = {"adjusted_w": w, "pc_state": state, **over}
    return [sample(start + timedelta(minutes=i), **fields) for i in range(lead + n)]


def cycle(n, values, state, start=NIGHT, lead=10):
    out = quiet(0, start=start, lead=lead, state=state)
    for i in range(n):
        out.append(
            sample(
                start + timedelta(minutes=lead + i),
                adjusted_w=values[i % len(values)],
                pc_state=state,
            )
        )
    return out


LEARNED = Calibration(base_w=42.0, sleep_delta_w=94.0)

AWAY_DAY = datetime(2026, 12, 8, 9, 0, tzinfo=TZ)
HOME_NIGHT = datetime(2026, 12, 9, 1, 30, tzinfo=TZ)


def test_an_away_day_with_low_power_does_not_move_the_base():
    away = quiet(240, w=14.0, start=AWAY_DAY, person_home=False)
    calib, learner, notices = feed(away)
    assert calib.base_w == 41.0
    assert notices == []
    assert learner.quiet == ()


def test_an_away_day_then_a_home_night_gives_no_step_and_no_notice():
    away = quiet(240, w=14.0, start=AWAY_DAY, person_home=False)
    night = quiet(120, w=41.0, start=HOME_NIGHT, person_home=True)
    calib, learner, notices = feed(away + night)
    assert calib.base_w == 41.0
    assert notices == []
    assert set(learner.quiet) == {41.0}


@pytest.mark.parametrize("home", [None, False])
def test_presence_that_is_not_known_home_gives_no_sample(home):
    _, learner, _ = feed(quiet(90, w=61.0, person_home=home))
    assert learner.quiet == ()
    assert learner.off_samples == ()
    assert learner.sleep_samples == ()


@pytest.mark.parametrize("home", [None, True, False])
def test_without_a_configured_person_the_samples_need_no_presence(home):
    calib, learner, _ = feed(
        quiet(90, w=61.0, person_configured=False, person_home=home)
    )
    assert calib.base_w == 61.0
    assert len(learner.quiet) == 90


def test_unknown_presence_never_feeds_the_sleep_delta_either():
    samples = two_state_samples(130, 130, person_home=None)
    calib, learner, _ = feed(samples)
    assert calib.sleep_delta_w == Calibration().sleep_delta_w
    assert learner.sleep_samples == ()


def test_coming_home_starts_the_samples_at_once():
    _, learner, _ = feed(quiet(30, w=41.0, person_home=False))
    assert learner.quiet == ()
    away = quiet(15, person_home=False)
    home = [
        sample(away[-1].at + timedelta(minutes=1 + i), person_home=True)
        for i in range(5)
    ]
    _, learner, _ = feed(away + home)
    assert len(learner.quiet) == 5


def test_device_plugged_in_moves_the_base_after_60_quiet_samples():
    samples = quiet(60, w=61.0)
    calib, _, notices = feed(samples[:-1])
    assert calib.base_w == pytest.approx(41.0)
    assert notices == []
    calib, _, notices = feed(samples)
    assert calib.base_w == pytest.approx(61.0)
    assert notices == ["Grundlast geändert: 41 → 61 W"]


def test_step_notice_comes_once():
    _, _, notices = feed(quiet(100, w=61.0))
    assert notices == ["Grundlast geändert: 41 → 61 W"]


def test_three_nights_of_only_agent_sleep_keep_the_base():
    samples = cycle(180, [134.0, 135.0, 133.0], PcState.SLEEP)
    calib, _, notices = feed(samples)
    assert calib.base_w == pytest.approx(41.0)
    assert notices == []


def test_three_nights_of_agent_sleep_after_a_new_device_move_the_base():
    samples = cycle(180, [156.0, 157.0, 155.0], PcState.SLEEP)
    calib, _, notices = feed(samples, calib=LEARNED)
    assert calib.base_w == pytest.approx(62.0)
    assert len(notices) == 1


def test_slow_drift_follows_the_long_median_without_a_notice():
    samples = quiet(60, w=41.0) + quiet(130, w=45.0, start=NIGHT + timedelta(hours=2))
    calib, _, notices = feed(samples)
    assert calib.base_w == pytest.approx(45.0)
    assert notices == []


def test_fewer_than_60_quiet_samples_change_nothing():
    calib, learner, _ = feed(quiet(59, w=50.0))
    assert calib.base_w == pytest.approx(41.0)
    assert len(learner.quiet) == 59


def test_pinned_base_never_changes():
    calib, _, notices = feed(quiet(120, w=61.0), calib=Calibration(base_pinned=True))
    assert calib.base_w == pytest.approx(41.0)
    assert notices == []


def test_pinned_sleep_delta_never_changes():
    samples = []
    for i in range(240):
        state = PcState.OFF if i % 2 == 0 else PcState.SLEEP
        w = 41.0 if state is PcState.OFF else 144.0
        samples.append(
            sample(NIGHT + timedelta(minutes=10 + i), adjusted_w=w, pc_state=state)
        )
    lead = quiet(0, lead=10)
    calib, _, _ = feed(lead + samples, calib=Calibration(sleep_delta_pinned=True))
    assert calib.sleep_delta_w == pytest.approx(93.0)


@pytest.mark.parametrize(
    "over",
    [
        {"at_desk": True},
        {"at_desk": None},
        {"denon_off": False},
        {"denon_off": None},
        {"monitor_laptop": True},
        {"pc_state": PcState.ACTIVE},
        {"pc_state": None},
        {"adjusted_w": None},
        {"laptop_online": None},
    ],
)
def test_samples_that_are_not_quiet_are_never_used(over):
    _, learner, _ = feed(quiet(100, w=200.0, **over))
    assert learner.quiet == ()


def test_laptop_online_is_quiet_only_between_01_and_05():
    _, night, _ = feed(quiet(80, laptop_online=True, start=NIGHT))
    assert len(night.quiet) == 80
    _, day, _ = feed(quiet(80, laptop_online=True, start=NOON))
    assert day.quiet == ()
    edge_in = datetime(2026, 12, 8, 1, 0, tzinfo=TZ)
    edge_out = datetime(2026, 12, 8, 5, 0, tzinfo=TZ)
    _, a, _ = feed(quiet(1, laptop_online=True, start=edge_in, lead=10))
    _, b, _ = feed(quiet(1, laptop_online=True, start=edge_out, lead=10))
    assert len(a.quiet) == 1
    assert b.quiet == ()


def test_quiet_samples_by_day_count_when_the_laptop_is_offline():
    _, learner, _ = feed(quiet(30, laptop_online=False, start=NOON))
    assert len(learner.quiet) == 30


def test_someone_at_the_desk_resets_the_ten_minute_wait():
    first = quiet(20)
    seat = [sample(NIGHT + timedelta(minutes=30), at_desk=True)]
    after = [
        sample(NIGHT + timedelta(minutes=31 + i), adjusted_w=41.0) for i in range(12)
    ]
    _, learner, _ = feed(first + seat + after)
    assert len(learner.quiet) == 20 + 2


def test_unknown_presence_resets_the_wait_too():
    first = quiet(5)
    unknown = [sample(NIGHT + timedelta(minutes=15), at_desk=None)]
    after = [
        sample(NIGHT + timedelta(minutes=16 + i), adjusted_w=41.0) for i in range(5)
    ]
    _, learner, _ = feed(first + unknown + after)
    assert len(learner.quiet) == 5


def test_only_one_sample_per_minute_is_used():
    base = quiet(0)
    start = NIGHT + timedelta(minutes=10)
    extra = [
        sample(start),
        sample(start + timedelta(seconds=20)),
        sample(start + timedelta(seconds=59)),
        sample(start + timedelta(seconds=60)),
    ]
    _, learner, _ = feed(base + extra)
    assert len(learner.quiet) == 2


def test_the_quiet_window_keeps_the_last_240_samples():
    _, learner, _ = feed(quiet(300))
    assert len(learner.quiet) == 240


def test_agent_sleep_samples_are_normalised_by_the_sleep_delta():
    _, learner, _ = feed(quiet(3, w=136.0, state=PcState.SLEEP), calib=LEARNED)
    assert learner.quiet == pytest.approx((42.0, 42.0, 42.0))


def two_state_samples(n_off, n_sleep, off_w=41.0, sleep_w=144.0, start=NIGHT, **over):
    out = quiet(0, start=start, lead=10)
    t = start + timedelta(minutes=10)
    for i in range(max(n_off, n_sleep)):
        if i < n_off:
            out.append(sample(t, adjusted_w=off_w, pc_state=PcState.OFF, **over))
            t += timedelta(minutes=1)
        if i < n_sleep:
            out.append(sample(t, adjusted_w=sleep_w, pc_state=PcState.SLEEP, **over))
            t += timedelta(minutes=1)
    return out


def test_sleep_delta_is_the_difference_of_the_medians_with_120_each():
    calib, _, _ = feed(two_state_samples(120, 120))
    assert calib.sleep_delta_w == pytest.approx(103.0)


def test_sleep_delta_waits_until_both_states_have_120_samples():
    calib, _, _ = feed(two_state_samples(120, 119))
    assert calib.sleep_delta_w == pytest.approx(93.0)
    calib, _, _ = feed(two_state_samples(119, 120))
    assert calib.sleep_delta_w == pytest.approx(93.0)


def test_sleep_delta_ignores_samples_older_than_30_days():
    old_start = NIGHT - timedelta(days=40)
    old = two_state_samples(0, 120, start=old_start)
    new = two_state_samples(120, 119)
    calib, _, _ = feed(old + new)
    assert calib.sleep_delta_w == pytest.approx(93.0)


def test_a_base_step_is_not_absorbed_by_sleep_delta_later():
    history = (
        quiet(300, w=42.0, state=PcState.OFF)
        + quiet(300, w=136.0, state=PcState.SLEEP, start=NIGHT + timedelta(hours=6))[
            10:
        ]
    )
    after = quiet(400, w=156.0, state=PcState.SLEEP, start=NIGHT + timedelta(hours=12))[
        10:
    ]
    calib, _, notices = feed(history + after, calib=LEARNED)
    assert calib.base_w == pytest.approx(62.0)
    assert calib.sleep_delta_w == pytest.approx(94.0)
    assert notices == ["Grundlast geändert: 42 → 62 W"]


def nights(*specs, per_night=90):
    out = []
    for i, (state, w) in enumerate(specs):
        block = quiet(per_night, w=w, state=state, start=NIGHT + timedelta(hours=6 * i))
        out += block if i == 0 else block[10:]
    return out


OFF, SLEEP = PcState.OFF, PcState.SLEEP


def test_a_hardware_change_of_the_sleep_draw_moves_sleep_delta_not_the_base():
    specs = [(SLEEP, 154.0), (OFF, 41.0)] * 3 + [(SLEEP, 154.0)]
    calib, _, notices = feed(nights(*specs))
    assert calib.base_w == pytest.approx(41.0)
    assert calib.sleep_delta_w == pytest.approx(113.0)
    assert len(notices) <= 2


@pytest.mark.parametrize("first", [SLEEP, OFF])
def test_a_new_device_then_alternating_nights_moves_only_the_base(first):
    other = OFF if first is SLEEP else SLEEP
    watts = {OFF: 61.0, SLEEP: 154.0}
    specs = [(first, watts[first]), (other, watts[other])] * 3
    calib, _, notices = feed(nights(*specs))
    assert calib.base_w == pytest.approx(61.0)
    assert calib.sleep_delta_w == pytest.approx(93.0)
    assert notices == ["Grundlast geändert: 41 → 61 W"]


def test_the_corrective_notice_names_the_restored_base():
    _, _, notices = feed(nights((SLEEP, 156.0), (OFF, 42.0)), calib=LEARNED)
    assert notices == [
        "Grundlast geändert: 42 → 62 W",
        "Grundlast korrigiert: 62 → 42 W (Schlaf-Last +20 W)",
    ]


def test_a_sleep_draw_change_with_recent_off_samples_needs_no_provisional_step():
    specs = [(OFF, 41.0), (SLEEP, 154.0), (OFF, 41.0), (SLEEP, 154.0)]
    calib, _, notices = feed(nights(*specs, per_night=90))
    assert calib.base_w == pytest.approx(41.0)
    assert len(notices) <= 2


def test_pc_hardware_relearn_does_not_leave_a_pending_provisional_step():
    calib, learner, _ = feed(nights((SLEEP, 156.0)), calib=LEARNED)
    assert calib.base_w == pytest.approx(62.0)
    calib, learner = reset_learning(calib, learner, RelearnPart.PC_HARDWARE)
    assert learner.provisional_base is None
    assert learner.provisional_off == ()


def test_a_pinned_sleep_delta_stays_when_a_provisional_step_is_taken_back():
    pinned = Calibration(base_w=42.0, sleep_delta_pinned=True)
    calib, learner, _ = feed(nights((SLEEP, 155.0)), calib=pinned)
    assert learner.provisional_base == pytest.approx(42.0)
    calib, learner, _ = feed(
        nights((SLEEP, 155.0), (OFF, 42.0))[-len(nights((OFF, 42.0))) :],
        calib=calib,
        learner=learner,
    )
    assert learner.provisional_base is None
    assert learner.step_total == pytest.approx(0.0)
    assert calib.base_w == pytest.approx(42.0)
    assert calib.sleep_delta_w == pytest.approx(93.0)


def test_a_second_step_while_provisional_keeps_the_first_base_to_return_to():
    calib, learner, notices = feed(
        nights((SLEEP, 156.0), (SLEEP, 176.0)), calib=LEARNED
    )
    assert calib.base_w == pytest.approx(82.0)
    assert learner.provisional_base == pytest.approx(42.0)
    assert len(notices) == 2


def test_a_large_base_step_gives_one_notice_and_goes_straight_to_the_new_value():
    history = quiet(100, w=41.0)
    step = quiet(100, w=81.0, start=NIGHT + timedelta(hours=3))[10:]
    calib, _, notices = feed(history + step)
    assert calib.base_w == pytest.approx(81.0)
    assert notices == ["Grundlast geändert: 41 → 81 W"]


PINNED = Calibration(sleep_delta_pinned=True)
WARNING = "Schlaf-Last weicht vom fixierten Wert ab"


def test_pinned_sleep_delta_with_a_changed_sleep_draw_never_moves_the_base():
    specs = [(OFF, 41.0), (SLEEP, 154.0)] * 5
    calib, learner = PINNED, LearnerState()
    notices = []
    for sample_ in nights(*specs):
        result = learn(calib, learner, sample_, CFG)
        calib, learner = result.calib, result.learner
        notices += [result.notice] if result.notice else []
        assert calib.base_w == pytest.approx(41.0)
    assert calib.sleep_delta_w == pytest.approx(93.0)
    assert len(notices) <= 2
    assert notices.count(WARNING) <= 1


def test_pinned_sleep_delta_starting_with_a_sleep_night_stays_within_two_notices():
    specs = [(SLEEP, 155.0), (OFF, 42.0)] * 5
    calib, _, notices = feed(nights(*specs), calib=replace(PINNED, base_w=42.0))
    assert calib.base_w == pytest.approx(42.0)
    assert calib.sleep_delta_w == pytest.approx(93.0)
    assert len(notices) <= 2


def test_pinned_sleep_delta_still_follows_a_base_step_seen_in_pc_off_samples():
    specs = [(OFF, 41.0), (OFF, 61.0), (SLEEP, 154.0)]
    calib, _, notices = feed(nights(*specs), calib=PINNED)
    assert calib.base_w == pytest.approx(61.0)
    assert notices == ["Grundlast geändert: 41 → 61 W"]


def test_pinned_sleep_delta_with_few_off_samples_warns_once_and_keeps_the_base():
    samples = (
        quiet(20)
        + quiet(100, w=154.0, state=SLEEP, start=NIGHT + timedelta(hours=1))[10:]
    )
    calib, _, notices = feed(samples, calib=PINNED)
    assert calib.base_w == pytest.approx(41.0)
    assert notices == [WARNING]


def test_short_shutdowns_before_long_sleeps_teach_the_base_with_a_fixed_sleep_load():
    samples = []
    for night in range(3):
        start = datetime(2026, 12, 8 + night, 0, 0, tzinfo=TZ)
        asleep = start + timedelta(minutes=40)
        samples += quiet(30, w=25.0, start=start)
        samples += quiet(240, w=45.0, state=SLEEP, start=asleep, lead=0)
    calib, _, _ = feed(samples, calib=replace(PINNED, sleep_delta_w=20.0))
    assert calib.base_w == pytest.approx(25.0)


def test_a_step_down_to_the_default_base_stays_there_with_a_fixed_sleep_load():
    samples = (
        quiet(200, w=61.0) + quiet(150, w=41.0, start=NIGHT + timedelta(hours=4))[10:]
    )
    calib, _, notices = feed(samples, calib=replace(PINNED, sleep_delta_w=20.0))
    assert calib.base_w == pytest.approx(41.0)
    assert notices == ["Grundlast geändert: 41 → 61 W", "Grundlast geändert: 61 → 41 W"]


def labelled(n, w, state, start=NOON, **over):
    fields = {"at_desk": True, "laptop_online": True, "monitor_laptop": True}
    return [
        sample(
            start + timedelta(minutes=i),
            adjusted_w=w,
            pc_state=state,
            **{**fields, **over},
        )
        for i in range(n)
    ]


FIXED = Calibration(base_pinned=True, sleep_delta_pinned=True)


def test_monitor_draw_is_learned_from_agent_sleep_at_the_desk():
    samples = labelled(60, 249.0, PcState.SLEEP)
    calib, _, _ = feed(samples[:-1], calib=FIXED)
    assert calib.monitors_w is None
    calib, _, _ = feed(samples, calib=FIXED)
    assert calib.monitors_w == pytest.approx(115.0)


def test_a_base_measured_as_the_default_is_known_once_the_sleep_load_is_learned():
    measured = Calibration(base_w=41.0, sleep_delta_w=100.0)
    calib, _, _ = feed(labelled(60, 240.0, PcState.SLEEP), calib=measured)
    assert calib.monitors_w == pytest.approx(99.0)


def test_monitor_samples_need_the_monitor_on_the_laptop_and_someone_there():
    for over in (
        {"monitor_laptop": False},
        {"at_desk": False},
        {"monitor_laptop": None},
    ):
        calib, learner, _ = feed(
            labelled(80, 249.0, PcState.SLEEP, **over), calib=FIXED
        )
        assert calib.monitors_w is None
        assert learner.monitors == ()


def test_monitor_draw_uses_the_median_of_the_last_240():
    old = labelled(240, 249.0, PcState.SLEEP)
    new = labelled(240, 284.0, PcState.SLEEP, start=NOON + timedelta(hours=5))
    calib, learner, _ = feed(old + new, calib=FIXED)
    assert len(learner.monitors) == 240
    assert calib.monitors_w == pytest.approx(150.0)


def test_pc_use_is_learned_while_the_pc_is_active_at_the_desk():
    samples = labelled(100, 0.0, PcState.ACTIVE, monitor_laptop=False)
    samples = [replace(s, adjusted_w=250.0 + i) for i, s in enumerate(samples)]
    calib, _, _ = feed(samples)
    assert calib.pc_use_w == pytest.approx(299.5)
    assert calib.pc_use_p1_w == pytest.approx(250.0)


def test_pc_use_needs_the_desk_and_an_active_pc():
    no_desk = labelled(80, 336.0, PcState.ACTIVE, monitor_laptop=False, at_desk=False)
    asleep = labelled(80, 336.0, PcState.SLEEP, monitor_laptop=False)
    for samples in (no_desk, asleep):
        calib, _, _ = feed(samples)
        assert calib.pc_use_w is None
        assert calib.pc_use_p1_w is None


def test_laptop_sleep_max_is_the_99th_percentile_of_laptop_plus_agent_sleep():
    samples = [
        replace(s, adjusted_w=150.0 + i)
        for i, s in enumerate(labelled(100, 0.0, PcState.SLEEP))
    ]
    calib, _, _ = feed(samples)
    assert calib.laptop_sleep_max_w == pytest.approx(248.0)


def test_laptop_sleep_needs_laptop_online():
    calib, _, _ = feed(labelled(80, 249.0, PcState.SLEEP, laptop_online=False))
    assert calib.laptop_sleep_max_w is None


def test_labelled_samples_older_than_30_days_drop_out():
    old = labelled(
        60, 200.0, PcState.ACTIVE, start=NOON - timedelta(days=40), monitor_laptop=False
    )
    new = labelled(60, 336.0, PcState.ACTIVE, monitor_laptop=False)
    calib, learner, _ = feed(old + new)
    assert calib.pc_use_p1_w == pytest.approx(336.0)
    assert len(learner.pc_use) == 60


def test_relearn_monitors_keeps_the_old_value_until_60_new_samples():
    calib = replace(FIXED, monitors_w=115.0)
    _, learner, _ = feed(labelled(10, 249.0, PcState.SLEEP), calib=calib)
    calib, learner = reset_learning(calib, learner, RelearnPart.MONITORS)
    assert calib.monitors_w == pytest.approx(115.0)
    assert learner.monitors == ()
    new = labelled(60, 284.0, PcState.SLEEP, start=NOON + timedelta(hours=3))
    calib, learner, _ = feed(new[:-1], calib=calib, learner=learner)
    assert calib.monitors_w == pytest.approx(115.0)
    calib, learner, _ = feed(new[-1:], calib=calib, learner=learner)
    assert calib.monitors_w == pytest.approx(150.0)


def test_relearn_pc_hardware_drops_its_samples_and_keeps_the_rest():
    calib = replace(FIXED, pc_use_w=336.0, pc_use_p1_w=295.0, laptop_sleep_max_w=253.0)
    mon = labelled(10, 249.0, PcState.SLEEP)
    use = labelled(
        10, 336.0, PcState.ACTIVE, start=NOON + timedelta(hours=1), monitor_laptop=False
    )
    calib, learner, _ = feed(mon + use, calib=calib)
    assert learner.pc_use
    assert learner.laptop_sleep
    monitors_before = learner.monitors
    assert monitors_before == (115.0,) * 10
    calib2, learner2 = reset_learning(calib, learner, RelearnPart.PC_HARDWARE)
    assert learner2.pc_use == ()
    assert learner2.laptop_sleep == ()
    assert learner2.off_samples == ()
    assert learner2.sleep_samples == ()
    assert learner2.monitors == monitors_before
    assert calib2 == calib
    new = labelled(
        60, 300.0, PcState.ACTIVE, start=NOON + timedelta(hours=4), monitor_laptop=False
    )
    calib3, _, _ = feed(new, calib=calib2, learner=learner2)
    assert calib3.pc_use_w == pytest.approx(300.0)
    assert calib3.pc_use_p1_w == pytest.approx(300.0)


def test_relearn_monitors_leaves_the_pc_samples_alone():
    use = labelled(10, 336.0, PcState.ACTIVE, monitor_laptop=False)
    calib, learner, _ = feed(use)
    _, learner2 = reset_learning(calib, learner, RelearnPart.MONITORS)
    assert learner2.pc_use == learner.pc_use


def test_only_the_monitor_that_changed_is_stored():
    before = {"SN-1": "0x05", "SN-2": "0x12", "SN-3": "0x12"}
    after = {"SN-1": "0x0f", "SN-2": "0x12", "SN-3": "0x12"}
    calib = learn_laptop_inputs(Calibration(), before, after)
    assert dict(calib.laptop_inputs) == {"SN-1": "0x0f"}
    assert calib.unusable_monitors == frozenset()


def test_learning_keeps_values_of_other_monitors():
    calib = Calibration(laptop_inputs={"SN-9": "0x11"})
    calib = learn_laptop_inputs(calib, {"SN-1": "0x05"}, {"SN-1": "0x0f"})
    assert dict(calib.laptop_inputs) == {"SN-9": "0x11", "SN-1": "0x0f"}


def test_a_monitor_that_goes_aus_is_not_learnable():
    calib = learn_laptop_inputs(
        Calibration(), {"SN-S": "0x12", "SN-1": "0x05"}, {"SN-S": "aus", "SN-1": "0x0f"}
    )
    assert dict(calib.laptop_inputs) == {"SN-1": "0x0f"}
    assert calib.unusable_monitors == frozenset({"SN-S"})


def test_relearning_a_monitor_replaces_its_value_and_clears_unusable():
    calib = Calibration(
        laptop_inputs={"SN-1": "0x11"}, unusable_monitors=frozenset({"SN-S"})
    )
    calib = learn_laptop_inputs(
        calib, {"SN-1": "0x12", "SN-S": "aus"}, {"SN-1": "0x0f", "SN-S": "0x03"}
    )
    assert dict(calib.laptop_inputs) == {"SN-1": "0x0f", "SN-S": "0x03"}
    assert calib.unusable_monitors == frozenset()


def test_a_monitor_that_only_appears_afterwards_is_ignored():
    calib = learn_laptop_inputs(
        Calibration(), {"SN-1": "0x05"}, {"SN-1": "0x05", "SN-3": "0x0f"}
    )
    assert dict(calib.laptop_inputs) == {}
    assert calib.unusable_monitors == frozenset()


def test_a_monitor_that_drops_out_of_the_reading_counts_as_aus():
    calib = learn_laptop_inputs(
        Calibration(laptop_inputs={"SN-2": "0x11"}),
        {"SN-1": "0x05", "SN-2": "0x12"},
        {"SN-1": "0x0f"},
    )
    assert dict(calib.laptop_inputs) == {"SN-1": "0x0f"}
    assert calib.unusable_monitors == frozenset({"SN-2"})
