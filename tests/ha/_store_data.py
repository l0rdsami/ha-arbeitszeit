"""Hand-written storage file contents (synthetic data) shared by the store tests."""

from __future__ import annotations

from copy import deepcopy

KEY = "arbeitszeit.data"

POPULATED: dict = {
    "sessions": [
        {
            "id": "s1",
            "kind": "work",
            "start": "2026-12-01T07:12:00+00:00",
            "end": "2026-12-01T11:30:00+00:00",
            "source": "detected",
            "note": "morning",
            "breaks": [
                {
                    "id": "b1",
                    "start": "2026-12-01T09:05:00+00:00",
                    "end": "2026-12-01T09:45:00+00:00",
                    "status": "deducted",
                }
            ],
            "confirmed": True,
            "no_credit": False,
            "employer_credit_minutes": None,
            "credit_next_day": None,
        },
        {
            "id": "s2",
            "kind": "einsatz",
            "start": "2026-12-01T19:00:00+00:00",
            "end": None,
            "source": "manual",
            "note": "",
            "breaks": [],
            "confirmed": False,
            "no_credit": True,
            "employer_credit_minutes": 20,
            "credit_next_day": True,
        },
    ],
    "absences": [
        {
            "id": "a1",
            "date": "2026-12-24",
            "kind": "urlaub",
            "source": "manual",
            "note": "holiday trip",
        },
        {
            "id": "a2",
            "date": "2026-12-02",
            "kind": "buerotag",
            "source": "zone",
            "note": "",
        },
    ],
    "schedules": [
        {"valid_from": "2026-01-01", "minutes": [420, 420, 420, 420, 420, 0, 0]},
        {"valid_from": "2026-03-01", "minutes": [525, 525, 525, 525, 0, 0, 0]},
    ],
    "adjustments": [
        {"id": "j1", "date": "2026-12-02", "minutes": -90, "reason": "carry-over"}
    ],
    "bookings": [{"date": "2026-12-01", "minutes": 435, "note": "booked"}],
    "balance_base": {"start_date": "2026-11-01", "start_minutes": 150},
    "snapshot": {
        "state": "away",
        "open_session_id": "s1",
        "away_since": "2026-12-01T09:05:00+00:00",
        "away_cause": "desk",
        "asked_at": None,
        "rearm_required": True,
        "einsatz": {"alarm_at": "2026-12-01T19:00:00+00:00", "phase": "pending"},
        "timers": {"away": "2026-12-01T09:10:00+00:00"},
        "reminder_sent_week": "2026-W49",
    },
    "detection_log": [
        {
            "at": "2026-12-01T07:10:00+00:00",
            "verdict": "start_ok",
            "signals": {"at_desk": True, "power_w": 168.5, "reason": "ok"},
            "mode": "shadow",
        }
    ],
    "holidays": {
        "2026": {"Neujahrstag": {"datum": "2026-01-01", "hinweis": ""}},
        "2027": {"Neujahrstag": {"datum": "2027-01-01", "hinweis": ""}},
    },
    "holidays_fetched_at": "2026-11-30T03:00:00+00:00",
}


def populated() -> dict:
    return deepcopy(POPULATED)


def file_of(data: dict, version: int = 1, minor: int = 1) -> dict:
    """The wrapper Home Assistant puts around stored data."""
    return {"version": version, "minor_version": minor, "key": KEY, "data": data}


def same_facts(saved, original) -> bool:
    """`saved` holds everything `original` does; keys it adds only hold defaults."""
    if isinstance(original, dict) and isinstance(saved, dict):
        return (
            all(
                same_facts(saved[k], v) if k in original else v in (None, [], {}, False)
                for k, v in saved.items()
            )
            and original.keys() <= saved.keys()
        )
    return saved == original
