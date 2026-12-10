"""PR 11: the integration asks for the review itself (IMPLEMENTATION §5.5, §7.4).

No automation is needed: with a notification script in the options, every detected
session sends the question through that script, the taps are answered by the
integration and a question that was answered goes away. The script is the boundary:
the script's own service is replaced (its fields are `persons`, `title`,
`message`, `data`), everything else is the real integration. There is never a
`notify.*` call.

The day (`simulate_day`): two detected sessions, 08:02-12:00 and 14:00-16:00; the
question of each comes when it has ended (13:05, 17:05).
"""

from __future__ import annotations

import pytest
from homeassistant.core import ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant_custom_component.common import async_mock_service

from ._detect import (
    ENTITY,
    _moment,
    exactly,
    real_sessions,
    run_to,
    setup_detection,
    shadow_sessions,
    simulate_day,
)
from .test_options_flow import open_step, submit

SCRIPT = "script.test_notify_people"
PERSON = ENTITY["person"]
OTHER_PERSON = "person.test_partner"
TITLES = {"OK": "Stimmt", "NO": "Stimmt nicht", "FIX": "Korrigieren"}
FORM = "script.test_correct_detected"
ON = {"notify_script": SCRIPT, "notify_persons": [PERSON]}


def phone_of(hass) -> list:
    """The notify script (the boundary); returns the calls of `script.<id>`."""
    return async_mock_service(hass, "script", "test_notify_people")


def v(call) -> dict:
    """What the script receives: persons, title, message, data."""
    assert (call.domain, call.service) == ("script", "test_notify_people")
    return call.data


def notify_calls(hass) -> list:
    """Every service call in the `notify` domain, whoever makes it."""
    seen: list = []
    hass.bus.async_listen(
        "call_service",
        lambda e: seen.append(e.data) if e.data["domain"] == "notify" else None,
    )
    return seen


def asked(calls) -> list:
    return [
        c
        for c in calls
        if v(c).get("message") != "clear_notification"
        and not v(c).get("message", "").startswith("Nicht übernommen")
    ]


def cleared(calls) -> list:
    return [c for c in calls if v(c).get("message") == "clear_notification"]


def refused(calls) -> list:
    return [c for c in calls if v(c).get("message", "").startswith("Nicht übernommen")]


def action_of(call, kind: str) -> dict:
    (found,) = [
        a
        for a in v(call)["data"]["actions"]
        if a["action"].startswith(f"ARBEITSZEIT_REVIEW_{kind}_")
    ]
    return found


async def tapped(hass, kind: str, session_id: str) -> None:
    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": f"ARBEITSZEIT_REVIEW_{kind}_{session_id}"},
    )
    await hass.async_block_till_done()


async def review(hass, session_id: str, decision: str, **times) -> None:
    await hass.services.async_call(
        "arbeitszeit",
        "review_shadow",
        {"session_id": session_id, "decision": decision, **times},
        blocking=True,
    )
    await hass.async_block_till_done()


# -- sending -------------------------------------------------------------------------


async def test_a_detected_session_asks_the_phone_with_three_actions(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    (session,) = exactly(shadow_sessions(hass_storage), 1)
    (question,) = exactly(asked(phone), 1)
    assert v(question)["title"] == "Arbeitszeit"
    assert v(question)["message"].startswith("Erkannt: Mo 08:02–12:00")
    assert v(question)["message"].endswith("Stimmt das?")
    data = v(question)["data"]
    assert data["tag"] == f"arbeitszeit_review_{session['id']}"
    assert [(a["action"], a["title"]) for a in data["actions"]] == [
        (f"ARBEITSZEIT_REVIEW_{kind}_{session['id']}", TITLES[kind])
        for kind in ("OK", "NO", "FIX")
    ]


async def test_every_detected_session_gets_its_own_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)

    first, second = exactly(asked(phone), 2)
    ids = [s["id"] for s in shadow_sessions(hass_storage)]
    assert [v(first)["data"]["tag"], v(second)["data"]["tag"]] == [
        f"arbeitszeit_review_{i}" for i in ids
    ]


async def test_the_question_goes_to_every_configured_person(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(
        hass,
        freezer,
        until="13:10",
        options={**ON, "notify_persons": [PERSON, OTHER_PERSON]},
    )

    (question,) = exactly(asked(phone), 1)
    assert v(question)["persons"] == [PERSON, OTHER_PERSON]


async def test_without_chosen_persons_the_configured_person_is_asked(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options={"notify_script": SCRIPT})

    (question,) = exactly(asked(phone), 1)
    assert v(question)["persons"] == [PERSON]


async def test_a_review_question_has_the_script_variables_and_the_action_data(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    (question,) = exactly(asked(phone), 1)
    assert set(v(question)) == {"persons", "title", "message", "data"}
    assert v(question)["persons"] == [PERSON]
    assert (question.domain, question.service) == ("script", "test_notify_people")


async def test_there_is_never_a_notify_call(hass, hass_storage, freezer):
    phone = phone_of(hass)
    seen = notify_calls(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    await tapped(hass, "OK", session["id"])
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert phone  # the script was used ...
    assert seen == []  # ... and notify never


async def test_nothing_is_asked_before_a_session_has_ended(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="10:00", options=ON)

    assert phone == []


async def test_without_a_script_no_question_is_pushed(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10")

    assert phone == []
    assert len(shadow_sessions(hass_storage)) == 1  # the detection itself runs


async def test_the_switch_turns_the_notifications_off(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(
        hass, freezer, until="13:10", options={**ON, "notifications": False}
    )

    assert phone == []


async def test_the_notifications_are_on_by_default_once_a_script_is_set(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)  # no switch value

    assert len(asked(phone)) == 1


async def test_a_script_that_fails_does_not_break_the_detection(
    hass, hass_storage, freezer, caplog
):
    async def broken(call: ServiceCall) -> None:
        raise HomeAssistantError("script is gone")

    hass.services.async_register("script", "test_notify_people", broken)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    assert len(shadow_sessions(hass_storage)) == 1
    assert "script is gone" in caplog.text


async def test_the_correction_action_opens_the_chosen_form(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(
        hass, freezer, until="13:10", options={**ON, "correction_form": FORM}
    )

    (question,) = asked(phone)
    assert action_of(question, "FIX")["uri"] == f"entityId:{FORM}"
    assert "uri" not in action_of(question, "OK")
    assert "uri" not in action_of(question, "NO")


async def test_without_a_form_the_correction_action_opens_the_action_tester(
    hass, hass_storage, freezer
):
    """The integration creates no script. Without one the tap opens the page where
    `arbeitszeit.review_shadow` (decision correct) can be run by hand."""
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    (question,) = asked(phone)
    assert action_of(question, "FIX")["uri"] == "/developer-tools/action"


async def test_an_old_question_is_not_asked_again_after_a_restart(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    assert len(asked(phone)) == 1

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, "13:30")

    assert len(asked(phone)) == 1
    assert cleared(phone) == []


# -- the taps ------------------------------------------------------------------------


async def test_stimmt_confirms_the_session_and_clears_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "OK", session["id"])

    assert len(real_sessions(hass_storage)) == 1
    assert shadow_sessions(hass_storage)[0]["review"] == "confirmed"
    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_stimmt_nicht_rejects_the_session_and_books_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "NO", session["id"])

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "rejected"
    assert len(cleared(phone)) == 1


async def test_the_clearing_goes_through_the_script_with_the_tag(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "OK", session["id"])

    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["persons"] == [PERSON]
    assert v(gone)["data"] == {"tag": f"arbeitszeit_review_{session['id']}"}


async def test_korrigieren_alone_reviews_nothing(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "FIX", session["id"])

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    assert cleared(phone) == []


async def test_a_tap_answers_only_its_own_session(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)
    first, second = exactly(shadow_sessions(hass_storage), 2)

    await tapped(hass, "OK", second["id"])

    assert [s["review"] for s in shadow_sessions(hass_storage)] == [
        "pending",
        "confirmed",
    ]
    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["data"]["tag"] == f"arbeitszeit_review_{second['id']}"
    assert first["id"] != second["id"]


async def test_other_notification_actions_are_ignored(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    hass.bus.async_fire("mobile_app_notification_action", {"action": "SOMETHING_ELSE"})
    hass.bus.async_fire("mobile_app_notification_action", {})
    await hass.async_block_till_done()

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    assert cleared(phone) == []


async def test_taps_are_ignored_while_the_notifications_are_off(
    hass, hass_storage, freezer
):
    """A user with the optional blueprint and the switch off: the blueprint answers."""
    phone = phone_of(hass)
    await simulate_day(
        hass, freezer, until="13:10", options={**ON, "notifications": False}
    )
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "OK", session["id"])

    assert real_sessions(hass_storage) == []
    assert phone == []


async def test_an_old_question_can_still_be_answered_days_later(
    hass, hass_storage, freezer
):
    phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await run_to(hass, freezer, "2026-12-09 09:00", step=900)
    await tapped(hass, "OK", session["id"])

    assert len(real_sessions(hass_storage)) == 1


async def test_a_tap_on_a_question_that_was_answered_elsewhere_only_clears_it(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    await review(hass, session["id"], "reject")
    before = len(cleared(phone))

    await tapped(hass, "OK", session["id"])  # the question was still on the phone

    assert real_sessions(hass_storage) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "rejected"
    assert len(cleared(phone)) > before
    assert refused(phone) == []


async def test_a_tap_on_an_unknown_question_only_clears_it(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)

    await tapped(hass, "OK", "no-such-session")

    assert real_sessions(hass_storage) == []
    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["data"]["tag"] == "arbeitszeit_review_no-such-session"
    assert refused(phone) == []


# -- a refused answer ----------------------------------------------------------------


async def overlap_the_second_session(hass) -> None:
    await hass.services.async_call(
        "arbeitszeit",
        "add_session",
        {"date": "2026-12-07", "start": "14:30:00", "end": "15:00:00", "kind": "work"},
        blocking=True,
    )


async def test_a_refused_stimmt_says_why_and_keeps_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)
    _, second = exactly(shadow_sessions(hass_storage), 2)
    await overlap_the_second_session(hass)
    hass.config.language = "de"

    await tapped(hass, "OK", second["id"])

    (notice,) = exactly(refused(phone), 1)
    assert v(notice)["message"].startswith("Nicht übernommen: ")
    assert "überschneidet" in v(notice)["message"]  # the German error text
    assert shadow_sessions(hass_storage)[1]["review"] == "pending"
    assert len(real_sessions(hass_storage)) == 1  # only the one added by hand
    assert cleared(phone) == []


async def test_a_refusal_in_english_still_says_it_in_a_sentence(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)
    _, second = exactly(shadow_sessions(hass_storage), 2)
    await overlap_the_second_session(hass)

    await tapped(hass, "OK", second["id"])  # language is en

    (notice,) = exactly(refused(phone), 1)
    assert len(v(notice)["message"]) > len("Nicht übernommen: ") + 5


async def test_a_refusal_does_not_stop_the_next_taps(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)
    first, second = exactly(shadow_sessions(hass_storage), 2)
    await overlap_the_second_session(hass)
    await tapped(hass, "OK", second["id"])  # refused

    await tapped(hass, "OK", first["id"])

    assert [s["review"] for s in shadow_sessions(hass_storage)] == [
        "confirmed",
        "pending",
    ]
    assert len(refused(phone)) == 1


# -- the question goes away however the review is answered ---------------------------


async def test_a_correction_clears_the_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await review(hass, session["id"], "correct", end="2026-12-07 11:30:00")

    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


@pytest.mark.parametrize("decision", ["confirm", "reject"])
async def test_a_service_call_clears_the_question(
    hass, hass_storage, freezer, decision
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await review(hass, session["id"], decision)

    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_only_the_answered_question_is_cleared(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)
    first, second = exactly(shadow_sessions(hass_storage), 2)

    await review(hass, second["id"], "confirm")

    (gone,) = exactly(cleared(phone), 1)
    assert v(gone)["data"]["tag"] == f"arbeitszeit_review_{second['id']}"
    assert first["id"] != second["id"]


async def test_a_new_detection_clears_no_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)  # two detections, none answered

    assert cleared(phone) == []


async def test_nothing_is_cleared_without_a_script(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10")
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await review(hass, session["id"], "reject")

    assert phone == []


# -- unload --------------------------------------------------------------------------


async def test_after_the_unload_nothing_is_sent_and_no_tap_is_answered(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    before = len(phone)

    await tapped(hass, "OK", session["id"])
    hass.bus.async_fire(
        "arbeitszeit_shadow_review",
        {"session_id": "x", "text": "Erkannt: …. Stimmt das?"},
    )
    await hass.async_block_till_done()

    assert len(phone) == before
    assert real_sessions(hass_storage) == []


async def test_a_reload_does_not_answer_a_tap_twice(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    await tapped(hass, "OK", session["id"])

    assert len(real_sessions(hass_storage)) == 1
    assert len(cleared(phone)) == 1  # one listener, not two


# -- the options ---------------------------------------------------------------------


async def test_the_notifications_are_set_in_the_options(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="10:00")
    result = await open_step(hass, entry, "notifications")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "notifications"

    result = await submit(
        hass,
        result,
        {
            "notify_script": SCRIPT,
            "notify_persons": [PERSON, OTHER_PERSON],
            "notifications": True,
            "correction_form": FORM,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["notify_script"] == SCRIPT
    assert entry.options["notify_persons"] == [PERSON, OTHER_PERSON]
    assert entry.options["notifications"] is True
    assert entry.options["correction_form"] == FORM
    assert "notify_targets" not in entry.options
    await run_to(hass, freezer, "13:10")  # no reload needed to start asking
    assert len(asked(phone)) == 1


async def test_the_script_choice_is_a_script_entity_and_persons_are_multiple(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    schema = result["data_schema"].schema
    (script_key,) = [k for k in schema if k == "notify_script"]
    assert schema[script_key].config["domain"] == ["script"]
    (persons_key,) = [k for k in schema if k == "notify_persons"]
    assert schema[persons_key].config["multiple"] is True
    assert schema[persons_key].config["domain"] == ["person"]
    assert "notify_targets" not in {str(k) for k in schema}


async def test_the_persons_default_to_the_configured_person(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (persons_key,) = [k for k in result["data_schema"].schema if k == "notify_persons"]
    assert persons_key.description["suggested_value"] == [PERSON]


async def test_the_script_defaults_to_notify_people_if_it_exists(
    hass, hass_storage, freezer
):
    hass.states.async_set("script.notify_people", "off")
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (script_key,) = [k for k in result["data_schema"].schema if k == "notify_script"]
    assert script_key.description["suggested_value"] == "script.notify_people"


async def test_without_notify_people_there_is_no_default_script(
    hass, hass_storage, freezer
):
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (script_key,) = [k for k in result["data_schema"].schema if k == "notify_script"]
    assert not script_key.description


async def test_the_notification_options_keep_the_other_options(
    hass, hass_storage, freezer
):
    entry = await simulate_day(
        hass, freezer, until="10:00", options={"crediting": False}
    )
    result = await open_step(hass, entry, "notifications")

    await submit(hass, result, {"notify_script": SCRIPT})

    assert entry.options["crediting"] is False
    assert entry.options["notify_script"] == SCRIPT


async def test_the_notification_step_has_german_texts(hass, hass_storage, freezer):
    texts = await async_get_translations(hass, "de", "options", ["arbeitszeit"])
    prefix = "component.arbeitszeit.options"

    assert (
        texts[f"{prefix}.step.init.menu_options.notifications"] == "Benachrichtigungen"
    )
    for key in ("notify_script", "notify_persons", "notifications", "correction_form"):
        assert texts[f"{prefix}.step.notifications.data.{key}"]
    assert texts[f"{prefix}.step.notifications.description"]
    assert texts[f"{prefix}.step.notifications.data.notify_script"] == (
        "Benachrichtigungs-Skript"
    )
    assert texts[f"{prefix}.step.notifications.data.notify_persons"] == "Personen"


# -- a reload is not an answer -------------------------------------------------------


async def test_a_reload_clears_no_question_and_the_review_stays_pending(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert cleared(phone) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"
    assert len(asked(phone)) == 1  # not asked a second time
    await tapped(hass, "OK", session["id"])  # the old question still works
    assert len(real_sessions(hass_storage)) == 1


async def test_an_options_change_clears_no_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "away_delay": 7}
    )  # a detection setting: the entry reloads
    await hass.async_block_till_done()

    assert cleared(phone) == []
    assert shadow_sessions(hass_storage)[0]["review"] == "pending"


# -- a session that closes while the integration starts ------------------------------


async def test_a_session_that_closes_during_startup_is_asked(
    hass, hass_storage, freezer
):
    """HA was down past the auto-stop: the restore closes the session, and the
    question for it must still reach the phone."""
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="12:30", options=ON)
    assert asked(phone) == []  # still open: the auto-stop is pending
    assert entry.runtime_data.open_reviews() == []
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    freezer.move_to(_moment("13:30"))

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    (session,) = exactly(shadow_sessions(hass_storage), 1)
    (question,) = exactly(asked(phone), 1)
    assert v(question)["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_a_restart_does_not_ask_a_second_time_for_an_answered_question_set(
    hass, hass_storage, freezer
):
    """Two restarts in a row: the question that was sent is not sent again."""
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="13:10", options=ON)
    for _ in range(2):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    assert len(asked(phone)) == 1


# -- the calibration notice ----------------------------------------------------------

QUIET = {"presence": "off", "laptop": "not_home", "person": "home", "power": "61.0"}


async def test_a_calibration_notice_goes_through_the_script(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    toasts = async_mock_service(hass, "persistent_notification", "create")
    await setup_detection(hass, freezer, "2026-12-07 07:00", options=ON, **QUIET)
    await run_to(hass, freezer, "11:00")

    (notice,) = exactly(phone, 1)
    assert v(notice)["persons"] == [PERSON]
    assert v(notice)["title"] == "Arbeitszeit: Erkennung"
    assert "Grundlast geändert: 41 → 61 W" in v(notice)["message"]
    assert toasts == []


async def test_without_a_script_the_calibration_notice_is_persistent(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    toasts = async_mock_service(hass, "persistent_notification", "create")
    await setup_detection(hass, freezer, "2026-12-07 07:00", **QUIET)
    await run_to(hass, freezer, "11:00")

    (toast,) = exactly(toasts, 1)
    assert "Grundlast geändert: 41 → 61 W" in toast.data["message"]
    assert phone == []


async def test_without_a_script_no_review_is_pushed_anywhere(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seen = notify_calls(hass)
    await simulate_day(hass, freezer, until="13:10")

    assert phone == []
    assert seen == []


# -- options of older versions -------------------------------------------------------


async def migrated(hass, freezer, options, script_exists):
    """An entry as an older version stored it, set up by the current one."""
    if script_exists:
        hass.states.async_set("script.notify_people", "off")
    entry = await simulate_day(hass, freezer, until="10:00", options=options)
    return entry


async def test_old_notify_targets_become_the_script_and_the_person(
    hass, hass_storage, freezer
):
    entry = await migrated(
        hass, freezer, {"notify_targets": ["mobile_app_test_phone"]}, True
    )

    assert entry.options["notify_script"] == "script.notify_people"
    assert "notify_persons" not in entry.options  # the default follows the person
    assert "notify_targets" not in entry.options


async def test_old_targets_without_the_script_switch_the_notifications_off(
    hass, hass_storage, freezer, caplog
):
    phone = phone_of(hass)
    entry = await migrated(
        hass, freezer, {"notify_targets": ["mobile_app_test_phone"]}, False
    )
    await run_to(hass, freezer, "13:10")

    assert not entry.options.get("notify_script")
    assert "notify_targets" not in entry.options
    assert "notify_targets" in caplog.text
    assert phone == []


async def test_an_entry_without_old_targets_is_left_as_it_is(
    hass, hass_storage, freezer
):
    entry = await migrated(hass, freezer, {"crediting": False}, True)

    assert entry.options["crediting"] is False
    assert "notify_script" not in entry.options
    assert "notify_persons" not in entry.options
