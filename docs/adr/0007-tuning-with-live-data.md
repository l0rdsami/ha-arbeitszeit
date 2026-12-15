# 0007. Tuning with live data

- Status: Accepted
- Date: 2026-12-15

## Context
Two live days showed a desk presence sensor that drops out many times a day, break questions that stack up unanswered, and a few rough edges in the tracker.

## Decision
- The desk presence sensor drops out many times a day. Only what is shown (verdict, reasons, cards) and recorded (detection log) holds the last verdict for two minutes of continuous absence. The tracker always gets the raw reading: its away delay already absorbs the flicker, and any smoothing in front of it would move `away_since`, timers and questions, and break after a restart or an unknown reading.
- The fallback threshold for a running PC, used only while the PC agent is dead, stays the midpoint of the 99th percentile of laptop with a sleeping PC and the 1st percentile of a PC in use. The two distributions are clearly apart; the few low readings of a PC in use are the two-minute window at wake and sleep edges, which no threshold separates.
- An unanswered break question counts as work. Each past break stays answerable until the next break is detected; then the older ones are settled as kept and are no longer offered. An explicit answer is never overwritten.
- A laptop that is idle when a desk return is confirmed is idle from the return, not from the next reading. An unknown laptop reading is never idle.
- A restart pauses the office zone time at the last reading before it; counting resumes with the first known reading in the zone. Downtime, midnight and an unavailable location credit nothing.
- A presence reading that is unknown cancels a pending desk return. A deleted running call stays deleted until its alarm has gone off once, also across a restart.
- A quoted-printable calendar part is decoded only when the mail declares it (the `content_transfer_encoding` that `imap.fetch_part` returns, passed on by the blueprint). Sniffing the text cannot tell it from plain text with an equals sign, such as `VALUE=DATE`.

## Consequences
Tests for these rules live in `tests/ha/test_desk_return.py`, `tests/core/test_live_days.py`, `tests/core/test_tracker.py` and `tests/core/test_desk_return.py`.
