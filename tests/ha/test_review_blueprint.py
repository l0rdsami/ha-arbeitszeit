"""PR 10b: the review notification and its correction form (IMPLEMENTATION §5.5, §7.4).

The blueprint files of the repo are copied into a test HA and instantiated like a
user does. The integration is real; only the phone's notify service is replaced
(the boundary), so the notification and the "tap" can be checked.

The day (`simulate_day`): two detected sessions, 08:02-12:00 (with a break) and
14:00-16:00; the notification of each comes when it has ended (13:05, 17:05).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_mock_service,
)

from ._detect import (
    exactly,
    real_sessions,
    run_to,
    shadow_sessions,
    simulate_day,
    span,
    utc,
)
from ._helpers import entity_id

ROOT = Path(__file__).parents[2] / "blueprints"
FORM = "script.test_correct_detected"
OPEN = "sensor.arbeitszeit_open_reviews"
ACTIONS = ("OK", "NO", "FIX")
TITLES = {"OK": "Stimmt", "NO": "Stimmt nicht", "FIX": "Korrigieren"}


def load(kind: str, name: str) -> dict:
    return yaml.load(
        (ROOT / kind / f"{name}.yaml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )


async def _copy(hass, kind: str, name: str) -> None:
    target = Path(hass.config.path(f"blueprints/{kind}/arbeitszeit"))
    await hass.async_add_executor_job(target.mkdir, 0o755, True, True)
    await hass.async_add_executor_job(
        shutil.copy, ROOT / kind / f"{name}.yaml", target / f"{name}.yaml"
    )


async def install_review(hass, **inputs):
    """The review automation, with a fake phone; returns the phone's calls."""
    await _copy(hass, "automation", "erkennung_pruefen")
    phone = async_mock_service(hass, "notify", "mobile_app_test_phone")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "arbeitszeit/erkennung_pruefen.yaml",
                    "input": {
                        "notify_service": "notify.mobile_app_test_phone",
                        "correction_form": FORM,
                        "open_reviews": OPEN,
                        **inputs,
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()
    return phone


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


def asked(phone) -> list:
    """The review questions (not the clear_notification calls or refusals)."""
    return [
        c
        for c in phone
        if c.data.get("message") != "clear_notification"
        and not c.data.get("message", "").startswith("Nicht übernommen")
    ]


def refused(phone) -> list:
    """The „Nicht übernommen: …“ notices."""
    return [
        c for c in phone if c.data.get("message", "").startswith("Nicht übernommen")
    ]


def cleared(phone) -> list:
    return [c for c in phone if c.data.get("message") == "clear_notification"]


def tap(hass, kind: str, session_id: str):
    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": f"ARBEITSZEIT_REVIEW_{kind}_{session_id}"},
    )


async def tapped(hass, kind: str, session_id: str) -> None:
    tap(hass, kind, session_id)
    await hass.async_block_till_done()


def action_of(call, kind: str) -> dict:
    (found,) = [
        a
        for a in call.data["data"]["actions"]
        if a["action"].startswith(f"ARBEITSZEIT_REVIEW_{kind}_")
    ]
    return found


# -- the blueprint files -------------------------------------------------------------


def test_the_review_blueprint_is_a_german_automation_blueprint():
    doc = load("automation", "erkennung_pruefen")

    assert doc["blueprint"]["domain"] == "automation"
    assert doc["blueprint"]["name"].startswith("Arbeitszeit: ")
    assert doc["blueprint"]["description"]
    for key, item in doc["blueprint"]["input"].items():
        assert item.get("name"), f"input {key} has no label"


def test_the_blueprint_warns_that_the_built_in_notifications_make_it_double():
    """PR 11: the integration asks itself; both together ask twice."""
    description = load("automation", "erkennung_pruefen")["blueprint"]["description"]

    assert "Benachrichtigungen" in description
    assert "doppelt" in description


def test_the_correction_form_is_a_german_script_blueprint_with_labelled_fields():
    doc = load("script", "erkennung_korrigieren")

    assert doc["blueprint"]["domain"] == "script"
    assert doc["blueprint"]["name"].startswith("Arbeitszeit: ")
    assert {"beginn", "ende"} <= set(doc["fields"])
    for key, field in doc["fields"].items():
        assert field.get("name"), f"{key} has no label"
    for key, item in doc["blueprint"]["input"].items():
        assert item.get("name"), f"input {key} has no label"


# -- the notification ----------------------------------------------------------------


async def test_a_detected_session_asks_the_phone_with_three_actions(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    events = async_capture_events(hass, "arbeitszeit_shadow_review")
    await simulate_day(hass, freezer, until="13:10")

    (event,) = exactly(events, 1)
    (question,) = exactly(asked(phone), 1)
    session_id = event.data["session_id"]
    assert question.data["message"] == event.data["text"]
    assert question.data["message"].startswith("Erkannt: Mo 08:02–12:00")
    assert question.data["message"].endswith("Stimmt das?")
    data = question.data["data"]
    assert data["tag"] == f"arbeitszeit_review_{session_id}"
    assert [(a["action"], a["title"]) for a in data["actions"]] == [
        (f"ARBEITSZEIT_REVIEW_{kind}_{session_id}", TITLES[kind]) for kind in ACTIONS
    ]


async def test_every_detected_session_gets_its_own_question(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer)

    first, second = exactly(asked(phone), 2)
    ids = [s["id"] for s in shadow_sessions(hass_storage)]
    assert [
        action_of(c, "OK")["action"].removeprefix("ARBEITSZEIT_REVIEW_OK_")
        for c in (first, second)
    ] == ids
    assert first.data["data"]["tag"] != second.data["data"]["tag"]


async def test_nothing_is_asked_before_a_session_has_ended(hass, hass_storage, freezer):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="10:00")

    assert asked(phone) == []


async def test_the_question_goes_to_the_chosen_device_only(hass, hass_storage, freezer):
    phone = await install_review(hass)
    other = async_mock_service(hass, "notify", "mobile_app_other_phone")
    await simulate_day(hass, freezer, until="13:10")

    assert len(asked(phone)) == 1
    assert other == []


async def test_the_correction_action_opens_the_form(hass, hass_storage, freezer):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")

    (question,) = asked(phone)
    assert action_of(question, "FIX")["uri"] == f"entityId:{FORM}"
    assert "uri" not in action_of(question, "OK")
    assert "uri" not in action_of(question, "NO")


async def test_without_a_form_the_correction_action_has_no_link(
    hass, hass_storage, freezer
):
    phone = await install_review(hass, correction_form="")
    await simulate_day(hass, freezer, until="13:10")

    (question,) = asked(phone)
    assert "uri" not in action_of(question, "FIX")


# -- the taps ------------------------------------------------------------------------


async def test_stimmt_confirms_the_session_and_clears_the_question(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "OK", session["id"])

    (real,) = exactly(real_sessions(hass_storage), 1)
    assert span(real) == (utc("08:02"), utc("12:00"))
    assert shadow_sessions(hass_storage)[0]["review"] == "confirmed"
    (gone,) = exactly(cleared(phone), 1)
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_stimmt_nicht_rejects_the_session_and_books_nothing(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "NO", session["id"])

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "rejected"
    assert len(cleared(phone)) == 1


async def test_korrigieren_alone_reviews_nothing(hass, hass_storage, freezer):
    """The tap opens the form (the link); answering is the form's job."""
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "FIX", session["id"])

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    assert cleared(phone) == []


async def test_a_tap_answers_only_its_own_session(hass, hass_storage, freezer):
    await install_review(hass)
    await simulate_day(hass, freezer)
    first, second = exactly(shadow_sessions(hass_storage), 2)

    await tapped(hass, "OK", second["id"])

    reviews = [s["review"] for s in shadow_sessions(hass_storage)]
    assert reviews == ["pending", "confirmed"]
    assert first["id"] != second["id"]


async def test_other_notification_actions_are_ignored(hass, hass_storage, freezer):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")

    hass.bus.async_fire("mobile_app_notification_action", {"action": "SOMETHING_ELSE"})
    hass.bus.async_fire("mobile_app_notification_action", {})
    await hass.async_block_till_done()

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    assert cleared(phone) == []


async def test_an_old_question_can_still_be_answered_days_later(
    hass, hass_storage, freezer
):
    await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await run_to(hass, freezer, "2026-12-09 09:00", step=900)
    await tapped(hass, "OK", session["id"])

    assert len(real_sessions(hass_storage)) == 1


async def test_answering_twice_does_not_book_twice(hass, hass_storage, freezer):
    await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "OK", session["id"])
    await tapped(hass, "OK", session["id"])

    assert len(real_sessions(hass_storage)) == 1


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


async def test_a_correction_in_the_form_clears_the_question(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    entry = await simulate_day(hass, freezer, until="13:10")
    await install_form(hass, entry)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await run_form(hass, ende="2026-12-07 11:30:00")

    (gone,) = exactly(cleared(phone), 1)
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_a_review_answered_by_a_service_call_clears_the_question(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await review_by_service(hass, session["id"], "reject")

    (gone,) = exactly(cleared(phone), 1)
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_only_the_answered_question_is_cleared(hass, hass_storage, freezer):
    phone = await install_review(hass)
    await simulate_day(hass, freezer)
    first, second = exactly(shadow_sessions(hass_storage), 2)

    await review_by_service(hass, second["id"], "confirm")

    (gone,) = exactly(cleared(phone), 1)
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{second['id']}"
    assert first["id"] != second["id"]


async def test_a_new_question_is_not_cleared_by_the_next_detection(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer)  # a second detection comes after the first

    assert cleared(phone) == []


async def test_a_tap_on_a_question_that_was_answered_elsewhere_only_clears_it(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    await review_by_service(hass, session["id"], "reject")
    before = len(cleared(phone))

    await tapped(hass, "OK", session["id"])  # the question was still on the phone

    assert real_sessions(hass_storage) == []  # nothing is booked
    assert shadow_sessions(hass_storage)[0]["review"] == "rejected"
    assert len(cleared(phone)) > before
    assert refused(phone) == []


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


async def test_a_refused_stimmt_tells_the_phone_why_and_keeps_the_question(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer)
    _, second = exactly(shadow_sessions(hass_storage), 2)
    await overlap_the_second_session(hass)

    await tapped(hass, "OK", second["id"])

    (notice,) = exactly(refused(phone), 1)
    assert notice.data["message"].startswith("Nicht übernommen: ")
    assert "überschneidet" in notice.data["message"]  # the German error text
    assert shadow_sessions(hass_storage)[1]["review"] == "pending"
    assert len(real_sessions(hass_storage)) == 1  # only the one added by hand
    assert [
        c.data["data"]["tag"] for c in cleared(phone)
    ] == []  # the question stays, „Korrigieren“ is still possible


async def test_a_refused_stimmt_does_not_stop_the_next_taps(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    await simulate_day(hass, freezer)
    first, second = exactly(shadow_sessions(hass_storage), 2)
    await overlap_the_second_session(hass)
    await tapped(hass, "OK", second["id"])  # refused

    await tapped(hass, "OK", first["id"])

    assert [s["review"] for s in shadow_sessions(hass_storage)] == [
        "confirmed",
        "pending",
    ]
    assert len(refused(phone)) == 1


# -- a reload is not an answer -------------------------------------------------------


async def test_a_reload_keeps_the_open_questions_on_the_phone(
    hass, hass_storage, freezer
):
    """The sensor goes unavailable while the integration reloads; that is not an
    answer, so no question is cleared and the review stays pending."""
    phone = await install_review(hass)
    entry = await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert cleared(phone) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    assert len(asked(phone)) == 1  # and nothing is asked a second time
    await tapped(hass, "OK", session["id"])  # the old question still works
    assert len(real_sessions(hass_storage)) == 1


async def test_an_options_change_does_not_clear_the_questions(
    hass, hass_storage, freezer
):
    phone = await install_review(hass)
    entry = await simulate_day(hass, freezer, until="13:10")

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "away_delay": 7}
    )  # a detection setting: the entry reloads
    await hass.async_block_till_done()

    assert cleared(phone) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
