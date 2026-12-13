from __future__ import annotations

import base64
import binascii
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .model import AbsenceKind

KINDS = {"urlaub": AbsenceKind.URLAUB}
SUMMARY_LIMIT = 80


class MailError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Import:
    uid: str
    sequence: int
    first: date
    last: date
    kind: AbsenceKind


@dataclass(frozen=True)
class Remove:
    uid: str
    sequence: int


@dataclass(frozen=True)
class Ignore:
    uid: str
    reason: str


@dataclass(frozen=True)
class Ask:
    uid: str
    summary: str
    first: date | None
    reason: str


Decision = Import | Remove | Ignore | Ask


@dataclass(frozen=True)
class _Event:
    method: str
    uid: str
    sequence: int
    summary: str
    start: tuple[dict[str, str], str] | None
    end: tuple[dict[str, str], str] | None


def evaluate(payload: str, known_sequence: int | None) -> Decision:
    event = _read(_decode(payload))
    if event.method not in ("REQUEST", "CANCEL"):
        raise MailError("unsupported_method")
    if event.method == "CANCEL":
        if known_sequence is not None and event.sequence < known_sequence:
            return Ignore(event.uid, "stale")
        return Remove(event.uid, event.sequence)
    if known_sequence is not None and event.sequence <= known_sequence:
        return Ignore(event.uid, "stale")
    return _request(event)


def uid_of(payload: str) -> str:
    return _read(_decode(payload)).uid


def _request(event: _Event) -> Decision:
    if event.start is None:
        raise MailError("no_start")
    params, value = event.start
    if not _is_date(params, value):
        return Ask(event.uid, event.summary, None, "timed")
    first = _day(value)
    last = first
    if event.end is not None:
        end_params, end_value = event.end
        if not _is_date(end_params, end_value):
            raise MailError("bad_date")
        last = _day(end_value) - timedelta(days=1)
        if last < first:
            raise MailError("bad_range")
    kind = KINDS.get(event.summary.casefold())
    if kind is None:
        return Ask(event.uid, event.summary, first, "unknown_kind")
    return Import(event.uid, event.sequence, first, last, kind)


def _decode(payload: str) -> str:
    text = payload.strip()
    if "BEGIN:VCALENDAR" in text.upper():
        return text
    try:
        raw = base64.b64decode("".join(text.split()), validate=True)
        return raw.decode("utf-8", errors="replace")
    except (binascii.Error, ValueError) as err:
        raise MailError("not_calendar") from err


def _read(text: str) -> _Event:
    lines: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    method = ""
    props: dict[str, tuple[dict[str, str], str]] = {}
    inside = False
    seen_event = False
    for line in lines:
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT" and not seen_event:
            inside = seen_event = True
        elif upper == "END:VEVENT":
            inside = False
        elif ":" in line:
            name, params, value = _split(line)
            if inside:
                props.setdefault(name, (params, value))
            elif name == "METHOD":
                method = value.strip().upper()
    if not seen_event:
        raise MailError("no_event")
    uid = props.get("UID", ({}, ""))[1].strip()
    if not uid:
        raise MailError("no_uid")
    raw_sequence = props.get("SEQUENCE", ({}, "0"))[1].strip() or "0"
    if not raw_sequence.isdigit():
        raise MailError("bad_sequence")
    return _Event(
        method=method,
        uid=uid,
        sequence=int(raw_sequence),
        summary=_clean(props.get("SUMMARY", ({}, ""))[1]),
        start=props.get("DTSTART"),
        end=props.get("DTEND"),
    )


def _split(line: str) -> tuple[str, dict[str, str], str]:
    head, _, value = line.partition(":")
    name, *rest = head.split(";")
    params = {}
    for item in rest:
        key, _, val = item.partition("=")
        params[key.strip().upper()] = val.strip().strip('"').upper()
    return name.strip().upper(), params, value


def _is_date(params: dict[str, str], value: str) -> bool:
    return params.get("VALUE") == "DATE" or (
        "T" not in value.upper() and "VALUE" not in params and len(value.strip()) == 8
    )


def _day(value: str) -> date:
    try:
        return datetime.strptime(value.strip(), "%Y%m%d").date()
    except ValueError as err:
        raise MailError("bad_date") from err


def _clean(summary: str) -> str:
    text = re.sub(r"\\([,;\\])", r"\1", summary)
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text)
    return " ".join(text.split())[:SUMMARY_LIMIT]
