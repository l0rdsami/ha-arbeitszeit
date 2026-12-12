"""PR 8: the tracker's extra restart state survives a save and a reload."""

from datetime import UTC, date, datetime

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.arbeitszeit.core.model import AwayCause, EinsatzPhase

from ._store_data import KEY, file_of, populated, same_facts

DOMAIN = "arbeitszeit"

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


async def test_extra_tracker_state_is_saved_unchanged(
    hass: HomeAssistant, hass_storage: dict, freezer
) -> None:
    freezer.move_to("2026-12-02 12:00:00+00:00")
    hass_storage[KEY] = file_of(with_extras())
    entry = await _setup(hass)
    hass_storage.pop(KEY)

    await entry.runtime_data.async_save()

    assert same_facts(hass_storage[KEY]["data"], with_extras())
