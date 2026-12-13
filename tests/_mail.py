import base64

UID = "uid-0001@example.invalid"


def invite(
    *,
    method: str = "REQUEST",
    uid: str = UID,
    sequence: int | None = 0,
    summary: str = "Urlaub",
    start: str | None = "DTSTART;VALUE=DATE:20261204",
    end: str | None = "DTEND;VALUE=DATE:20261210",
    extra: str = "",
) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"METHOD:{method}",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"SUMMARY:{summary}",
        start,
        end,
        None if sequence is None else f"SEQUENCE:{sequence}",
        extra or None,
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(line for line in lines if line is not None) + "\r\n"


def encoded(text: str) -> str:
    return base64.encodebytes(text.encode()).decode()
