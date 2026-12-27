from dataclasses import fields, is_dataclass, replace
from datetime import UTC, datetime
from itertools import pairwise
from typing import Any

from .core.model import Booking, Discarded, SessionKind, StoreData, TrackerSnapshot
from .engine import SESSION_FIELDS, SESSION_TIMERS

KEYS = ("id", "session_id", "date", "uid")
WHOLE = (Booking, Discarded)
LINKED = (*SESSION_FIELDS, "open_session_id")


def _keyed(items: Any) -> dict[Any, Any]:
    return {next((getattr(i, k) for k in KEYS if hasattr(i, k)), i): i for i in items}


def _merged(before: dict, mine: dict, now: dict) -> dict:
    merged = {
        k: _undone(before.get(k), mine.get(k), now.get(k)) for k in {**before, **now}
    }
    return {k: v for k, v in merged.items() if v is not None}


def _keep_session(
    before: TrackerSnapshot, mine: TrackerSnapshot, now: TrackerSnapshot
) -> TrackerSnapshot:
    if all(getattr(mine, f) == getattr(now, f) for f in LINKED):
        return before
    kept: dict[str, Any] = {f: getattr(mine, f) for f in LINKED}
    for name in ("timers", "timer_origins"):
        old, new = getattr(before, name), getattr(mine, name)
        kept[name] = {k: v for k, v in old.items() if k not in SESSION_TIMERS}
        kept[name] |= {k: v for k, v in new.items() if k in SESSION_TIMERS}
    return replace(before, **kept)


def _undone(before: Any, mine: Any, now: Any) -> Any:
    if before == mine:
        return now
    if now is mine:
        return before
    if isinstance(now, dict):
        return _merged(before, mine, now)
    if isinstance(now, (list, tuple)):
        return type(now)(_merged(*map(_keyed, (before, mine, now))).values())
    if isinstance(now, WHOLE):
        return now
    if is_dataclass(now) and type(before) is type(mine) is type(now):
        if isinstance(now, TrackerSnapshot):
            before = _keep_session(before, mine, now)
        return replace(
            now,
            **{
                f.name: _undone(*(getattr(x, f.name) for x in (before, mine, now)))
                for f in fields(now)
            },
        )
    return before if now == mine else now


def _valid(data: StoreData) -> bool:
    open_end = datetime.max.replace(tzinfo=UTC)
    spans = [(s.kind, s.start, s.end or open_end) for s in data.sessions]
    work = sorted(span[1:] for span in spans if span[0] is SessionKind.WORK)
    return (
        all(start <= end for _, start, end in spans)
        and all(end <= start for (_, end), (start, _) in pairwise(work))
        and len({a.date for a in data.absences}) == len(data.absences)
    )


def undone(
    before: StoreData, mine: StoreData, now: StoreData, tracked: bool
) -> StoreData:
    log = now.detection_log
    if log != mine.detection_log:
        before = replace(before, detection_log=log)
        mine = replace(mine, detection_log=log)
    found = _undone(before, mine, now)
    running = [s.id for s in found.sessions if s.kind is SessionKind.WORK and not s.end]
    if tracked:
        sid = found.snapshot and found.snapshot.open_session_id
        fits = running == ([sid] if sid else [])
    else:
        fits = len(running) < 2
    return found if fits and _valid(found) else now
