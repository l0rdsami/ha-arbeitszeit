from datetime import timedelta

from custom_components.arbeitszeit.core.detection import RawSignals, evaluate
from custom_components.arbeitszeit.core.model import TrackerState
from custom_components.arbeitszeit.core.tracker import (
    AddBreak,
    CloseReason,
    CloseSession,
    EventName,
)
from tests.core.test_detection import ALIVE, CALIB, CFG, T0
from tests.core.tracker_sim import Sim


def read(offset, presence, since=None, **kw):
    return RawSignals(
        at=T0 + timedelta(seconds=offset),
        **{**ALIVE, "presence": presence, **kw},
        presence_since=None if since is None else T0 + timedelta(seconds=since),
    )


def desk(offset, presence, since=None):
    return evaluate(read(offset, presence, since), CFG, CALIB).signals


def test_an_absence_shorter_than_a_minute_still_reads_as_at_the_desk():
    sig = desk(69, False, since=10)
    assert (sig.at_desk, sig.desk_free_since) == (True, None)


def test_an_absence_of_a_full_minute_counts_from_its_first_moment():
    sig = desk(70, False, since=10)
    assert sig.at_desk is False
    assert sig.desk_free_since == T0 + timedelta(seconds=10)


def test_the_first_moment_stays_after_a_late_reading():
    sig = desk(4000, False, since=10)
    assert (sig.at_desk, sig.desk_free_since) == (False, T0 + timedelta(seconds=10))


def test_a_reading_at_the_desk_is_not_delayed_and_has_no_absence_start():
    sig = desk(5, True, since=5)
    assert (sig.at_desk, sig.desk_free_since) == (True, None)


def test_unknown_presence_is_neither_away_nor_at_the_desk():
    sig = desk(500, None, since=0)
    assert (sig.at_desk, sig.desk_free_since) == (None, None)


def test_the_decision_is_due_one_minute_after_the_absence_began():
    ev = evaluate(read(30, False, since=10), CFG, CALIB)
    assert ev.desk_due == T0 + timedelta(seconds=70)
    assert evaluate(read(80, False, since=10), CFG, CALIB).desk_due is None
    assert evaluate(read(30, True, since=10), CFG, CALIB).desk_due is None


def test_the_start_condition_survives_a_short_dropout():
    sig = desk(50, False, since=20)
    assert sig.start_ok is True


def test_the_reading_without_a_known_start_is_taken_at_face_value():
    sig = desk(0, False)
    assert (sig.at_desk, sig.desk_free_since) == (False, None)


class Feed:
    def __init__(self):
        self.sim = Sim()
        self.state = None
        self.since = {}

    def read(self, offset, presence, since, **kw):
        ev = evaluate(read(offset, presence, since, **kw), CFG, CALIB, self.state)
        self.state = ev.state
        self.sim.send(ev.signals)
        return ev

    def advance(self, offset):
        self.sim.advance(T0 + timedelta(seconds=offset))

    def at(self, offset):
        return T0 + timedelta(seconds=offset)


def working_feed():
    feed = Feed()
    feed.read(0, True, 0)
    feed.advance(130)
    assert feed.sim.snap.state is TrackerState.WORKING
    return feed


def flap(feed, start, end, gone=30, back=30):
    moment = start
    while moment < end:
        feed.read(moment, False, moment)
        feed.read(moment + gone, True, moment + gone)
        moment += gone + back


def test_dropouts_of_half_a_minute_every_minute_never_leave_the_desk():
    feed = working_feed()
    flap(feed, 200, 1400)
    feed.read(1400, True, 1370)
    feed.advance(3000)
    assert feed.sim.snap.state is TrackerState.WORKING
    assert feed.sim.emitted(EventName.LEFT_DESK, feed.sim.effects) == []
    assert feed.sim.all_of(CloseSession) == []


def test_a_real_absence_counts_from_its_first_moment_and_asks_five_minutes_later():
    feed = working_feed()
    flap(feed, 200, 1000)
    feed.read(1000, False, 1000)
    feed.read(1030, False, 1000)
    assert feed.sim.snap.state is TrackerState.WORKING
    feed.read(1060, False, 1000)
    assert feed.sim.snap.state is TrackerState.AWAY
    assert feed.sim.snap.away_since == feed.at(1000)
    feed.advance(1299)
    assert feed.sim.snap.state is TrackerState.AWAY
    feed.advance(1300)
    assert feed.sim.snap.state is TrackerState.ASKING
    (left,) = feed.sim.emitted(EventName.LEFT_DESK, feed.sim.effects)
    assert left["since"] == feed.at(1000)


def test_an_unanswered_question_ends_at_the_first_moment_of_the_absence():
    feed = working_feed()
    feed.read(1000, False, 1000)
    feed.read(1100, False, 1000)
    feed.advance(1300 + 3600)
    (close,) = feed.sim.all_of(CloseSession)
    assert (close.end, close.reason) == (feed.at(1000), CloseReason.AUTO)


def asking_feed():
    feed = working_feed()
    feed.read(1000, False, 1000)
    feed.read(1100, False, 1000)
    feed.advance(1300)
    assert feed.sim.snap.state is TrackerState.ASKING
    return feed


def test_a_return_with_short_dropouts_counts_from_its_first_moment():
    feed = asking_feed()
    feed.read(1500, True, 1500)
    feed.read(1540, False, 1540)
    feed.read(1560, True, 1560)
    feed.read(1600, False, 1600)
    feed.read(1619, True, 1619)
    assert feed.sim.snap.state is TrackerState.ASKING
    feed.read(1620, True, 1619)
    assert feed.sim.snap.state is TrackerState.WORKING
    (add,) = feed.sim.all_of(AddBreak)
    assert (add.brk.start, add.brk.end) == (feed.at(1000), feed.at(1500))


def test_walking_past_the_desk_does_not_count_as_a_return():
    feed = asking_feed()
    feed.read(1500, True, 1500)
    feed.read(1505, False, 1505)
    feed.read(1540, False, 1505)
    feed.read(1566, False, 1505)
    feed.advance(1700)
    assert feed.sim.snap.state is TrackerState.ASKING
    assert feed.sim.all_of(AddBreak) == []
    feed.advance(1300 + 3600)
    (close,) = feed.sim.all_of(CloseSession)
    assert close.end == feed.at(1000)


def test_short_visits_with_short_gaps_add_up_to_a_return():
    feed = asking_feed()
    for moment in range(1500, 1640, 40):
        feed.read(moment, True, moment)
        feed.read(moment + 10, False, moment + 10)
    feed.read(1650, True, 1650)
    feed.advance(1650)
    assert feed.sim.snap.state is TrackerState.WORKING


def test_the_start_debounce_survives_short_dropouts():
    feed = Feed()
    feed.read(0, True, 0)
    feed.read(40, False, 40)
    feed.read(70, True, 70)
    feed.read(100, False, 100)
    feed.read(120, True, 120)
    feed.advance(120)
    assert feed.sim.snap.state is TrackerState.WORKING
    assert feed.sim.session().start == feed.at(0)


def test_a_late_reading_still_asks_at_the_original_deadline():
    feed = working_feed()
    feed.read(1000, False, 1000)
    feed.read(1700, False, 1000)
    assert feed.sim.snap.state is TrackerState.ASKING
    assert feed.sim.snap.asked_at == feed.at(1300)


def test_a_very_late_reading_ends_the_session_at_the_first_moment_of_the_absence():
    feed = working_feed()
    feed.read(1000, False, 1000)
    feed.read(9000, False, 1000)
    assert feed.sim.snap.state is TrackerState.IDLE
    (close,) = feed.sim.all_of(CloseSession)
    assert (close.end, close.reason) == (feed.at(1000), CloseReason.AUTO)


IDLE_LAPTOP = {"kvm": "pc", "monitors": {"SN-A": "0x12"}}


def test_a_laptop_that_idles_with_the_absence_pending_ends_up_as_a_desk_absence():
    feed = working_feed()
    feed.read(995, False, 995)
    feed.read(1000, False, 995, **IDLE_LAPTOP)
    assert feed.sim.snap.state is TrackerState.AWAY
    feed.read(1055, False, 995, **IDLE_LAPTOP)
    feed.read(1056, False, 995, **IDLE_LAPTOP)
    snap = feed.sim.snap
    assert (snap.away_cause.value, snap.away_since) == ("desk", feed.at(995))
    feed.advance(1294)
    assert feed.sim.snap.state is TrackerState.AWAY
    feed.advance(1295)
    assert feed.sim.snap.state is TrackerState.ASKING


def test_a_laptop_idle_during_a_dropout_stays_an_idle_absence():
    feed = working_feed()
    feed.read(995, False, 995)
    feed.read(1000, False, 995, **IDLE_LAPTOP)
    feed.read(1020, True, 1020, **IDLE_LAPTOP)
    feed.read(1100, True, 1020, **IDLE_LAPTOP)
    snap = feed.sim.snap
    assert (snap.state, snap.away_cause.value) == (TrackerState.AWAY, "idle")
    assert snap.away_since == feed.at(1000)


def test_a_laptop_that_idles_before_the_desk_empties_stays_an_idle_absence():
    feed = working_feed()
    feed.read(1000, True, 0, **IDLE_LAPTOP)
    feed.read(1010, False, 1010, **IDLE_LAPTOP)
    feed.read(1100, False, 1010, **IDLE_LAPTOP)
    snap = feed.sim.snap
    assert (snap.away_cause.value, snap.away_since) == ("idle", feed.at(1000))
