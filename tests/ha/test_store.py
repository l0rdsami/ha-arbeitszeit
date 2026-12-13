from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.arbeitszeit.core.model import (
    AbsenceKind,
    AbsenceSource,
    AwayCause,
    BreakStatus,
    DetectionLogEntry,
    EinsatzPhase,
    Session,
    SessionKind,
    SessionSource,
    TrackerState,
)

from ._detect import put, setup_detection
from ._helpers import DOMAIN, nothing_stored
from ._store_data import KEY, file_of, populated, same_facts, stored

EXTRA = {
    "pending_breaks": ["b1", "b2"],
    "calls": [
        {
            "session_id": "s2",
            "alarm_at": "2026-12-01T19:00:00+00:00",
            "confirmed": False,
            "ended_at": "2026-12-01T19:50:00+00:00",
        },
        {
            "session_id": "s3",
            "alarm_at": "2026-12-02T08:00:00+00:00",
            "confirmed": True,
            "ended_at": None,
        },
    ],
    "hold_away": "idle",
    "break_sessions": {"b1": "s1", "b2": "s1"},
    "timer_origins": {"start_debounce": "2026-12-01T07:10:00+00:00"},
    "last_person_home": True,
    "open_session_start": "2026-12-01T07:12:00+00:00",
    "zone": {
        "day": "2026-12-01",
        "seconds": 1800,
        "since": "2026-12-01T12:00:00+00:00",
        "marked_day": "2026-11-30",
    },
}
EINSATZ_EXTRA = {"was_home": None, "check_pending": True}


def with_extras():
    data = populated()
    data["snapshot"].update(EXTRA)
    data["snapshot"]["einsatz"].update(EINSATZ_EXTRA)
    return data


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Arbeitszeit")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_existing_file_is_loaded_into_the_model(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of(populated())
    entry = await _setup(hass)
    data = entry.runtime_data.data

    work, einsatz = data.sessions
    assert (work.id, work.kind, work.source) == (
        "s1",
        SessionKind.WORK,
        SessionSource.DETECTED,
    )
    assert work.start == datetime(2026, 12, 1, 7, 12, tzinfo=UTC)
    assert work.end == datetime(2026, 12, 1, 11, 30, tzinfo=UTC)
    assert work.note == "morning"
    assert len(work.breaks) == 1
    assert work.breaks[0].status is BreakStatus.DEDUCTED
    assert work.breaks[0].end - work.breaks[0].start == timedelta(minutes=40)

    assert einsatz.kind is SessionKind.EINSATZ
    assert einsatz.end is None
    assert einsatz.confirmed is False
    assert einsatz.no_credit is True
    assert einsatz.employer_credit_minutes == 20
    assert einsatz.credit_next_day is True

    assert [(a.id, a.kind, a.source) for a in data.absences] == [
        ("a1", AbsenceKind.URLAUB, AbsenceSource.MANUAL),
        ("a2", AbsenceKind.BUEROTAG, AbsenceSource.ZONE),
    ]
    assert data.absences[0].date.isoformat() == "2026-12-24"
    assert [s.minutes for s in data.schedules] == [
        (420, 420, 420, 420, 420, 0, 0),
        (525, 525, 525, 525, 0, 0, 0),
    ]
    assert data.adjustments[0].minutes == -90
    assert data.bookings[0].minutes == 435
    assert data.balance_base.start_minutes == 150
    assert data.balance_base.start_date.isoformat() == "2026-11-01"

    snap = data.snapshot
    assert snap.state is TrackerState.AWAY
    assert snap.away_cause is AwayCause.DESK
    assert snap.rearm_required is True
    assert snap.einsatz.phase is EinsatzPhase.PENDING
    assert snap.timers == {"away": datetime(2026, 12, 1, 9, 10, tzinfo=UTC)}
    assert snap.reminder_sent_week == "2026-W49"

    assert data.detection_log[0].verdict == "start_ok"
    assert data.detection_log[0].signals["power_w"] == 168.5
    assert set(data.holidays) == {2026, 2027}
    assert data.holidays[2027]["Neujahrstag"]["datum"] == "2027-01-01"
    assert data.holidays_fetched_at == datetime(2026, 11, 30, 3, 0, tzinfo=UTC)


async def test_a_store_of_the_shadow_mode_loads_and_drops_it_on_save(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    old = populated()
    old["shadow_sessions"] = [
        {"id": "x1", "start": "2026-12-01T07:00:00+00:00", "review": "pending"}
    ]
    old["missed_detections"] = 3
    old["detection_log"][0]["mode"] = "shadow"
    hass_storage[KEY] = file_of(old)
    entry = await _setup(hass)

    assert [s.id for s in entry.runtime_data.data.sessions] == ["s1", "s2"]
    await entry.runtime_data.store.async_save()

    saved = hass_storage[KEY]["data"]
    assert "shadow_sessions" not in saved
    assert "missed_detections" not in saved
    assert "mode" not in saved["detection_log"][0]


@pytest.mark.parametrize("content", [populated, with_extras])
async def test_saving_writes_back_exactly_the_same_file_content(
    hass: HomeAssistant, hass_storage: dict, freezer, content
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    hass_storage[KEY] = file_of(content())
    entry = await _setup(hass)
    hass_storage.pop(KEY)

    await entry.runtime_data.store.async_save()

    assert hass_storage[KEY]["version"] == 1
    assert same_facts(hass_storage[KEY]["data"], content())


async def test_first_start_has_no_entries_and_stores_only_schedule_and_start(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    entry = await _setup(hass)
    data = entry.runtime_data.data
    assert data.sessions == []
    assert data.absences == []
    assert [s.minutes for s in data.schedules] == [(420, 420, 420, 420, 420, 0, 0)]
    assert data.balance_base.start_minutes == 0
    assert data.snapshot is None
    nothing_stored(hass_storage)


async def test_removing_the_entry_deletes_both_files_and_a_new_one_starts_empty(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of(populated())
    hass_storage["arbeitszeit.learner"] = {"version": 2, "key": "x", "data": {}}
    entry = await _setup(hass)

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert KEY not in hass_storage
    assert "arbeitszeit.learner" not in hass_storage
    entry = await _setup(hass)
    assert entry.runtime_data.data.sessions == []


async def test_local_times_are_stored_as_utc_and_survive_a_reload(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    berlin = ZoneInfo("Europe/Berlin")
    entry = await _setup(hass)
    entry.runtime_data.data.sessions += [
        Session(
            id="winter",
            kind=SessionKind.WORK,
            start=datetime(2026, 12, 1, 8, 12, tzinfo=berlin),
            end=datetime(2026, 12, 1, 12, 30, tzinfo=berlin),
            note="reload me",
        ),
        Session(
            id="summer",
            kind=SessionKind.WORK,
            start=datetime(2026, 7, 1, 8, 12, tzinfo=berlin),
            end=None,
        ),
        Session(
            id="dst",
            kind=SessionKind.WORK,
            start=datetime(2026, 10, 25, 1, 30, tzinfo=berlin),
            end=datetime(2026, 10, 25, 3, 30, tzinfo=berlin),
        ),
    ]
    await entry.runtime_data.store.async_save()

    assert [(s["start"], s["end"]) for s in stored(hass_storage)] == [
        ("2026-12-01T07:12:00+00:00", "2026-12-01T11:30:00+00:00"),
        ("2026-07-01T06:12:00+00:00", None),
        ("2026-10-24T23:30:00+00:00", "2026-10-25T02:30:00+00:00"),
    ]
    await _reload(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    winter, _summer, dst = entry.runtime_data.data.sessions
    assert winter.end - winter.start == timedelta(hours=4, minutes=18)
    assert winter.note == "reload me"
    assert dst.end - dst.start == timedelta(hours=3)


async def test_detection_log_keeps_only_the_last_30_days(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    entry = await _setup(hass)
    entry.runtime_data.data.detection_log += [
        DetectionLogEntry(at=datetime(2026, 11, 1, 11, 0, tzinfo=UTC), verdict="old"),
        DetectionLogEntry(at=datetime(2026, 11, 3, 12, 0, tzinfo=UTC), verdict="new"),
    ]
    await entry.runtime_data.store.async_save()

    log = stored(hass_storage, "detection_log")
    assert [e["verdict"] for e in log] == ["new"]


def _without_end() -> dict:
    data = populated()
    del data["sessions"][0]["end"]
    return data


def _unknown_kind() -> dict:
    data = populated()
    data["sessions"][0]["kind"] = "bogus"
    return data


def _naive_time() -> dict:
    data = populated()
    data["sessions"][0]["start"] = "2026-12-01T07:12:00"
    return data


REFUSED = [
    pytest.param(file_of({"future": "format"}, version=2), "newer_data", id="major"),
    pytest.param(
        file_of({**populated(), "extra": 1}, minor=2), "newer_data", id="minor"
    ),
    pytest.param(file_of(_without_end()), "unreadable_data", id="missing-end"),
    pytest.param(file_of(_unknown_kind()), "unreadable_data", id="unknown-kind"),
    pytest.param(file_of(_naive_time()), "unreadable_data", id="naive-time"),
    pytest.param(file_of([1, 2]), "unreadable_data", id="list"),
    pytest.param(file_of("text"), "unreadable_data", id="string"),
    pytest.param(file_of(42), "unreadable_data", id="number"),
]


@pytest.mark.parametrize(("content", "reason"), REFUSED)
async def test_unusable_files_fail_the_setup_and_stay_untouched(
    hass: HomeAssistant, hass_storage: dict, content: dict, reason: str
) -> None:
    hass_storage[KEY] = deepcopy(content)
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == reason
    assert hass_storage[KEY] == content


async def test_naive_datetimes_are_refused(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    entry = await _setup(hass)
    entry.runtime_data.data.sessions.append(
        Session(id="naive", kind=SessionKind.WORK, start=datetime(2026, 12, 1, 8, 0))
    )
    with pytest.raises(ValueError, match="timezone"):
        await entry.runtime_data.store.async_save()
    nothing_stored(hass_storage)


@pytest.mark.parametrize("how", ["delay", "unload"])
async def test_a_detection_change_reaches_the_disk(hass, hass_storage, freezer, how):
    entry = await setup_detection(hass, freezer)
    before = len(stored(hass_storage, "detection_log"))
    put(hass, presence="on", power="160.0")
    await hass.async_block_till_done()
    assert len(stored(hass_storage, "detection_log")) == before

    if how == "delay":
        freezer.tick(timedelta(seconds=2))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    else:
        assert await hass.config_entries.async_unload(entry.entry_id)

    assert len(stored(hass_storage, "detection_log")) > before


async def test_extra_tracker_state_is_loaded(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of(with_extras())
    snap = (await _setup(hass)).runtime_data.data.snapshot

    assert snap.pending_breaks == ("b1", "b2")
    ended, running = snap.calls
    assert (ended.session_id, ended.confirmed) == ("s2", False)
    assert ended.alarm_at == datetime(2026, 12, 1, 19, 0, tzinfo=UTC)
    assert ended.ended_at == datetime(2026, 12, 1, 19, 50, tzinfo=UTC)
    assert (running.confirmed, running.ended_at) == (True, None)
    assert snap.break_sessions == {"b1": "s1", "b2": "s1"}
    assert snap.timer_origins == {
        "start_debounce": datetime(2026, 12, 1, 7, 10, tzinfo=UTC)
    }
    assert snap.last_person_home is True
    assert snap.hold_away is AwayCause.IDLE
    assert snap.open_session_start == datetime(2026, 12, 1, 7, 12, tzinfo=UTC)
    assert snap.zone.day == date(2026, 12, 1)
    assert snap.zone.seconds == 1800
    assert snap.zone.since == datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    assert snap.zone.marked_day == date(2026, 11, 30)
    assert snap.einsatz.phase is EinsatzPhase.PENDING
    assert snap.einsatz.was_home is None
    assert snap.einsatz.check_pending is True
