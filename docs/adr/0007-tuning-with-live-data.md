# 0007. Tuning with live data

- Status: Accepted
- Date: 2026-12-15

## Context
Two live days showed a desk presence sensor that drops out many times a day, break questions that stack up unanswered, and a few rough edges in the tracker.

## Decision
- The desk presence sensor drops out many times a day. Smoothing it was tried and dropped: in the tracker it moved `away_since`, timers and questions; for display and log alone it saved little and delayed re-evaluation after a return. The tracker and the display use the raw reading.
- The fallback threshold for a running PC, used only while the PC agent is dead, stays the midpoint of the 99th percentile of laptop with a sleeping PC and the 1st percentile of a PC in use. The two distributions are clearly apart; the few low readings of a PC in use are the two-minute window at wake and sleep edges, which no threshold separates.
- A base or sleep load counts as known when the user fixed it or it differs from the default, that is, it was learned. A learned sleep load also proves the base load, which may really measure as the default. Until the sleep load is known, readings with the PC asleep do not move the base load; the first learned base is not a hardware step; the monitor load is learned only once both are known. Treating the defaults as measured could give a negative base or monitor load, and an idle desk could start a session.
- After „Weiterarbeiten“ to a desk question, the next question needs a desk return as long as a normal one (`desk_return_debounce`); time at the desk before the tap counts. A single reading while walking past ended the hold and the same question came back five minutes later. A return that is due counts even if a reading or the tap is processed before the timer callback, or first after a restart; otherwise the hold could stay for good, and one extra question is better than a session that runs on unnoticed.
- An unanswered break question counts as work. Each past break stays answerable until the next break is detected; then the older ones are settled as kept and are no longer offered. An explicit answer is never overwritten.
- A laptop that is idle when a desk return is confirmed is idle from the return, not from the next reading. A return that only ends the hold after „Weiterarbeiten“ books no break, so an idle laptop there is idle from the moment the return counts, not from its start, which may lie before the tap; a return already due at the tap counts with the tap. When that moment is processed late (suspended host, stalled loop, restart), the question comes no earlier than the processing, so the session is never closed without the chance to answer. An unknown laptop reading is never idle.
- A restart pauses the office zone time at the last reading before it; counting resumes with the first known reading in the zone. Downtime, midnight and an unavailable location credit nothing; a restart inside the zone can cost the minutes since the last stored reading (up to about five more).
- A presence reading that is unknown cancels a pending desk return but fires no overdue timer; only a known empty desk does. In a hold after „Weiterarbeiten“, a return that is already due counts first, also before an unknown reading. A deleted running call stays deleted while the alarm it belonged to is still on, also across a restart, and its phone notification is cleared without an end message.
- A quoted-printable calendar part is decoded only when the mail declares it (the `content_transfer_encoding` that `imap.fetch_part` returns, passed on by the blueprint). Sniffing the text cannot tell it from plain text with an equals sign, such as `VALUE=DATE`.

## Consequences
Tests for these rules live in `tests/ha/test_desk_return.py`, `tests/core/test_live_days.py`, `tests/core/test_tracker.py`, `tests/core/test_desk_return.py` and `tests/ha/test_amp_optional.py`.
