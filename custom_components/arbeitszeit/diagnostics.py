"""Redacted diagnostics download (IMPLEMENTATION §2, §7.1).

Entity ids of the install and monitor serials stay out; what is left is what is
needed to see why the detection decided as it did.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data

from .core.model import ReviewStatus
from .engine import DETECTION_SOURCES, signal_values

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from . import ArbeitszeitConfigEntry

REDACT = set(DETECTION_SOURCES) | {
    "office_zone",
    "person",
    "einsatz_alarm",
    "einsatz_end",
}
LOG_ENTRIES = 50


def _redacted(reason: str, serials: list[str]) -> str:
    """The reasons name monitors by serial; the download must not."""
    for serial in sorted(serials, key=len, reverse=True):
        reason = reason.replace(serial, "<monitor>")
    return reason


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ArbeitszeitConfigEntry
) -> dict[str, Any]:
    runtime = entry.runtime_data
    data = runtime.data
    out: dict[str, Any] = {
        "options": async_redact_data(dict(entry.options), REDACT),
        "shadow": {
            "sessions": len(data.shadow_sessions),
            "pending": sum(
                s.review is ReviewStatus.PENDING for s in data.shadow_sessions
            ),
            "missed": len(data.missed_detections),
        },
    }
    engine = runtime.engine
    if engine is None:
        return out
    snap = engine.snapshot
    calib = engine.calib
    learner = engine.learner
    out["mode"] = engine.mode.value
    out["tracker"] = {
        "state": snap.state.value,
        "away_since": snap.away_since,
        "away_cause": snap.away_cause.value if snap.away_cause else None,
        "rearm_required": snap.rearm_required,
        "timers": {name: at.isoformat() for name, at in snap.timers.items()},
    }
    out["calibration"] = {
        "base_w": calib.base_w,
        "sleep_delta_w": calib.sleep_delta_w,
        "monitors_w": calib.monitors_w,
        "pc_use_w": calib.pc_use_w,
        "pc_use_p1_w": calib.pc_use_p1_w,
        "laptop_sleep_max_w": calib.laptop_sleep_max_w,
        "base_pinned": calib.base_pinned,
        "sleep_delta_pinned": calib.sleep_delta_pinned,
        "learned_laptop_inputs": len(calib.laptop_inputs),
        "unusable_monitors": len(calib.unusable_monitors),
    }
    out["learner"] = {
        "quiet": len(learner.quiet),
        "off_samples": len(learner.off_samples),
        "sleep_samples": len(learner.sleep_samples),
        "pc_use": len(learner.pc_use),
        "laptop_sleep": len(learner.laptop_sleep),
        "monitors": len(learner.monitors),
    }
    if engine.last is not None:
        serials = engine.monitor_serials()
        out["detection"] = {
            "verdict": engine.verdict,
            "signals": signal_values(engine.last.signals),
            "reasons": [
                *(_redacted(r, serials) for r in engine.last.reasons),
                *engine.extra_reasons,
            ],
            "adjusted_w": engine.last.adjusted_w,
        }
    out["detection_log"] = [
        {
            "at": entry_.at.isoformat(),
            "verdict": entry_.verdict,
            "signals": dict(entry_.signals),
            "mode": entry_.mode.value,
        }
        for entry_ in data.detection_log[-LOG_ENTRIES:]
    ]
    return out
