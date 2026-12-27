import base64
import quopri
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

SUMMARY_LIMIT = 80


class MailError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Import:
    first: date
    last: date


class Remove:
    pass


class Ignore:
    pass


@dataclass(frozen=True)
class Ask:
    reason: str


Decision = Import | Remove | Ignore | Ask


type Property = tuple[dict[str, str], str]


@dataclass(frozen=True)
class Event:
    method: str
    uid: str
    sequence: int
    summary: str
    start: Property | None
    end: Property | None


def read(payload: str, encoding: str = "") -> Event:
    if encoding.strip().lower() == "quoted-printable":
        payload = quopri.decodestring(payload.encode()).decode(errors="replace")
    method, props = _parse(_decode(payload))

    def text(name: str) -> str:
        return props[name][1].strip() if name in props else ""

    uid, sequence = text("UID"), text("SEQUENCE") or "0"
    if not uid:
        raise MailError("no_uid")
    if not sequence.isdigit():
        raise MailError("bad_sequence")
    return Event(
        method=method,
        uid=uid,
        sequence=int(sequence),
        summary=_clean(text("SUMMARY")),
        start=props.get("DTSTART"),
        end=props.get("DTEND"),
    )


def evaluate(event: Event, known_sequence: int | None) -> Decision:
    if event.method not in ("REQUEST", "CANCEL"):
        raise MailError("unsupported_method")
    cancelled = event.method == "CANCEL"
    seen = -1 if known_sequence is None else known_sequence
    if event.sequence < seen or (event.sequence == seen and not cancelled):
        return Ignore()
    return Remove() if cancelled else _request(event)


def _request(event: Event) -> Decision:
    if event.start is None:
        raise MailError("no_start")
    if not _is_date(*event.start):
        return Ask("timed")
    first = last = _day(event.start[1])
    if event.end is not None:
        if not _is_date(*event.end):
            raise MailError("bad_date")
        last = _day(event.end[1]) - timedelta(days=1)
        if last < first:
            raise MailError("bad_range")
    if event.summary.casefold() != "urlaub":
        return Ask("unknown_kind")
    return Import(first, last)


def _decode(payload: str) -> str:
    text = payload.strip()
    if "BEGIN:VCALENDAR" in text.upper():
        return text
    try:
        raw = base64.b64decode("".join(text.split()), validate=True)
    except ValueError as err:
        raise MailError("not_calendar") from err
    return raw.decode(errors="replace")


def _parse(text: str) -> tuple[str, dict[str, Property]]:
    unfolded = re.sub(r"\n[ \t]", "", re.sub(r"\r\n?", "\n", text))
    method = ""
    props: dict[str, Property] | None = None
    inside = False
    for line in unfolded.split("\n"):
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT" and props is None:
            inside, props = True, {}
        elif upper == "END:VEVENT":
            inside = False
        elif ":" in line:
            name, params, value = _split(line)
            if inside:
                props.setdefault(name, (params, value))
            elif name == "METHOD":
                method = value.strip().upper()
    if props is None:
        raise MailError("no_event")
    return method, props


def _split(line: str) -> tuple[str, dict[str, str], str]:
    head, _, value = line.partition(":")
    name, *rest = head.split(";")
    pairs = (item.partition("=") for item in rest)
    params = {k.strip().upper(): v.strip().strip('"').upper() for k, _, v in pairs}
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
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", text).split())[:SUMMARY_LIMIT]
