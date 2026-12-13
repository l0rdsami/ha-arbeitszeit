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
SAVE_DELAY = 1
DETECTION_LOG_DAYS = 30

MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class StoreError(Exception):
    pass


class StoreNewerError(StoreError):
    pass


class StoreUnreadableError(StoreError):
    pass


class StoreMigrationError(Exception):
    pass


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
            raise KeyError("end")
        return tp(**_dec_fields(tp, value))
    if isinstance(tp, type):
        if issubclass(tp, datetime):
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
    cutoff = (now or dt_util.utcnow()) - timedelta(days=DETECTION_LOG_DAYS)
    log = [e for e in data.detection_log if e.at >= cutoff]
    return _enc(replace(data, detection_log=log))


def data_from_dict(d: dict[str, Any]) -> StoreData:
    return StoreData(**_dec_fields(StoreData, d))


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
    def __init__(self, hass: HomeAssistant) -> None:
        self.data = StoreData()
        self._store = _store(hass)
        self._pending = False

    async def async_load(self) -> None:
        raw = await _load_raw(self._store)
        self.data = StoreData() if raw is None else _parse(raw)

    async def async_save(self) -> None:
        self._pending = False
        await self._store.async_save(data_to_dict(self.data))

    def schedule_save(self) -> None:
        self._pending = True
        self._store.async_delay_save(self._serialise_pending, SAVE_DELAY)

    def _serialise_pending(self) -> dict[str, Any]:
        serialised = data_to_dict(self.data)
        self._pending = False
        return serialised

    async def async_flush(self) -> None:
        if self._pending:
            await self.async_save()


async def async_has_data(hass: HomeAssistant) -> bool:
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
    raw = await _load_raw(_store(hass))
    return raw is not None and bool(_parse(raw).schedules)


LEARNER_KEY = "arbeitszeit.learner"
LEARNER_VERSION = 2


class LearnerStore:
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
        if self._readonly or self._pending:
            return
        self._pending = True

        def data() -> dict[str, Any]:
            self._pending = False
            return learner_codec.encode(*current())

        self._store.async_delay_save(data, delay)
