"""Synthetic Outlook-style invites for the mail import tests (no real data)."""

from __future__ import annotations

import base64

UID = "uid-0001@example.invalid"


def invite(
    *,
    method: str = "REQUEST",
    uid: str = UID,
    sequence: int = 0,
    summary: str = "Urlaub",
    start: str = "DTSTART;VALUE=DATE:20261204",
    end: str = "DTEND;VALUE=DATE:20261210",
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
        f"SEQUENCE:{sequence}",
    ]
    if extra:
        lines.append(extra)
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"


def encoded(text: str) -> str:
    """As `imap.fetch_part` returns it: the base64 payload, wrapped in lines."""
    return base64.encodebytes(text.encode()).decode()
