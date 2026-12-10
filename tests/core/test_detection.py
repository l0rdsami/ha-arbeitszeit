"""Detection signals (IMPLEMENTATION §6, §9 row 9); hand-written values.

Wattages are the spec's own example numbers, monitor serials are made up.
"""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.arbeitszeit.core.detection import (
    Calibration,
    DetectionConfig,
    PcState,
    RawSignals,
    evaluate,
    laptop_threshold_w,
    make_sample,
    pc_active_threshold_w,
)

CFG = DetectionConfig(tz=ZoneInfo("Europe/Berlin"))
CALIB = Calibration(laptop_inputs={"SN-A": "0x11"})
T0 = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)

# agent alive, PC in agent sleep, monitors on the laptop input, at the desk
ALIVE = {
    "presence": True,
    "laptop_trackers": (True,),
    "agent_alive": True,
    "pc_online": False,
    "power_w": 150.0,
    "denon_state": "off",
    "denon_music_state": "idle",
    "kvm": "laptop",
    "monitors": {"SN-A": "0x11"},
}
# agent not alive (PC off or LNXlink dead), no monitor data
DEAD = {
    "presence": True,
    "laptop_trackers": (True,),
    "agent_alive": False,
    "pc_online": False,
    "power_w": 150.0,
    "denon_state": "off",
    "denon_music_state": "idle",
    "kvm": None,
    "monitors": None,
}


def run(series, calib=CALIB, cfg=CFG, **kw):
    """Evaluate at each (offset seconds, overrides); return the last result."""
    state = None
    ev = None
    for offset, over in series:
        raw = RawSignals(at=T0 + timedelta(seconds=offset), **{**kw, **over})
        ev = evaluate(raw, cfg, calib, state)
        state = ev.state
    return ev


def settle(kw, calib=CALIB, cfg=CFG, seconds=130):
    """The same reading twice, `seconds` apart: windows and debounces are full."""
    return run([(0, {}), (seconds, {})], calib=calib, cfg=cfg, **kw)


def watts(w, **kw):
    return settle({**DEAD, "power_w": w, **kw})


# -- start_ok table --


@pytest.mark.parametrize(
    ("over", "start_ok"),
    [
        ({}, True),
        ({"presence": False}, False),
        ({"presence": None}, False),
        ({"laptop_trackers": (False,)}, False),
        ({"laptop_trackers": (None,)}, False),
        ({"kvm": "pc", "monitors": {"SN-A": "0x12"}}, False),  # nothing on laptop
        ({"pc_online": True, "kvm": "pc", "monitors": {"SN-A": "0x12"}}, False),
        ({"pc_online": True}, True),  # PC awake but monitors on the laptop
        ({"agent_alive": None}, False),
        ({"kvm": None, "monitors": None}, False),
        ({"kvm": None, "monitors": {}}, False),
        ({"pc_online": None}, True),  # sleep or not: monitors on the laptop
    ],
)
def test_start_ok_with_agent_alive(over, start_ok):
    assert settle({**ALIVE, **over}).signals.start_ok is start_ok


def test_start_ok_needs_pc_state_known_when_monitors_unknown():
    ev = settle({**ALIVE, "pc_online": None, "kvm": None, "monitors": None})
    assert ev.signals.pc_active is None
    assert ev.signals.start_ok is False


def test_signal_levels_with_agent_alive():
    s = settle(ALIVE).signals
    assert s.at == T0 + timedelta(seconds=130)
    assert (s.at_desk, s.laptop_online, s.laptop_in_use, s.pc_active) == (
        True,
        True,
        True,
        False,
    )
    assert s.start_ok is True


def test_amp_only_with_laptop_off_never_starts():
    # Denon on, music: lots of watts, but the laptop is away
    ev = settle(
        {
            **DEAD,
            "laptop_trackers": (False,),
            "power_w": 160.0,
            "denon_state": "on",
            "denon_music_state": "playing",
        }
    )
    assert ev.signals.laptop_online is False
    assert ev.signals.laptop_in_use is False
    assert ev.signals.start_ok is False


def test_laptop_off_blocks_start_whatever_the_power():
    ev = watts(900.0, laptop_trackers=(False,))
    assert ev.signals.laptop_in_use is False
    assert ev.signals.start_ok is False


def test_laptop_online_if_any_tracker_is_home():
    assert watts(150, laptop_trackers=(False, True)).signals.laptop_online is True
    assert watts(150, laptop_trackers=(None, True)).signals.laptop_online is True
    assert watts(150, laptop_trackers=(False, False)).signals.laptop_online is False
    assert watts(150, laptop_trackers=(False, None)).signals.laptop_online is None
    assert watts(150, laptop_trackers=()).signals.laptop_online is None


def test_other_inputs_pass_through_to_signals():
    ev = settle(
        {
            **ALIVE,
            "person_home": True,
            "einsatz_alarm": False,
            "einsatz_end": True,
            "in_office_zone": None,
        }
    )
    s = ev.signals
    assert (s.person_home, s.einsatz_alarm, s.einsatz_end, s.in_office_zone) == (
        True,
        False,
        True,
        None,
    )


# -- agent alive: monitors, power ignored --


def test_loud_amp_with_monitors_off_is_not_in_use():
    ev = settle(
        {
            **ALIVE,
            "power_w": 500.0,
            "denon_state": "playing",
            "denon_music_state": "playing",
            "kvm": "pc",
            "monitors": {"SN-A": "aus"},
        }
    )
    assert ev.monitor_laptop is False
    assert ev.signals.laptop_in_use is False
    assert ev.power_excess is False
    assert ev.signals.start_ok is False


@pytest.mark.parametrize("w", [0.0, 41.0, 300.0, 900.0, None])
def test_power_is_ignored_while_the_agent_is_alive(w):
    reference = settle({**ALIVE, "power_w": 150.0})
    ev = settle({**ALIVE, "power_w": w})
    assert ev.signals == reference.signals
    assert ev.power_excess is False


def test_baseline_follows_the_agent():
    assert settle(ALIVE).baseline_w == pytest.approx(134.0)  # 41 + 93
    assert settle(DEAD).baseline_w == pytest.approx(41.0)


def test_pc_active_with_agent_alive():
    # PC online and a monitor on the laptop input: laptop work, PC not in use
    assert settle({**ALIVE, "pc_online": True}).signals.pc_active is False
    # PC online and the monitors on their PC input
    pc_in = {**ALIVE, "pc_online": True, "kvm": "pc", "monitors": {"SN-A": "0x12"}}
    assert settle(pc_in).signals.pc_active is True
    # PC online, monitor state unknown: counts as active
    unknown = {**ALIVE, "pc_online": True, "kvm": None, "monitors": None}
    assert settle(unknown).signals.pc_active is True
    # PC not online
    assert settle({**ALIVE, "pc_online": False}).signals.pc_active is False
    # PC state unknown, monitors on the PC input
    assert (
        settle(
            {**ALIVE, "pc_online": None, "kvm": "pc", "monitors": {"SN-A": "0x12"}}
        ).signals.pc_active
        is None
    )


# -- monitors --


def test_kvm_must_hold_on_the_laptop_for_60_seconds():
    kw = {**ALIVE, "monitors": None}
    early = run([(0, {}), (59, {})], **kw)
    assert early.monitor_laptop is False
    assert early.signals.laptop_in_use is False
    on_time = run([(0, {}), (60, {})], **kw)
    assert on_time.monitor_laptop is True
    assert on_time.signals.laptop_in_use is True


def test_short_usb_hub_dropout_restarts_the_kvm_wait():
    kw = {**ALIVE, "monitors": None}
    # laptop 30 s, back on pc for one reading, laptop again: 50 s since the dropout
    ev = run(
        [(0, {}), (30, {}), (35, {"kvm": "pc"}), (40, {}), (90, {})],
        **kw,
    )
    assert ev.monitor_laptop is False
    ev = run(
        [(0, {}), (30, {}), (35, {"kvm": "pc"}), (40, {}), (100, {})],
        **kw,
    )
    assert ev.monitor_laptop is True


def test_kvm_unknown_holds_the_wait_and_counts_as_unknown_for_that_poll():
    kw = {**ALIVE, "monitors": None}
    # decided in the PR 9 review: one kvm=None poll must not restart the 60 s wait
    gap = run([(0, {}), (30, {"kvm": None})], **kw)
    assert gap.monitor_laptop is None
    assert gap.signals.laptop_in_use is None
    ev = run([(0, {}), (30, {"kvm": None}), (40, {}), (70, {})], **kw)
    assert ev.monitor_laptop is True


def test_kvm_pc_still_restarts_the_wait_after_an_unknown_poll():
    kw = {**ALIVE, "monitors": None}
    series = [(0, {}), (30, {"kvm": None}), (40, {"kvm": "pc"}), (50, {}), (100, {})]
    assert run(series, **kw).monitor_laptop is False


def test_any_monitor_on_its_laptop_value_counts():
    calib = Calibration(laptop_inputs={"SN-A": "0x11", "SN-B": "0x0f"})
    mixed = {"SN-A": "0x12", "SN-B": "0x0f"}
    ev = settle({**ALIVE, "kvm": "pc", "monitors": mixed}, calib=calib)
    assert ev.monitor_laptop is True
    none = {"SN-A": "0x12", "SN-B": "0x05"}
    ev = settle({**ALIVE, "kvm": "pc", "monitors": none}, calib=calib)
    assert ev.monitor_laptop is False


def test_monitor_json_empty_or_unavailable_is_unknown_not_all_off():
    for monitors in ({}, None):
        ev = settle({**ALIVE, "kvm": None, "monitors": monitors})
        assert ev.monitor_laptop is None
        assert ev.signals.laptop_in_use is None
        assert ev.signals.start_ok is False


def test_unknown_kvm_with_monitors_known_uses_the_monitors():
    ev = settle({**ALIVE, "kvm": None, "monitors": {"SN-A": "0x11"}})
    assert ev.monitor_laptop is True


def test_missing_serial_keeps_its_last_value_for_one_poll():
    calib = Calibration(laptop_inputs={"SN-A": "0x11", "SN-B": "0x0f"})
    kw = {**ALIVE, "kvm": "pc"}
    both = {"SN-A": "0x12", "SN-B": "0x0f"}
    only_a = {"SN-A": "0x12"}
    one_poll = run(
        [(0, {"monitors": both}), (30, {"monitors": only_a})], calib=calib, **kw
    )
    assert one_poll.monitor_laptop is True
    two_polls = run(
        [
            (0, {"monitors": both}),
            (30, {"monitors": only_a}),
            (60, {"monitors": only_a}),
        ],
        calib=calib,
        **kw,
    )
    assert two_polls.monitor_laptop is False


def test_missing_serial_reappearing_resets_the_count():
    calib = Calibration(laptop_inputs={"SN-A": "0x11", "SN-B": "0x0f"})
    kw = {**ALIVE, "kvm": "pc"}
    both = {"SN-A": "0x12", "SN-B": "0x0f"}
    only_a = {"SN-A": "0x12"}
    ev = run(
        [
            (0, {"monitors": both}),
            (30, {"monitors": only_a}),
            (60, {"monitors": both}),
            (90, {"monitors": only_a}),
        ],
        calib=calib,
        **kw,
    )
    assert ev.monitor_laptop is True


def test_unknown_monitor_serial_is_never_laptop_and_says_so():
    ev = settle({**ALIVE, "kvm": "pc", "monitors": {"SN-NEW": "0x11"}})
    assert ev.monitor_laptop is False
    assert any(
        "Laptop-Eingang für Monitor SN-NEW nicht eingelernt" in r for r in ev.reasons
    )


def test_unusable_monitor_is_never_laptop_and_says_so():
    calib = Calibration(
        laptop_inputs={"SN-A": "0x11"}, unusable_monitors=frozenset({"SN-S"})
    )
    ev = settle({**ALIVE, "kvm": "pc", "monitors": {"SN-S": "aus"}}, calib=calib)
    assert ev.monitor_laptop is False
    assert any("SN-S" in r and "nicht auswertbar" in r for r in ev.reasons)
    assert not any("nicht eingelernt" in r for r in ev.reasons)


# -- power window and offsets --


def test_window_minimum_filters_the_peak():
    ev = run(
        [(0, {"power_w": 60.0}), (60, {"power_w": 400.0}), (120, {"power_w": 60.0})],
        **DEAD,
    )
    assert ev.adjusted_w == pytest.approx(60.0)


def test_sustained_power_is_the_minimum_once_the_window_is_full():
    ev = run([(0, {"power_w": 400.0}), (130, {"power_w": 400.0})], **DEAD)
    assert ev.adjusted_w == pytest.approx(400.0)


def test_unchanged_value_from_long_ago_covers_the_window():
    ev = run([(0, {"power_w": 300.0}), (3600, {"power_w": 300.0})], **DEAD)
    assert ev.adjusted_w == pytest.approx(300.0)


def test_a_peak_older_than_the_window_is_forgotten():
    ev = run(
        [(0, {"power_w": 400.0}), (10, {"power_w": 60.0}), (140, {"power_w": 60.0})],
        **DEAD,
    )
    assert ev.adjusted_w == pytest.approx(60.0)


def test_not_enough_history_is_unknown_never_a_start():
    ev = run([(0, {"power_w": 400.0}), (60, {"power_w": 400.0})], **DEAD)
    assert ev.adjusted_w is None
    assert ev.power_excess is None
    assert ev.signals.pc_active is None
    assert ev.signals.laptop_in_use is None
    assert ev.signals.start_ok is False


def test_power_unavailable_inside_the_window_is_unknown():
    ev = run(
        [(0, {"power_w": 300.0}), (60, {"power_w": None}), (130, {"power_w": 300.0})],
        **DEAD,
    )
    assert ev.adjusted_w is None
    assert ev.signals.start_ok is False


def test_denon_off_subtracts_nothing():
    assert watts(150.0, denon_state="off").adjusted_w == pytest.approx(150.0)


def test_denon_on_subtracts_the_amp():
    ev = watts(150.0, denon_state="on", denon_music_state="idle")
    assert ev.adjusted_w == pytest.approx(110.0)


def test_denon_on_and_music_playing_subtracts_both():
    ev = watts(150.0, denon_state="on", denon_music_state="playing")
    assert ev.adjusted_w == pytest.approx(90.0)  # 150 - 40 - 20


def test_main_entity_playing_with_idle_player_is_only_the_amp():
    ev = watts(150.0, denon_state="playing", denon_music_state="idle")
    assert ev.adjusted_w == pytest.approx(110.0)


def test_music_offset_is_not_needed_when_the_amp_is_off():
    # the player entity can't be playing while the amp is off; ignore it anyway
    ev = watts(150.0, denon_state="off", denon_music_state="playing")
    assert ev.adjusted_w == pytest.approx(150.0)


@pytest.mark.parametrize("amp", [None, "unavailable", "unknown"])
def test_unknown_amp_state_makes_power_signals_unknown(amp):
    ev = watts(336.0, denon_state=amp)
    assert ev.adjusted_w is None
    assert ev.signals.pc_active is None
    assert ev.signals.laptop_in_use is None
    assert ev.signals.start_ok is False


def test_unknown_player_state_matters_only_while_the_amp_is_on():
    assert watts(150.0, denon_music_state=None).adjusted_w == pytest.approx(150.0)
    assert watts(150.0, denon_state="on", denon_music_state=None).adjusted_w is None
    on_unavailable = watts(150.0, denon_state="on", denon_music_state="unavailable")
    assert on_unavailable.adjusted_w is None


# -- agent dead: pc_active and power_excess --


def test_adjusted_336_is_pc_active_and_never_a_start():
    ev = watts(336.0)
    assert ev.signals.pc_active is True
    assert ev.signals.laptop_in_use is True
    assert ev.signals.start_ok is False


def test_adjusted_234_is_laptop_in_use_but_not_pc_active():
    ev = watts(234.0)
    assert ev.signals.pc_active is False
    assert ev.signals.laptop_in_use is True
    assert ev.signals.start_ok is True


def test_pc_active_boundary_is_274_vs_275_adjusted():
    # Denon on: 40 W offset, so 314 W raw = 274 W adjusted
    assert watts(314.0, denon_state="on").signals.pc_active is False
    assert watts(315.0, denon_state="on").signals.pc_active is True


def test_power_excess_boundary_with_default_threshold():
    # base 41 + threshold 80 = 121 W: strictly more is in use
    assert watts(121.0).power_excess is False
    assert watts(121.0).signals.laptop_in_use is False
    assert watts(122.0).power_excess is True
    assert watts(122.0).signals.laptop_in_use is True


def test_power_excess_uses_the_base_from_the_calibration():
    calib = Calibration(base_w=61.0)
    ev = settle({**DEAD, "power_w": 141.0}, calib=calib)
    assert ev.power_excess is False  # 141 - 61 = 80, not more
    assert settle({**DEAD, "power_w": 142.0}, calib=calib).power_excess is True


def test_power_excess_subtracts_the_amp_and_music():
    # 200 W raw, amp + music = 60 -> 140 adjusted, 99 over base: in use
    ev = watts(200.0, denon_state="on", denon_music_state="playing")
    assert ev.power_excess is True
    # Denon with music, laptop off: 130 raw -> 70 adjusted, below base + 80
    ev = watts(130.0, denon_state="on", denon_music_state="playing")
    assert ev.power_excess is False


def test_agent_unknown_makes_the_agent_dependent_signals_unknown():
    ev = settle({**DEAD, "agent_alive": None, "power_w": 336.0})
    assert ev.signals.pc_active is None
    assert ev.signals.laptop_in_use is None
    assert ev.signals.start_ok is False
    # a laptop that is offline is still a definite „not in use“
    ev = settle(
        {**DEAD, "agent_alive": None, "laptop_trackers": (False,), "power_w": 336.0}
    )
    assert ev.signals.laptop_in_use is False


def test_unknown_presence_never_starts_but_does_not_end_either():
    ev = watts(150.0, presence=None)
    assert ev.signals.at_desk is None
    assert ev.signals.start_ok is False
    assert ev.signals.laptop_in_use is True


# -- derived thresholds --


def test_laptop_threshold_defaults_to_the_option():
    assert laptop_threshold_w(Calibration(), CFG) == pytest.approx(80.0)


def test_laptop_threshold_is_70_percent_of_the_learned_monitor_draw():
    assert laptop_threshold_w(Calibration(monitors_w=150.0), CFG) == pytest.approx(
        105.0
    )
    assert laptop_threshold_w(Calibration(monitors_w=115.0), CFG) == pytest.approx(80.5)


def test_learned_monitor_draw_moves_the_power_excess_limit():
    calib = Calibration(monitors_w=150.0)  # base 41 + 105 = 146 W
    assert settle({**DEAD, "power_w": 146.0}, calib=calib).power_excess is False
    assert settle({**DEAD, "power_w": 147.0}, calib=calib).power_excess is True


def test_pc_active_threshold_is_between_laptop_sleep_and_pc_use():
    calib = Calibration(laptop_sleep_max_w=253.0, pc_use_p1_w=295.0)
    assert pc_active_threshold_w(calib, CFG) == pytest.approx(274.0)
    assert settle({**DEAD, "power_w": 273.0}, calib=calib).signals.pc_active is False
    assert settle({**DEAD, "power_w": 274.0}, calib=calib).signals.pc_active is True


@pytest.mark.parametrize(
    "calib",
    [
        Calibration(),
        Calibration(laptop_sleep_max_w=253.0),
        Calibration(pc_use_p1_w=295.0),
    ],
)
def test_pc_active_threshold_falls_back_to_the_option(calib):
    assert pc_active_threshold_w(calib, CFG) == pytest.approx(275.0)


def test_baseline_threshold_moves_with_a_learned_base():
    # +20 W device plugged in: base 61, the in-use limit moves by 20 (141 -> 161)
    calib = Calibration(base_w=61.0)
    assert settle({**DEAD, "power_w": 141.0}, calib=calib).power_excess is False
    assert settle({**DEAD, "power_w": 141.0}).power_excess is True


# -- reasons --


def test_reasons_are_german_and_name_the_blockers():
    reasons = watts(150.0, laptop_trackers=(False,), presence=False).reasons
    assert "Laptop offline" in reasons
    assert any("nicht am Schreibtisch" in r for r in reasons)


def test_reason_for_power_below_the_threshold():
    ev = watts(100.0)
    assert "Leistung 100 W < Schwelle 121 W" in ev.reasons


def test_reason_for_an_active_pc():
    assert "PC aktiv" in watts(336.0).reasons
    assert "PC aktiv" not in watts(234.0).reasons


def test_reasons_are_empty_when_everything_is_fine():
    assert settle(ALIVE).reasons == ()


def test_unknown_inputs_are_named():
    ev = settle({**ALIVE, "presence": None})
    assert any("unbekannt" in r for r in ev.reasons)


# -- make_sample --


@pytest.mark.parametrize(
    ("agent", "pc_online", "expected"),
    [
        (False, False, PcState.OFF),
        (True, False, PcState.SLEEP),
        (True, True, PcState.ACTIVE),
        (None, False, None),
        (True, None, None),
    ],
)
def test_make_sample_classifies_the_pc(agent, pc_online, expected):
    kw = {**DEAD, "agent_alive": agent, "pc_online": pc_online}
    ev = settle(kw)
    sample = make_sample(RawSignals(at=ev.signals.at, **kw), ev)
    assert sample.pc_state == expected


def test_make_sample_carries_the_signals_the_learner_needs():
    kw = {**DEAD, "power_w": 150.0, "denon_state": "on"}
    ev = settle(kw)
    sample = make_sample(RawSignals(at=ev.signals.at, **kw), ev)
    assert sample.at == ev.signals.at
    assert sample.adjusted_w == pytest.approx(110.0)
    assert sample.at_desk is True
    assert sample.laptop_online is True
    assert sample.monitor_laptop is False  # agent not alive
    assert sample.denon_off is False
    off = settle(DEAD)
    assert make_sample(RawSignals(at=off.signals.at, **DEAD), off).denon_off is True
    unknown = {**DEAD, "denon_state": "unavailable"}
    ev = settle(unknown)
    assert make_sample(RawSignals(at=ev.signals.at, **unknown), ev).denon_off is None


def test_two_readings_at_the_same_instant_keep_the_later_one():
    ev = run(
        [(0, {"power_w": 400.0}), (0, {"power_w": 60.0}), (130, {"power_w": 60.0})],
        **DEAD,
    )
    assert ev.adjusted_w == pytest.approx(60.0)


# -- sensor outages are unknown, never stale values (PR 9 review) ----------------


@pytest.mark.parametrize("outage", [None, {}])
def test_monitor_outage_after_a_laptop_poll_is_unknown(outage):
    ev = run(
        [(0, {"kvm": "pc", "monitors": {"SN-A": "0x11"}}), (60, {})],
        **{**ALIVE, "kvm": None, "monitors": outage},
    )
    assert ev.monitor_laptop is None
    assert ev.signals.laptop_in_use is None
    assert ev.signals.start_ok is False


@pytest.mark.parametrize("outage", [None, {}])
def test_monitor_outage_after_a_pc_poll_is_unknown_not_not_in_use(outage):
    ev = run(
        [(0, {"kvm": "pc", "monitors": {"SN-A": "0x12"}}), (60, {})],
        **{**ALIVE, "kvm": None, "monitors": outage},
    )
    assert ev.monitor_laptop is None
    assert ev.signals.laptop_in_use is None


@pytest.mark.parametrize("outage", [None, {}])
def test_a_long_outage_never_starts_from_the_stale_laptop_value(outage):
    ev = run(
        [(0, {"kvm": "pc", "monitors": {"SN-A": "0x11"}}), (3600, {}), (7200, {})],
        **{**ALIVE, "kvm": None, "monitors": outage},
    )
    assert ev.signals.start_ok is False
    assert ev.signals.laptop_in_use is None


def test_the_stored_monitors_still_serve_the_one_missing_serial_rule():
    calib = Calibration(laptop_inputs={"SN-A": "0x11", "SN-B": "0x0f"})
    both = {"SN-A": "0x12", "SN-B": "0x0f"}
    ev = run(
        [
            (0, {"monitors": both}),
            (30, {"monitors": None}),  # outage
            (60, {"monitors": {"SN-A": "0x12"}}),  # B missing for one poll
        ],
        calib=calib,
        **{**ALIVE, "kvm": "pc"},
    )
    assert ev.monitor_laptop is True


def test_denon_standby_counts_as_off():
    # an HA media_player may report "standby" instead of "off"
    ev = watts(150.0, denon_state="standby", denon_music_state="idle")
    assert ev.adjusted_w == pytest.approx(150.0)


def test_unknown_kvm_without_a_monitor_match_is_unknown_not_false():
    # a monitor on its PC input says nothing about the laptop: only the KVM does
    ev = settle({**ALIVE, "kvm": None, "monitors": {"SN-A": "0x12"}})
    assert ev.monitor_laptop is None
    assert ev.signals.laptop_in_use is None
    assert ev.signals.start_ok is False


@pytest.mark.parametrize("home", [True, False, None])
def test_make_sample_carries_whether_the_person_is_home(home):
    kw = {**DEAD, "person_home": home}
    ev = settle(kw)
    assert make_sample(RawSignals(at=ev.signals.at, **kw), ev).person_home is home


@pytest.mark.parametrize("configured", [True, False])
def test_make_sample_carries_whether_a_person_is_configured(configured):
    kw = {**DEAD, "person_configured": configured}
    ev = settle(kw)
    sample = make_sample(RawSignals(at=ev.signals.at, **kw), ev)
    assert sample.person_configured is configured
