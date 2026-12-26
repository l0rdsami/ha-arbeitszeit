# 0003. Unknown readings and restarts

- Status: Accepted
- Date: 2026-12-13 (recorded from inline comments)

(Partly replaced by 0018: the estimate rules for calls are replaced by 0018.)

## Context
Sensors drop out, and Home Assistant restarts while a session runs. Neither may start, stop or move a session.

## Decision
- An unknown reading is never a "no". The re-arm block after a stop is lifted by any known reading that rules out a start (not at the desk, laptop not in use, or PC active); an unknown reading never lifts it. An unknown KVM holds its wait instead of restarting it. A monitor poll that is unavailable or empty counts as unknown, whatever is stored.
- Not configured is not unknown: an amp that was not picked is off and a music entity that was not picked is not playing, while a picked one that is missing or unavailable is unknown.
- A configured person whose state stays unknown stops the base-load learning and shows up in the reasons.
- Timers that fell due during downtime fire with their original deadline, earliest first. A stop is back-dated to when it really happened, not to the boot.
- A start debounce or a desk return that fell due during downtime is decided only by its own callback or by the next reading, never by another timer firing first.
- After a restart, the alarm automation's run is gone. A helper reading "off" is then not the end of a call; the user is asked instead, unless the alarm is still unknown after the start (0011).
- There is never more than one open work session. On start, the engine adopts a running manual session. A tracker snapshot that names an open detected session missing from the data recreates it with its id and start.

## Consequences
Tests for these rules live in `tests/core/test_tracker.py` and `tests/ha/test_detection_restart.py`. A change that "simplifies" unknown into false breaks them.
