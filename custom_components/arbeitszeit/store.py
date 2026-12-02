"""Persistent storage: one file with a fixed key, versioned, migrated on load.

The key is fixed (not the config entry id) and removing the integration never
deletes the file, so a re-added integration can take the old data over.
All datetimes are written as UTC ISO strings and must be timezone-aware.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .core.model import (
    Absence,
    AbsenceKind,
    AbsenceSource,
    Adjustment,
    AwayCause,
    BalanceBase,
    Booking,
    Break,
    BreakStatus,
    DetectionLogEntry,
    DetectionMode,
    EinsatzPhase,
    EinsatzSnapshot,
    Schedule,
    Session,
    SessionKind,
    SessionSource,
    StoreData,
    TrackerSnapshot,
    TrackerState,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

STORAGE_KEY = "arbeitszeit.data"
STORAGE_VERSION = 1
STORAGE_MINOR_VERSION = 1
SAVE_DELAY = 1  # seconds; at most one write per second for debounced saves
DETECTION_LOG_DAYS = 30

# One entry per version step: MIGRATIONS[n] turns version n data into n + 1.
MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


# ── serialisation ────────────────────────────────────────────────────────────


def _dt(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("naive datetime: values must be timezone-aware")
    return value.astimezone(dt_util.UTC).isoformat()


def _dt_opt(value: datetime | None) -> str | None:
    return None if value is None else _dt(value)


def _from_dt(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def _session_to_dict(s: Session) -> dict[str, Any]:
    return {
        "id": s.id,
        "kind": s.kind.value,
        "start": _dt(s.start),
        "end": _dt_opt(s.end),
        "source": s.source.value,
        "note": s.note,
        "breaks": [
            {
                "id": b.id,
                "start": _dt(b.start),
                "end": _dt(b.end),
                "status": b.status.value,
            }
            for b in s.breaks
        ],
        "confirmed": s.confirmed,
        "no_credit": s.no_credit,
        "employer_credit_minutes": s.employer_credit_minutes,
        "credit_next_day": s.credit_next_day,
    }


def _session_from_dict(d: dict[str, Any]) -> Session:
    return Session(
        id=d["id"],
        kind=SessionKind(d["kind"]),
        start=datetime.fromisoformat(d["start"]),
        end=_from_dt(d["end"]),
        source=SessionSource(d["source"]),
        note=d.get("note", ""),
        breaks=[
            Break(
                id=b["id"],
                start=datetime.fromisoformat(b["start"]),
                end=datetime.fromisoformat(b["end"]),
                status=BreakStatus(b["status"]),
            )
            for b in d.get("breaks", [])
        ],
        confirmed=d.get("confirmed", True),
        no_credit=d.get("no_credit", False),
        employer_credit_minutes=d.get("employer_credit_minutes"),
        credit_next_day=d.get("credit_next_day"),
    )


def _snapshot_to_dict(s: TrackerSnapshot) -> dict[str, Any]:
    return {
        "state": s.state.value,
        "open_session_id": s.open_session_id,
        "away_since": _dt_opt(s.away_since),
        "away_cause": s.away_cause.value if s.away_cause else None,
        "asked_at": _dt_opt(s.asked_at),
        "rearm_required": s.rearm_required,
        "einsatz": {
            "alarm_at": _dt_opt(s.einsatz.alarm_at),
            "phase": s.einsatz.phase.value,
        },
        "timers": {name: _dt(at) for name, at in s.timers.items()},
        "reminder_sent_week": s.reminder_sent_week,
    }


def _snapshot_from_dict(d: dict[str, Any]) -> TrackerSnapshot:
    einsatz = d.get("einsatz", {})
    return TrackerSnapshot(
        state=TrackerState(d["state"]),
        open_session_id=d.get("open_session_id"),
        away_since=_from_dt(d.get("away_since")),
        away_cause=AwayCause(d["away_cause"]) if d.get("away_cause") else None,
        asked_at=_from_dt(d.get("asked_at")),
        rearm_required=d.get("rearm_required", False),
        einsatz=EinsatzSnapshot(
            alarm_at=_from_dt(einsatz.get("alarm_at")),
            phase=EinsatzPhase(einsatz.get("phase", EinsatzPhase.NONE)),
        ),
        timers={
            name: datetime.fromisoformat(at) for name, at in d.get("timers", {}).items()
        },
        reminder_sent_week=d.get("reminder_sent_week"),
    )


def data_to_dict(data: StoreData, now: datetime | None = None) -> dict[str, Any]:
    """The JSON-able file content. Log entries older than 30 days are dropped."""
    cutoff = (now or dt_util.utcnow()) - timedelta(days=DETECTION_LOG_DAYS)
    return {
        "sessions": [_session_to_dict(s) for s in data.sessions],
        "absences": [
            {
                "id": a.id,
                "date": a.date.isoformat(),
                "kind": a.kind.value,
                "source": a.source.value,
                "note": a.note,
            }
            for a in data.absences
        ],
        "schedules": [
            {"valid_from": s.valid_from.isoformat(), "minutes": list(s.minutes)}
            for s in data.schedules
        ],
        "adjustments": [
            {
                "id": a.id,
                "date": a.date.isoformat(),
                "minutes": a.minutes,
                "reason": a.reason,
            }
            for a in data.adjustments
        ],
        "bookings": [
            {"date": b.date.isoformat(), "minutes": b.minutes, "note": b.note}
            for b in data.bookings
        ],
        "balance_base": None
        if data.balance_base is None
        else {
            "start_date": data.balance_base.start_date.isoformat(),
            "start_minutes": data.balance_base.start_minutes,
        },
        "snapshot": None if data.snapshot is None else _snapshot_to_dict(data.snapshot),
        "detection_log": [
            {
                "at": _dt(e.at),
                "verdict": e.verdict,
                "signals": dict(e.signals),
                "mode": e.mode.value,
            }
            for e in data.detection_log
            if e.at >= cutoff
        ],
        "shadow_sessions": [_session_to_dict(s) for s in data.shadow_sessions],
        "holidays": {str(year): payload for year, payload in data.holidays.items()},
        "holidays_fetched_at": _dt_opt(data.holidays_fetched_at),
    }


def data_from_dict(d: dict[str, Any]) -> StoreData:
    """Inverse of `data_to_dict`; missing keys fall back to empty defaults."""
    base = d.get("balance_base")
    snapshot = d.get("snapshot")
    return StoreData(
        sessions=[_session_from_dict(s) for s in d.get("sessions", [])],
        absences=[
            Absence(
                id=a["id"],
                date=date.fromisoformat(a["date"]),
                kind=AbsenceKind(a["kind"]),
                source=AbsenceSource(a["source"]),
                note=a.get("note", ""),
            )
            for a in d.get("absences", [])
        ],
        schedules=[
            Schedule(date.fromisoformat(s["valid_from"]), tuple(s["minutes"]))
            for s in d.get("schedules", [])
        ],
        adjustments=[
            Adjustment(
                id=a["id"],
                date=date.fromisoformat(a["date"]),
                minutes=a["minutes"],
                reason=a.get("reason", ""),
            )
            for a in d.get("adjustments", [])
        ],
        bookings=[
            Booking(date.fromisoformat(b["date"]), b["minutes"], b.get("note", ""))
            for b in d.get("bookings", [])
        ],
        balance_base=None
        if base is None
        else BalanceBase(date.fromisoformat(base["start_date"]), base["start_minutes"]),
        snapshot=None if snapshot is None else _snapshot_from_dict(snapshot),
        detection_log=[
            DetectionLogEntry(
                at=datetime.fromisoformat(e["at"]),
                verdict=e["verdict"],
                signals=dict(e.get("signals", {})),
                mode=DetectionMode(e.get("mode", DetectionMode.SHADOW)),
            )
            for e in d.get("detection_log", [])
        ],
        shadow_sessions=[_session_from_dict(s) for s in d.get("shadow_sessions", [])],
        holidays={int(y): p for y, p in d.get("holidays", {}).items()},
        holidays_fetched_at=_from_dt(d.get("holidays_fetched_at")),
    )


# ── storage ──────────────────────────────────────────────────────────────────


class _Store(Store[dict[str, Any]]):
    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict
    ) -> dict:
        data = old_data
        for version in range(old_major_version, STORAGE_VERSION):
            data = MIGRATIONS[version](data)
        return data


def _store(hass: HomeAssistant, key: str = STORAGE_KEY) -> _Store:
    return _Store(
        hass,
        STORAGE_VERSION,
        key,
        minor_version=STORAGE_MINOR_VERSION,
        atomic_writes=True,
    )


class ArbeitszeitStore:
    """The integration's single source of truth, held in memory as `data`."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.data = StoreData()
        self._store = _store(hass)
        self._pending = False

    async def async_load(self) -> None:
        """Read the file; raises UnsupportedStorageVersionError if it is newer."""
        raw = await self._store.async_load()
        self.data = data_from_dict(raw) if raw else StoreData()

    async def async_save(self) -> None:
        """Write now (session open/close and other changes that must not be lost)."""
        self._pending = False
        await self._store.async_save(data_to_dict(self.data))

    def schedule_save(self) -> None:
        """Write within a second; repeated calls collapse into one write."""
        self._pending = True
        self._store.async_delay_save(self._serialise_pending, SAVE_DELAY)

    def _serialise_pending(self) -> dict[str, Any]:
        self._pending = False
        return data_to_dict(self.data)

    async def async_flush(self) -> None:
        """Write a scheduled save immediately (on unload)."""
        if self._pending:
            await self.async_save()


async def async_has_data(hass: HomeAssistant) -> bool:
    """True if a stored file holds anything beyond empty defaults."""
    raw = await _store(hass).async_load()
    return bool(raw) and data_from_dict(raw) != StoreData()


async def async_archive(hass: HomeAssistant) -> str:
    """Move the data to `<key>.bak-<date>` (numbered if taken); return that key."""
    source = _store(hass)
    raw = await source.async_load()
    base = f"{STORAGE_KEY}.bak-{dt_util.now().date().isoformat()}"
    key, n = base, 1
    while await _store(hass, key).async_load() is not None:
        n += 1
        key = f"{base}-{n}"
    await _store(hass, key).async_save(raw)
    await source.async_remove()
    return key
