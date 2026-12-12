"""Persistent storage: one file with a fixed key, versioned, migrated on load.

The key is fixed (not the config entry id) and removing the integration never
deletes the file, so a re-added integration can take the old data over.
All datetimes are written as UTC ISO strings and must be timezone-aware.
A file with broken JSON is quarantined by Home Assistant's own `.corrupt`
handling, which this module relies on. Files that parse as JSON but cannot be
used (newer version, bad values) are refused and never rewritten.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store, UnsupportedStorageVersionError
from homeassistant.util import dt as dt_util

from .core import learner_codec
from .core.detection import Calibration, LearnerState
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
    EinsatzCall,
    EinsatzPhase,
    EinsatzSnapshot,
    MailImport,
    OfficeZoneSnapshot,
    ReviewStatus,
    Schedule,
    Session,
    SessionKind,
    SessionSource,
    ShadowSession,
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
# A missing step raises StoreMigrationError instead of a bare KeyError.
MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class StoreError(Exception):
    """The stored file cannot be used."""


class StoreNewerError(StoreError):
    """The file was written by a newer version of the integration."""


class StoreUnreadableError(StoreError):
    """The file is not valid Arbeitszeit data."""


class StoreMigrationError(Exception):
    """A migration step is missing (a bug in the integration, not in the file)."""


# ── serialisation ────────────────────────────────────────────────────────────


def _dt(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("naive datetime: values must be timezone-aware")
    return value.astimezone(dt_util.UTC).isoformat()


def _dt_opt(value: datetime | None) -> str | None:
    return None if value is None else _dt(value)


def _parse_dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError(f"naive datetime in stored data: {value}")
    return parsed


def _from_dt(value: str | None) -> datetime | None:
    return None if value is None else _parse_dt(value)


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
        start=_parse_dt(d["start"]),
        end=_from_dt(d["end"]),
        source=SessionSource(d["source"]),
        note=d.get("note", ""),
        breaks=[
            Break(
                id=b["id"],
                start=_parse_dt(b["start"]),
                end=_parse_dt(b["end"]),
                status=BreakStatus(b["status"]),
            )
            for b in d.get("breaks", [])
        ],
        confirmed=d.get("confirmed", True),
        no_credit=d.get("no_credit", False),
        employer_credit_minutes=d.get("employer_credit_minutes"),
        credit_next_day=d.get("credit_next_day"),
    )


def _shadow_to_dict(s: ShadowSession) -> dict[str, Any]:
    return {
        **_session_to_dict(s.session),
        "review": s.review.value,
        "cause": s.cause,
        "reviewed_at": _dt_opt(s.reviewed_at),
        "result_id": s.result_id,
        "start_deviation_s": s.start_deviation_s,
        "end_deviation_s": s.end_deviation_s,
    }


def _shadow_from_dict(d: dict[str, Any]) -> ShadowSession:
    return ShadowSession(
        session=_session_from_dict(d),
        review=ReviewStatus(d.get("review", ReviewStatus.PENDING)),
        cause=d.get("cause", ""),
        reviewed_at=_from_dt(d.get("reviewed_at")),
        result_id=d.get("result_id"),
        start_deviation_s=d.get("start_deviation_s"),
        end_deviation_s=d.get("end_deviation_s"),
    )


def _snapshot_to_dict(s: TrackerSnapshot) -> dict[str, Any]:
    einsatz: dict[str, Any] = {
        "alarm_at": _dt_opt(s.einsatz.alarm_at),
        "phase": s.einsatz.phase.value,
    }
    # The tracker's restart state is written only when it holds something, so a
    # snapshot without it stays byte-identical to the original format.
    if s.einsatz.was_home is None:
        einsatz["was_home"] = None  # unknown; absent means "was away"
    elif s.einsatz.was_home:
        einsatz["was_home"] = True
    if s.einsatz.check_pending:
        einsatz["check_pending"] = True
    out: dict[str, Any] = {
        "state": s.state.value,
        "open_session_id": s.open_session_id,
        "away_since": _dt_opt(s.away_since),
        "away_cause": s.away_cause.value if s.away_cause else None,
        "asked_at": _dt_opt(s.asked_at),
        "rearm_required": s.rearm_required,
        "einsatz": einsatz,
        "timers": {name: _dt(at) for name, at in s.timers.items()},
        "reminder_sent_week": s.reminder_sent_week,
    }
    if s.pending_breaks:
        out["pending_breaks"] = list(s.pending_breaks)
    if s.calls:
        out["calls"] = [
            {
                "session_id": c.session_id,
                "alarm_at": _dt(c.alarm_at),
                "confirmed": c.confirmed,
                "ended_at": _dt_opt(c.ended_at),
            }
            for c in s.calls
        ]
    if s.break_sessions:
        out["break_sessions"] = dict(s.break_sessions)
    if s.timer_origins:
        out["timer_origins"] = {n: _dt(d) for n, d in s.timer_origins.items()}
    if s.last_person_home is not None:
        out["last_person_home"] = s.last_person_home
    if s.hold_away is not None:
        out["hold_away"] = s.hold_away.value
    if s.open_session_start is not None:
        out["open_session_start"] = _dt(s.open_session_start)
    if s.zone != OfficeZoneSnapshot():
        out["zone"] = {
            "day": s.zone.day.isoformat() if s.zone.day else None,
            "seconds": s.zone.seconds,
            "since": _dt_opt(s.zone.since),
            "marked_day": s.zone.marked_day.isoformat() if s.zone.marked_day else None,
        }
    return out


def _day_opt(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _snapshot_from_dict(d: dict[str, Any]) -> TrackerSnapshot:
    einsatz = d.get("einsatz", {})
    zone = d.get("zone", {})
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
            was_home=einsatz.get("was_home", False),
            check_pending=einsatz.get("check_pending", False),
        ),
        timers={name: _parse_dt(at) for name, at in d.get("timers", {}).items()},
        reminder_sent_week=d.get("reminder_sent_week"),
        pending_breaks=tuple(d.get("pending_breaks", ())),
        calls=tuple(
            EinsatzCall(
                session_id=c["session_id"],
                alarm_at=_parse_dt(c["alarm_at"]),
                confirmed=c.get("confirmed", False),
                ended_at=_from_dt(c.get("ended_at")),
            )
            for c in d.get("calls", ())
        ),
        break_sessions=dict(d.get("break_sessions", {})),
        timer_origins={
            n: _parse_dt(at) for n, at in d.get("timer_origins", {}).items()
        },
        last_person_home=d.get("last_person_home"),
        hold_away=AwayCause(d["hold_away"]) if d.get("hold_away") else None,
        open_session_start=_from_dt(d.get("open_session_start")),
        zone=OfficeZoneSnapshot(
            day=_day_opt(zone.get("day")),
            seconds=zone.get("seconds", 0),
            since=_from_dt(zone.get("since")),
            marked_day=_day_opt(zone.get("marked_day")),
        ),
    )


def data_to_dict(data: StoreData, now: datetime | None = None) -> dict[str, Any]:
    """The JSON-able file content. Log entries older than 30 days are dropped."""
    cutoff = (now or dt_util.utcnow()) - timedelta(days=DETECTION_LOG_DAYS)
    out = {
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
        "holidays": {str(year): payload for year, payload in data.holidays.items()},
        "holidays_fetched_at": _dt_opt(data.holidays_fetched_at),
    }
    # written only when set, so a file without shadow data stays as it was
    if data.shadow_sessions:
        out["shadow_sessions"] = [_shadow_to_dict(s) for s in data.shadow_sessions]
    if data.missed_detections:
        out["missed_detections"] = [_dt(m) for m in data.missed_detections]
    if data.mail_imports:
        out["mail_imports"] = [
            {"uid": m.uid, "sequence": m.sequence, "absence_ids": list(m.absence_ids)}
            for m in data.mail_imports
        ]
    return out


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
                at=_parse_dt(e["at"]),
                verdict=e["verdict"],
                signals=dict(e.get("signals", {})),
                mode=DetectionMode(e.get("mode", DetectionMode.SHADOW)),
            )
            for e in d.get("detection_log", [])
        ],
        holidays={int(y): p for y, p in d.get("holidays", {}).items()},
        holidays_fetched_at=_from_dt(d.get("holidays_fetched_at")),
        shadow_sessions=[_shadow_from_dict(s) for s in d.get("shadow_sessions", [])],
        missed_detections=[_parse_dt(m) for m in d.get("missed_detections", [])],
        mail_imports=[
            MailImport(m["uid"], m["sequence"], tuple(m.get("absence_ids", ())))
            for m in d.get("mail_imports", [])
        ],
    )


# ── storage ──────────────────────────────────────────────────────────────────


class _Store(Store[dict[str, Any]]):
    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict
    ) -> dict:
        if (
            old_major_version == STORAGE_VERSION
            and old_minor_version > STORAGE_MINOR_VERSION
        ):
            raise StoreNewerError(
                f"data is from minor version {old_minor_version}, "
                f"this version understands {STORAGE_MINOR_VERSION}"
            )
        data = old_data
        for version in range(old_major_version, STORAGE_VERSION):
            if version not in MIGRATIONS:
                raise StoreMigrationError(f"no migration from version {version}")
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


async def _load_raw(store: _Store) -> dict[str, Any] | None:
    try:
        return await store.async_load()
    except UnsupportedStorageVersionError as err:
        raise StoreNewerError(str(err)) from err


def _parse(raw: Any) -> StoreData:
    if not isinstance(raw, dict):
        raise StoreUnreadableError(f"data is a {type(raw).__name__}, not an object")
    try:
        return data_from_dict(raw)
    except (KeyError, ValueError, TypeError) as err:
        raise StoreUnreadableError(f"{type(err).__name__}: {err}") from err


class ArbeitszeitStore:
    """The integration's single source of truth, held in memory as `data`."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.data = StoreData()
        self._store = _store(hass)
        self._pending = False

    async def async_load(self) -> None:
        """Read the file; raises StoreNewerError / StoreUnreadableError."""
        raw = await _load_raw(self._store)
        self.data = StoreData() if raw is None else _parse(raw)

    async def async_save(self) -> None:
        """Write now (session open/close and other changes that must not be lost)."""
        self._pending = False
        await self._store.async_save(data_to_dict(self.data))

    def schedule_save(self) -> None:
        """Write within a second; repeated calls collapse into one write."""
        self._pending = True
        self._store.async_delay_save(self._serialise_pending, SAVE_DELAY)

    def _serialise_pending(self) -> dict[str, Any]:
        serialised = data_to_dict(self.data)
        self._pending = False  # only once it worked, else the flush still retries
        return serialised

    async def async_flush(self) -> None:
        """Write a scheduled save immediately (on unload)."""
        if self._pending:
            await self.async_save()


async def async_has_data(hass: HomeAssistant) -> bool:
    """True if the file holds user facts (not just caches, snapshot or log)."""
    raw = await _load_raw(_store(hass))
    if raw is None:
        return False
    data = _parse(raw)
    return bool(
        data.sessions
        or data.absences
        or data.adjustments
        or data.bookings
        or data.schedules
        or data.balance_base
    )


async def async_archive(hass: HomeAssistant) -> str:
    """Move the data to `<key>.bak-<date>` (numbered if taken); return that key.

    A name is taken if a file of that name exists, readable or not.
    """
    source = _store(hass)
    raw = await _load_raw(source)
    base = f"{STORAGE_KEY}.bak-{dt_util.now().date().isoformat()}"
    key, n = base, 1
    while await hass.async_add_executor_job(
        os.path.exists, hass.config.path(".storage", key)
    ):
        n += 1
        key = f"{base}-{n}"
    await _store(hass, key).async_save(raw)
    await source.async_remove()
    return key


async def async_has_schedules(hass: HomeAssistant) -> bool:
    """True if the file already holds a work schedule."""
    raw = await _load_raw(_store(hass))
    return raw is not None and bool(_parse(raw).schedules)


# ── learner (calibration and sample histories) ───────────────────────────────

LEARNER_KEY = "arbeitszeit.learner"
LEARNER_VERSION = 2


class _LearnerFile(Store[dict[str, Any]]):
    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict
    ) -> dict:
        # 1 -> 2: quiet samples now need the person home (PR 15)
        return learner_codec.migrate_v1(old_data) if old_major_version < 2 else old_data


class LearnerStore:
    """The learned calibration, apart from the main file and written rarely.

    The sample histories are big (see `core.learner_codec`) and change with every
    reading, so they never go through the main store's save path. An unreadable or
    newer file gives the defaults; a newer one is never overwritten.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = _LearnerFile(
            hass, LEARNER_VERSION, LEARNER_KEY, atomic_writes=True
        )
        self._readonly = False
        self._pending = False

    async def async_load(self) -> tuple[Calibration, LearnerState]:
        try:
            raw = await self._store.async_load()
        except UnsupportedStorageVersionError:
            self._readonly = True
            return Calibration(), LearnerState()
        if not isinstance(raw, dict):
            return Calibration(), LearnerState()
        return learner_codec.decode(raw)

    async def async_save(self, calib: Calibration, learner: LearnerState) -> None:
        self._pending = False
        if not self._readonly:
            await self._store.async_save(learner_codec.encode(calib, learner))

    def schedule_save(
        self,
        current: Callable[[], tuple[Calibration, LearnerState]],
        delay: float,
    ) -> None:
        """One delayed write; later calls while it waits do nothing.

        `Store.async_delay_save` restarts its timer on every call, so a call per
        reading would never write. The data is encoded when the write runs, and
        HA flushes a waiting write on shutdown (a restart does not unload entries).
        """
        if self._readonly or self._pending:
            return
        self._pending = True

        def data() -> dict[str, Any]:
            self._pending = False
            return learner_codec.encode(*current())

        self._store.async_delay_save(data, delay)
