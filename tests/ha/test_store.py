from __future__ import annotations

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

from custom_components.arbeitszeit import store as store_module
from custom_components.arbeitszeit.core.model import (
    AbsenceKind,
    AbsenceSource,
    Adjustment,
    AwayCause,
    Booking,
    BreakStatus,
    DetectionLogEntry,
    EinsatzPhase,
    Session,
    SessionKind,
    SessionSource,
    TrackerState,
)

from ._helpers import nothing_stored
from ._store_data import KEY, file_of, populated, same_facts

DOMAIN = "arbeitszeit"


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
    entry.runtime_data.store.schedule_save()
    await entry.runtime_data.store.async_flush()

    saved = hass_storage[KEY]["data"]
    assert "shadow_sessions" not in saved
    assert "missed_detections" not in saved
    assert "mode" not in saved["detection_log"][0]


async def test_saving_writes_back_exactly_the_same_file_content(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    hass_storage[KEY] = file_of(populated())
    entry = await _setup(hass)
    hass_storage.pop(KEY)

    await entry.runtime_data.store.async_save()

    assert hass_storage[KEY]["version"] == 1
    assert same_facts(hass_storage[KEY]["data"], populated())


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


async def test_data_survives_unload_and_reload(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    entry = await _setup(hass)
    entry.runtime_data.data.sessions.append(
        Session(
            id="n1",
            kind=SessionKind.WORK,
            start=datetime(2026, 12, 2, 8, 0, tzinfo=UTC),
            end=datetime(2026, 12, 2, 12, 15, tzinfo=UTC),
            note="reload me",
        )
    )
    await entry.runtime_data.store.async_save()

    await _reload(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    [session] = entry.runtime_data.data.sessions
    assert session.id == "n1"
    assert session.end - session.start == timedelta(hours=4, minutes=15)
    assert session.note == "reload me"


async def test_removing_the_entry_keeps_the_file(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    hass_storage[KEY] = file_of(populated())
    entry = await _setup(hass)

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert same_facts(hass_storage[KEY]["data"], populated())


async def test_local_times_are_stored_as_utc(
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
        ),
        Session(
            id="summer",
            kind=SessionKind.WORK,
            start=datetime(2026, 7, 1, 8, 12, tzinfo=berlin),
            end=None,
        ),
    ]
    await entry.runtime_data.store.async_save()

    winter, summer = hass_storage[KEY]["data"]["sessions"]
    assert winter["start"] == "2026-12-01T07:12:00+00:00"
    assert winter["end"] == "2026-12-01T11:30:00+00:00"
    assert summer["start"] == "2026-07-01T06:12:00+00:00"
    assert summer["end"] is None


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


async def test_delayed_save_writes_after_one_second(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    entry = await _setup(hass)
    entry.runtime_data.data.bookings.append(
        Booking(date=date(2026, 12, 2), minutes=435)
    )

    entry.runtime_data.store.schedule_save()
    await hass.async_block_till_done()
    nothing_stored(hass_storage)

    freezer.tick(timedelta(seconds=1.5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["bookings"] == [
        {"date": "2026-12-02", "minutes": 435, "note": ""}
    ]


async def test_pending_delayed_save_is_flushed_on_unload(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    entry = await _setup(hass)
    entry.runtime_data.data.adjustments.append(
        Adjustment(id="j9", date=date(2026, 12, 2), minutes=60)
    )
    entry.runtime_data.store.schedule_save()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert hass_storage[KEY]["data"]["adjustments"] == [
        {"id": "j9", "date": "2026-12-02", "minutes": 60, "reason": ""}
    ]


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

    log = hass_storage[KEY]["data"]["detection_log"]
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


async def test_newer_minor_version_file_is_kept_byte_identical(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    content = file_of({**populated(), "extra": {"kept": True}}, minor=2)
    hass_storage[KEY] = deepcopy(content)
    entry = await _setup(hass)

    assert entry.state is not ConfigEntryState.LOADED
    assert hass_storage[KEY] == content
    assert hass_storage[KEY]["minor_version"] == 2


async def test_immediate_save_after_a_delayed_save_persists_the_last_state(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    entry = await _setup(hass)
    data = entry.runtime_data.data
    data.bookings.append(Booking(date=date(2026, 12, 1), minutes=420))
    entry.runtime_data.store.schedule_save()
    data.bookings.append(Booking(date=date(2026, 12, 2), minutes=435))

    await entry.runtime_data.store.async_save()
    assert [b["minutes"] for b in hass_storage[KEY]["data"]["bookings"]] == [420, 435]

    freezer.tick(timedelta(seconds=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert [b["minutes"] for b in hass_storage[KEY]["data"]["bookings"]] == [420, 435]


async def test_session_over_the_dst_end_night_keeps_three_hours_after_reload(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    berlin = ZoneInfo("Europe/Berlin")
    entry = await _setup(hass)
    entry.runtime_data.data.sessions.append(
        Session(
            id="dst",
            kind=SessionKind.WORK,
            start=datetime(2026, 10, 25, 1, 30, tzinfo=berlin),
            end=datetime(2026, 10, 25, 3, 30, tzinfo=berlin),
        )
    )
    await entry.runtime_data.store.async_save()
    assert hass_storage[KEY]["data"]["sessions"][0]["start"] == (
        "2026-10-24T23:30:00+00:00"
    )
    assert hass_storage[KEY]["data"]["sessions"][0]["end"] == (
        "2026-10-25T02:30:00+00:00"
    )

    await _reload(hass, entry)

    [session] = entry.runtime_data.data.sessions
    assert session.end - session.start == timedelta(hours=3)


async def test_file_without_minor_version_loads_as_minor_one(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    content = file_of(populated())
    del content["minor_version"]
    hass_storage[KEY] = content
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert len(entry.runtime_data.data.sessions) == 2


async def test_older_minor_version_is_taken_over_and_relabelled(
    hass: HomeAssistant, hass_storage: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store_module, "STORAGE_MINOR_VERSION", 2)
    hass_storage[KEY] = file_of(populated(), minor=1)
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert len(entry.runtime_data.data.sessions) == 2
    assert hass_storage[KEY]["minor_version"] == 2
    assert same_facts(hass_storage[KEY]["data"], populated())


async def test_migration_steps_run_in_order_and_the_result_is_saved(
    hass: HomeAssistant, hass_storage: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    def to_v2(data: dict) -> dict:
        return {**data, "bookings": [{"date": "2026-12-01", "minutes": 60, "note": ""}]}

    monkeypatch.setattr(store_module, "STORAGE_VERSION", 2)
    monkeypatch.setitem(store_module.MIGRATIONS, 1, to_v2)
    hass_storage[KEY] = file_of({"sessions": []}, version=1)
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.data.bookings[0].minutes == 60
    assert hass_storage[KEY]["version"] == 2


async def test_missing_migration_step_fails_with_a_clear_message(
    hass: HomeAssistant,
    hass_storage: dict,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(store_module, "STORAGE_VERSION", 2)
    hass_storage[KEY] = file_of(populated(), version=1)
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert "no migration from version 1" in caplog.text
    assert hass_storage[KEY] == file_of(populated(), version=1)
