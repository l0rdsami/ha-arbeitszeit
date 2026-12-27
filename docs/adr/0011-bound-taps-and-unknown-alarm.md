# 0011. Bound notification taps, an unknown alarm after a start

- Status: Accepted
- Date: 2026-12-26

## Decision
- Every button that changes a session or an Einsatz carries what its notification was about: `ARBEITSZEIT_STOP:<session>`, `_DISCARD:<session>`, `_EINSATZ_ENDED:<call session>` and `_STOP_LEFT`, `_STOP_NOW`, `_CONTINUE` as `:<session>:<asked_at>`, the question's start in epoch seconds (`TrackerSnapshot.asked_at`). The tracker ignores a tap whose session is not the open one, whose Einsatz is not the open call, or whose question was asked at another moment (a later absence of the same session). The panel and the services send no binding and are not checked.
- A tap without a binding (a notification of v1.0.0 to v1.0.2) changes nothing and is ignored silently since v1.4.0 (0024). The question of an older snapshot is not sent again after the update; it is answered in the panel or by `arbeitszeit.stop`.
- Break answers carry the break ID, which is unique and leaves `pending_breaks` when the break is answered, replaced, dropped or its session discarded; no further binding is needed.
- A session split at midnight is still one stored session with one ID (the ledger cuts it by day), so its buttons keep working.
- `tracker.restore` decides nothing while the alarm is unknown or unavailable. `EinsatzSnapshot.unseen` marks a call whose alarm was not read since the start; it persists over restarts. First known reading `on`: the same call goes on and a question that was only asked for lack of a reading is cleared. First known reading `off`, or `einsatz_unknown` (5 min) running out: the question "Einsatz läuft noch?". A call whose alarm was known `off` and turns `on` is a new call, as before. `einsatz_end` ends the call in every case. Leaving home does not confirm while the alarm is unknown; the first time the person is seen away is kept (`EinsatzSnapshot.left_at`) and decides at the first known value: `on` confirms if that was within the ten minutes of the alarm and the person is still away at that reading (the window does not expire while the alarm is unknown); `off` asks, and leaving within the ten minutes afterwards still confirms, unless the person had already left while the alarm was unknown, in which case nothing is confirmed. If the alarm is already known `off` at the restart, leaving within the ten minutes still confirms, as in earlier versions. Each start resets the five minutes.
- `EinsatzSnapshot.cut_at` holds the start the user gave an unconfirmed Einsatz. Leaving home cuts the work there; `confirm_einsatz` still matches the alarm time.
- `ClipWork` runs after the open work was closed, with the time the work ended, so breaks after the alarm of open work are clipped or dropped by the same `Engine._clip_work`, including `pending_breaks` and `break_sessions`. A waiting break whose times were clipped is asked again with the new times; a dropped one clears the question.

## Consequences
Old snapshots load, because the new fields have defaults. Tests: `tests/ha/test_late_taps.py`, `tests/core/test_restart_einsatz.py`, `tests/ha/test_restart_einsatz.py`, `tests/ha/test_einsatz_cut.py`, `tests/ha/test_snapshot_compat.py`.
