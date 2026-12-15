# 0007. Tuning with live data

- Status: Accepted
- Date: 2026-12-15

## Context
Two live days showed a desk presence sensor that drops out many times a day, break questions that stack up unanswered, and a few rough edges in the tracker.

## Decision
- Presence that has lasted at least two minutes survives a dropout of less than two minutes. Anything shorter or less settled passes through unsmoothed, so a sensor that chatters while nobody is there is never read as a return. The first dropout after the last stretch of presence of two minutes or more is the start of the absence, also when it is reported later. The away timer and the auto-stop keep their deadlines from that original start, so they are never later than without smoothing; with the default away delay of five minutes the question reaches the phone at the same moment.
- The fallback threshold for a running PC, used only while the PC agent is dead, stays the midpoint of the 99th percentile of laptop with a sleeping PC and the 1st percentile of a PC in use. The two distributions are clearly apart; the few low readings of a PC in use are the two-minute window at wake and sleep edges, which no threshold separates.
- An unanswered break question counts as work. Each past break stays answerable until the next break is detected; then the older ones are settled as kept and are no longer offered. An explicit answer is never overwritten.
- A laptop that is idle when a desk return is confirmed is idle from the return, not from the next reading.
- A zone exit that is first seen after a restart counts the time in the office zone only up to the last reading before the restart.

## Consequences
Tests for these rules live in `tests/core/test_detection_tracker.py`, `tests/core/test_live_days.py`, `tests/core/test_tracker.py` and `tests/core/test_desk_return.py`. Raising the hold above the return debounce makes a single presence blip look like a return.
