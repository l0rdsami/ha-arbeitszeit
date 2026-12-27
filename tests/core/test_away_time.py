from datetime import datetime

from custom_components.arbeitszeit.core.tracker import TimerName

from .tracker_sim import TZ, Sim, t


def autumn(hour: int, minute: int, fold: int = 0) -> datetime:
    return datetime(2026, 10, 25, hour, minute, fold=fold, tzinfo=TZ)


def working(sim: Sim, start: datetime, ripe: datetime) -> None:
    sim.sig(start, start_ok=True, at_desk=True)
    sim.fire(TimerName.START_DEBOUNCE, ripe)


def test_no_gap_across_midnight():
    sim = Sim()
    working(sim, t(22, 0), t(22, 2))
    sim.sig(t(23, 30), at_desk=False)
    sim.advance(t(0, 40, day=8))
    working(sim, t(0, 50, day=8), t(0, 52, day=8))

    assert [g for g in sim.snap.gaps if g.back] == []


def test_the_gap_across_the_clock_change_is_the_real_hour_and_a_half():
    sim = Sim()
    working(sim, autumn(1, 0), autumn(1, 2))
    sim.sig(autumn(1, 50), at_desk=False)
    sim.advance(autumn(2, 55))
    working(sim, autumn(2, 20, fold=1), autumn(2, 22, fold=1))

    (gap,) = sim.snap.gaps
    assert (gap.back.timestamp() - gap.left.timestamp()) / 60 == 90
