from datetime import timedelta

from custom_components.arbeitszeit.core.model import BreakStatus, TrackerState
from custom_components.arbeitszeit.core.tracker import ActionKind, AddBreak, EventName

from .test_detection import ALIVE, T0
from .test_detection_tracker import Feed

MIN = 60

LONG_STRETCHES = [
    (475, 15),
    (1025, 1),
    (1109, 1),
    (1125, 94),
    (1474, 5),
    (1479, 5),
    (1498, 0),
    (1541, 13),
    (1747, 42),
    (2009, 24),
    (2123, 1),
    (2198, 1),
    (2477, 7),
    (2494, 2),
    (2628, 2),
    (2672, 2),
    (2681, 1),
    (2841, 13),
    (2876, 24),
    (2901, 2),
    (2903, 5),
    (2929, 9),
    (2939, 56),
    (2995, 3),
    (3000, 40),
    (3330, 104),
    (3800, 61),
    (4100, 1),
    (4379, 3),
    (4408, 4),
    (4508, 0),
    (4711, 3),
    (4727, 1),
    (5209, 4),
    (5216, 73),
    (5362, 1),
    (5366, 53),
]


def sessions(feed):
    return [
        (
            round((s.start - T0).total_seconds()),
            None if s.end is None else round((s.end - T0).total_seconds()),
        )
        for s in feed.sim.sessions.values()
    ]


def leave(feed, at, blips, back):
    feed.read(at, **{**ALIVE, "presence": False})
    for start, length in blips:
        feed.read(at + start, **ALIVE)
        feed.read(at + start + length, **{**ALIVE, "presence": False})
    feed.read(at + 125 + 120, **{**ALIVE, "presence": False})
    feed.advance(at + back - 1)
    feed.read(at + back, **ALIVE)


def test_a_laptop_day_with_a_flickering_desk_sensor_keeps_its_three_sessions():
    feed = Feed()
    feed.read(0, **ALIVE)
    outputs = []
    for start, length in LONG_STRETCHES:
        feed.advance(start)
        outputs.append(feed.read(start, **{**ALIVE, "presence": False}).signals.at_desk)
        feed.advance(start + length)
        feed.read(start + length, **ALIVE)
    assert outputs.count(False) < len(LONG_STRETCHES) / 3
    feed.advance(5660)
    assert feed.sim.snap.state is TrackerState.WORKING
    assert feed.sim.emitted(EventName.LEFT_DESK, feed.sim.effects) == []

    first_end = 5700
    leave(feed, first_end, [(10, 5), (40, 3), (90, 2)], 3960)
    second_start = first_end + 3960
    feed.advance(second_start + 200)
    second_end = second_start + 3060
    leave(feed, second_end, [(20, 4), (50, 6)], 8400)
    third_start = second_end + 8400
    feed.advance(third_start + 200)

    assert sessions(feed) == [
        (0, first_end),
        (second_start, second_end),
        (third_start, None),
    ]
    assert feed.sim.all_of(AddBreak) == []


def test_unanswered_breaks_of_a_phone_day_stay_worked_and_only_the_lunch_is_deducted():
    feed = Feed()
    feed.read(0, **ALIVE)
    feed.advance(130)
    start = feed.sim.session().start
    breaks = []

    def pause(at, length):
        feed.read(at, **{**ALIVE, "presence": False})
        feed.read(at + 125, **{**ALIVE, "presence": False})
        feed.advance(at + 330)
        feed.read(at + length, **ALIVE)
        feed.advance(at + length + 130)
        breaks.append(feed.sim.all_of(AddBreak)[-1].brk.id)

    pause(3600, 600)
    pause(7200, 41 * MIN)
    feed.sim.act(
        ActionKind.BREAK_DEDUCT,
        T0 + timedelta(seconds=7200 + 41 * MIN + 200),
        break_id=breaks[1],
    )
    pause(12000, 8 * MIN)
    pause(14000, 7 * MIN)

    states = [b.status for b in feed.sim.session().breaks]
    assert states == [
        BreakStatus.KEPT,
        BreakStatus.DEDUCTED,
        BreakStatus.KEPT,
        BreakStatus.PENDING,
    ]
    feed.sim.act(ActionKind.STOP, T0 + timedelta(seconds=16000))
    assert start == T0
    assert feed.sim.worked() == timedelta(seconds=16000) - timedelta(minutes=41)
