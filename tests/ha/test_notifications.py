"""PR 11: the integration asks for the review itself (IMPLEMENTATION §5.5, §7.4).

No automation is needed: with a notification target in the options, every detected
session sends the question to the phone, the taps are answered by the integration
and a question that was answered goes away. The phone is the boundary: the notify
services of the Companion app are replaced, everything else is the real integration.

The day (`simulate_day`): two detected sessions, 08:02-12:00 and 14:00-16:00; the
question of each comes when it has ended (13:05, 17:05).
"""

from __future__ import annotations

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant_custom_component.common import async_mock_service

from ._detect import (
    _moment,
    exactly,
    real_sessions,
    run_to,
    shadow_sessions,
    simulate_day,
)
from .test_options_flow import open_step, submit

PHONE = "mobile_app_test_phone"
TABLET = "mobile_app_test_tablet"
TITLES = {"OK": "Stimmt", "NO": "Stimmt nicht", "FIX": "Korrigieren"}
FORM = "script.test_correct_detected"
ON = {"notify_targets": [PHONE]}


def phone_of(hass, name: str = PHONE) -> list:
    return async_mock_service(hass, "notify", name)


def asked(calls) -> list:
    return [
        c
        for c in calls
        if c.data.get("message") != "clear_notification"
        and not c.data.get("message", "").startswith("Nicht übernommen")
    ]


def cleared(calls) -> list:
    return [c for c in calls if c.data.get("message") == "clear_notification"]


def refused(calls) -> list:
    return [
        c for c in calls if c.data.get("message", "").startswith("Nicht übernommen")
    ]


def action_of(call, kind: str) -> dict:
    (found,) = [
        a
        for a in call.data["data"]["actions"]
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
    assert question.data["title"] == "Arbeitszeit"
    assert question.data["message"].startswith("Erkannt: Mo 08:02–12:00")
    assert question.data["message"].endswith("Stimmt das?")
    data = question.data["data"]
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
    assert [first.data["data"]["tag"], second.data["data"]["tag"]] == [
        f"arbeitszeit_review_{i}" for i in ids
    ]


async def test_every_target_gets_the_question(hass, hass_storage, freezer):
    phone, tablet = phone_of(hass), phone_of(hass, TABLET)
    await simulate_day(
        hass, freezer, until="13:10", options={"notify_targets": [PHONE, TABLET]}
    )

    assert len(asked(phone)) == 1
    assert len(asked(tablet)) == 1


async def test_nothing_is_asked_before_a_session_has_ended(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="10:00", options=ON)

    assert phone == []


async def test_without_a_target_nothing_is_sent(hass, hass_storage, freezer):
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


async def test_the_notifications_are_on_by_default_once_a_target_is_set(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)  # no switch value

    assert len(asked(phone)) == 1


async def test_a_target_that_does_not_exist_does_not_break_the_detection(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await simulate_day(
        hass,
        freezer,
        until="13:10",
        options={"notify_targets": ["mobile_app_gone", PHONE]},
    )

    assert len(asked(phone)) == 1  # the other target still gets it
    assert len(shadow_sessions(hass_storage)) == 1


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
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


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


async def test_the_question_is_cleared_on_every_target(hass, hass_storage, freezer):
    phone, tablet = phone_of(hass), phone_of(hass, TABLET)
    await simulate_day(
        hass, freezer, until="13:10", options={"notify_targets": [PHONE, TABLET]}
    )
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await tapped(hass, "OK", session["id"])

    assert len(cleared(phone)) == 1
    assert len(cleared(tablet)) == 1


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
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{second['id']}"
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

    await run_to(hass, freezer, "2026-12-09 09:00")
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
    assert gone.data["data"]["tag"] == "arbeitszeit_review_no-such-session"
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
    assert notice.data["message"].startswith("Nicht übernommen: ")
    assert "überschneidet" in notice.data["message"]  # the German error text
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
    assert len(notice.data["message"]) > len("Nicht übernommen: ") + 5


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
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


@pytest.mark.parametrize("decision", ["confirm", "reject"])
async def test_a_service_call_clears_the_question(
    hass, hass_storage, freezer, decision
):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, until="13:10", options=ON)
    (session,) = exactly(shadow_sessions(hass_storage), 1)

    await review(hass, session["id"], decision)

    (gone,) = exactly(cleared(phone), 1)
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


async def test_only_the_answered_question_is_cleared(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)
    first, second = exactly(shadow_sessions(hass_storage), 2)

    await review(hass, second["id"], "confirm")

    (gone,) = exactly(cleared(phone), 1)
    assert gone.data["data"]["tag"] == f"arbeitszeit_review_{second['id']}"
    assert first["id"] != second["id"]


async def test_a_new_detection_clears_no_question(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await simulate_day(hass, freezer, options=ON)  # two detections, none answered

    assert cleared(phone) == []


async def test_nothing_is_cleared_without_a_target(hass, hass_storage, freezer):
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
        {"notify_targets": [PHONE], "notifications": True, "correction_form": FORM},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["notify_targets"] == [PHONE]
    assert entry.options["notifications"] is True
    assert entry.options["correction_form"] == FORM
    await run_to(hass, freezer, "13:10")  # no reload needed to start asking
    assert len(asked(phone)) == 1


async def test_the_target_choice_offers_the_mobile_app_services(
    hass, hass_storage, freezer
):
    phone_of(hass)
    phone_of(hass, TABLET)
    async_mock_service(hass, "notify", "persistent_notification")
    async_mock_service(hass, "notify", "some_other_service")
    entry = await simulate_day(hass, freezer, until="10:00")

    result = await open_step(hass, entry, "notifications")

    (field,) = [k for k in result["data_schema"].schema if k == "notify_targets"]
    selector = result["data_schema"].schema[field]
    offered = {o["value"] for o in selector.config["options"]}
    assert offered == {PHONE, TABLET}
    assert selector.config["multiple"] is True


async def test_the_notification_options_keep_the_other_options(
    hass, hass_storage, freezer
):
    entry = await simulate_day(
        hass, freezer, until="10:00", options={"crediting": False}
    )
    result = await open_step(hass, entry, "notifications")

    await submit(hass, result, {"notify_targets": [PHONE]})

    assert entry.options["crediting"] is False
    assert entry.options["notify_targets"] == [PHONE]


async def test_the_notification_step_has_german_texts(hass, hass_storage, freezer):
    texts = await async_get_translations(hass, "de", "options", ["arbeitszeit"])
    prefix = "component.arbeitszeit.options"

    assert (
        texts[f"{prefix}.step.init.menu_options.notifications"] == "Benachrichtigungen"
    )
    for key in ("notify_targets", "notifications", "correction_form"):
        assert texts[f"{prefix}.step.notifications.data.{key}"]
    assert texts[f"{prefix}.step.notifications.description"]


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
    assert question.data["data"]["tag"] == f"arbeitszeit_review_{session['id']}"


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


async def test_a_target_typed_with_the_notify_prefix_still_works(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await simulate_day(hass, freezer, until="10:00")
    result = await open_step(hass, entry, "notifications")

    await submit(hass, result, {"notify_targets": [f"notify.{PHONE}"]})

    assert entry.options["notify_targets"] == [PHONE]
    await run_to(hass, freezer, "13:10")
    assert len(asked(phone)) == 1
