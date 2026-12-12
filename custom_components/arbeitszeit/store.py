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
from dataclasses import fields, is_dataclass, replace
from datetime import date, datetime, timedelta
from enum import Enum
from functools import cache
from types import UnionType
from typing import TYPE_CHECKING, Any, Union, get_args, get_origin, get_type_hints

from homeassistant.helpers.storage import Store, UnsupportedStorageVersionError
from homeassistant.util import dt as dt_util

from .core import learner_codec
from .core.detection import Calibration, LearnerState
from .core.model import Session, ShadowSession, StoreData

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
# The model dataclasses are written field by field and read back by their type
# hints; a missing key takes the field's default. A detected shadow session is
# stored flat: the session's fields plus the review's.


def _enc(value: Any) -> Any:
    if isinstance(value, ShadowSession):
        review = {k: v for k, v in vars(value).items() if k != "session"}
        return {**_enc(value.session), **_enc(review)}
    if is_dataclass(value):
        return {f.name: _enc(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("naive datetime: values must be timezone-aware")
        return value.astimezone(dt_util.UTC).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (list, tuple)):
        return [_enc(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _enc(v) for k, v in value.items()}
    return value


@cache
def _hints(cls: type) -> dict[str, Any]:
    return get_type_hints(cls)


def _dec(tp: Any, value: Any) -> Any:
    origin, args = get_origin(tp), get_args(tp)
    if origin in (Union, UnionType):
        real = [a for a in args if a is not type(None)]
        if value is None:
            return None
        return _dec(real[0], value) if len(real) == 1 else value
    if origin in (list, tuple):
        items = [_dec(args[0], v) for v in value]
        return tuple(items) if origin is tuple else items
    if origin is dict:
        return {_dec(args[0], k): _dec(args[1], v) for k, v in value.items()}
    if tp is ShadowSession:
        rest = {k: v for k, v in value.items() if k in _hints(tp)}
        return ShadowSession(
            **{**_dec_fields(tp, rest), "session": _dec(Session, value)}
        )
    if isinstance(tp, type) and is_dataclass(tp):
        if tp is Session and "end" not in value:
            raise KeyError("end")  # a missing end would read as a running session
        return tp(**_dec_fields(tp, value))
    if isinstance(tp, type):
        if issubclass(tp, datetime):  # (`issubclass`: a frozen clock swaps the classes)
            parsed = tp.fromisoformat(value)
            if parsed.tzinfo is None:
                raise ValueError(f"naive datetime in stored data: {value}")
            return parsed
        if issubclass(tp, date):
            return tp.fromisoformat(value)
        if tp is int:
            return int(value)
        if issubclass(tp, Enum):
            return tp(value)
    return value


def _dec_fields(cls: type, data: dict[str, Any]) -> dict[str, Any]:
    return {k: _dec(t, data[k]) for k, t in _hints(cls).items() if k in data}


def data_to_dict(data: StoreData, now: datetime | None = None) -> dict[str, Any]:
    """The JSON-able file content. Log entries older than 30 days are dropped."""
    cutoff = (now or dt_util.utcnow()) - timedelta(days=DETECTION_LOG_DAYS)
    log = [e for e in data.detection_log if e.at >= cutoff]
    return _enc(replace(data, detection_log=log))


def data_from_dict(d: dict[str, Any]) -> StoreData:
    """Inverse of `data_to_dict`; missing keys fall back to empty defaults."""
    return StoreData(**_dec_fields(StoreData, d))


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


class LearnerStore:
    """The learned calibration, apart from the main file and written rarely.

    The sample histories are big (see `core.learner_codec`) and change with every
    reading, so they never go through the main store's save path. An unreadable or
    newer file gives the defaults; a newer one is never overwritten.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(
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
