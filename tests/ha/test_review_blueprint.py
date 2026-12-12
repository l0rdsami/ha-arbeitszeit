"""The correction form blueprint (IMPLEMENTATION §5.5, §7.4), run like a user does.

The blueprint file of the repo is copied into a test HA and instantiated as a script.

The day (`simulate_day`): two detected sessions, 08:02-12:00 (with a break) and
14:00-16:00; the notification of each comes when it has ended (13:05, 17:05).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    async_mock_service,
)

from ._detect import (
    exactly,
    real_sessions,
    shadow_sessions,
    simulate_day,
    span,
    utc,
)
from ._helpers import entity_id

ROOT = Path(__file__).parents[2] / "blueprints"
FORM = "script.test_correct_detected"


async def _copy(hass, kind: str, name: str) -> None:
    target = Path(hass.config.path(f"blueprints/{kind}/arbeitszeit"))
    await hass.async_add_executor_job(target.mkdir, 0o755, True, True)
    await hass.async_add_executor_job(
        shutil.copy, ROOT / kind / f"{name}.yaml", target / f"{name}.yaml"
    )


async def install_form(hass, entry) -> None:
    """The correction form as a script, like the PR 7 forms."""
    await _copy(hass, "script", "erkennung_korrigieren")
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "test_correct_detected": {
                    "use_blueprint": {
                        "path": "arbeitszeit/erkennung_korrigieren.yaml",
                        "input": {
                            "open_reviews": entity_id(
                                entry, hass, "sensor", "shadow_open_reviews"
                            )
                        },
                    }
                }
            }
        },
    )
    await hass.async_block_till_done()
    hass.data["toasts"] = async_mock_service(hass, "persistent_notification", "create")


# -- the blueprint files -------------------------------------------------------------


# -- the notification ----------------------------------------------------------------


# -- the taps ------------------------------------------------------------------------


# -- the correction form -------------------------------------------------------------


async def run_form(hass, **fields) -> None:
    await hass.services.async_call(
        "script", "test_correct_detected", fields, blocking=True
    )
    await hass.async_block_till_done()


async def test_the_form_corrects_the_end_and_keeps_the_detected_start(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await run_form(hass, ende="2026-12-07 11:30:00")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("08:02"), utc("11:30"))
    shadow = shadow_sessions(hass_storage)[0]
    assert shadow["id"] == session["id"]
    assert shadow["review"] == "corrected"
    assert shadow["end_deviation_s"] == -30 * 60
    assert shadow["start_deviation_s"] == 0


async def test_the_form_corrects_the_start_and_keeps_the_detected_end(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)

    await run_form(hass, beginn="2026-12-07 07:45:00")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("07:45"), utc("12:00"))


async def test_the_form_corrects_both_times(hass, hass_storage, freezer):
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)

    await run_form(hass, beginn="2026-12-07 08:10:00", ende="2026-12-07 12:15:00")

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("08:10"), utc("12:15"))


async def test_the_form_refuses_to_guess_between_several_open_reviews(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer)
    await install_form(hass, entry)
    exactly(shadow_sessions(hass_storage), 2)

    await run_form(hass, ende="2026-12-07 11:30:00")

    assert real_sessions(hass_storage) == []
    assert [s["review"] for s in shadow_sessions(hass_storage)] == [
        "pending",
        "pending",
    ]
    (toast,) = hass.data["toasts"]
    assert "Mo 08:02" in toast.data["message"]  # lists the candidates
    assert "Mo 14:00" in toast.data["message"]


async def test_the_form_takes_the_only_open_review_and_tells_which(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)

    await run_form(hass, ende="2026-12-07 11:30:00")

    assert [s["review"] for s in shadow_sessions(hass_storage)] == ["corrected"]
    (toast,) = hass.data["toasts"]
    assert "Mo 08:02" in toast.data["message"]


async def test_the_form_can_name_the_session(hass, hass_storage, freezer):
    entry = await simulate_day(hass, freezer)
    await install_form(hass, entry)
    _, second = exactly(shadow_sessions(hass_storage), 2)

    await run_form(hass, sitzung=second["id"], ende="2026-12-07 15:30:00")

    assert [s["review"] for s in shadow_sessions(hass_storage)] == [
        "pending",
        "corrected",
    ]
    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("14:00"), utc("15:30"))


async def test_the_form_without_times_changes_nothing_and_says_so(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)

    await run_form(hass)

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    (toast,) = hass.data["toasts"]
    assert "Beginn" in toast.data["message"]


async def test_the_form_with_nothing_to_review_says_so(hass, hass_storage, freezer):
    entry = await simulate_day(hass, freezer, until="10:00")  # none has ended
    await install_form(hass, entry)

    await run_form(hass, ende="2026-12-07 11:30:00")

    assert real_sessions(hass_storage) == []
    (toast,) = hass.data["toasts"]
    assert "Prüfung" in toast.data["message"]


async def test_the_form_shows_a_refusal_as_the_error_of_the_service(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, ende="2026-12-07 07:00:00")  # before the start

    assert err.value.translation_key == "end_before_start"
    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"


# -- the question goes away however the review is answered ---------------------------


async def review_by_service(hass, session_id: str, decision: str, **times) -> None:
    await hass.services.async_call(
        "arbeitszeit",
        "review_shadow",
        {"session_id": session_id, "decision": decision, **times},
        blocking=True,
    )
    await hass.async_block_till_done()


# -- a refused answer says so --------------------------------------------------------


async def overlap_the_second_session(hass) -> None:
    await hass.services.async_call(
        "arbeitszeit",
        "add_session",
        {
            "date": "2026-12-07",
            "start": "14:30:00",
            "end": "15:00:00",
            "kind": "work",
        },
        blocking=True,
    )


# -- a reload is not an answer -------------------------------------------------------
