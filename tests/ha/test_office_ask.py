from ._detect import DAY, run_to, setup_detection
from ._helpers import call
from ._store_data import KEY, file_of
from .test_live_mode import cleared_tags, of_tag
from .test_notifications import SCRIPT, phone_of, v
from .test_office_zone import OPTS, ZONE_NAME, go, zone
from .test_reports import TAP

OFFICE_TAG = "arbeitszeit_buerozeit"
ACTION = f"ARBEITSZEIT_OFFICE_{DAY}"
ON = {**OPTS, "notify_script": SCRIPT}


async def office_day(hass, freezer, leave: str = "10:00", home: str = "11:00"):
    phone = phone_of(hass)
    zone(hass)
    entry = await setup_detection(
        hass, freezer, now=f"{DAY} 07:00", options=ON, person="home"
    )
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, leave, "not_home")
    await go(hass, freezer, home, "home")
    return entry, phone


def asked(phone) -> list:
    return of_tag(phone, OFFICE_TAG)


def office_minutes(entry):
    (absence,) = entry.runtime_data.data.absences
    return absence.office_minutes


async def reply(hass, text: str) -> None:
    hass.bus.async_fire(TAP, {"action": ACTION, "reply_text": text})
    await hass.async_block_till_done()


async def test_one_hour_after_getting_home_the_hours_are_asked(hass, freezer):
    _, phone = await office_day(hass, freezer)

    await run_to(hass, freezer, "11:59")
    assert asked(phone) == []
    await run_to(hass, freezer, "12:01")

    (call_,) = asked(phone)
    assert v(call_)["message"] == "Bürotag Mo 07.12.: Wie viele Stunden netto im Büro?"
    (action,) = v(call_)["data"]["actions"]
    assert (action["action"], action["behavior"]) == (ACTION, "textInput")
    assert v(call_)["data"]["tag"] == OFFICE_TAG


async def test_a_reply_is_read_like_booked_hours_and_clears_the_question(hass, freezer):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")

    await reply(hass, "6,5")

    assert office_minutes(entry) == 390
    assert cleared_tags(phone) == [OFFICE_TAG]


async def test_a_clock_style_reply_works_too(hass, freezer):
    entry, _ = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")

    await reply(hass, "7:30")

    assert office_minutes(entry) == 450


async def test_an_invalid_reply_is_refused_with_the_reason_and_asked_again(
    hass, freezer
):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")

    await reply(hass, "viel")

    assert office_minutes(entry) is None
    sent = [v(c)["message"] for c in asked(phone)]
    assert len(sent) == 2
    assert sent[1].startswith("Bürotag Mo 07.12.: Nicht übernommen: ")
    assert "viel" in sent[1]
    assert v(asked(phone)[1])["data"]["actions"][0]["action"] == ACTION
    assert cleared_tags(phone) == []


async def test_returning_to_the_zone_cancels_the_question(hass, freezer):
    _, phone = await office_day(hass, freezer)
    await go(hass, freezer, "11:30", ZONE_NAME)
    await run_to(hass, freezer, "13:00")
    assert asked(phone) == []
    await go(hass, freezer, "13:00", "home")

    await run_to(hass, freezer, "13:59")
    assert asked(phone) == []
    await run_to(hass, freezer, "14:01")
    assert len(asked(phone)) == 1


async def test_after_it_was_sent_a_new_visit_and_homecoming_replaces_it(hass, freezer):
    _, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")
    await go(hass, freezer, "13:00", ZONE_NAME)
    await go(hass, freezer, "15:00", "home")

    await run_to(hass, freezer, "15:59")
    assert len(asked(phone)) == 1
    await run_to(hass, freezer, "16:01")

    assert len(asked(phone)) == 2
    assert {v(c)["data"]["tag"] for c in asked(phone)} == {OFFICE_TAG}


async def test_without_getting_home_nothing_is_asked(hass, freezer):
    phone = phone_of(hass)
    zone(hass)
    await setup_detection(hass, freezer, now=f"{DAY} 07:00", options=ON, person="home")
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "10:00", "not_home")

    await run_to(hass, freezer, "23:00", step=600)

    assert asked(phone) == []


async def test_a_reply_after_the_buerotag_was_removed_books_nothing(hass, freezer):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")
    await call(hass, "delete_absence", date=DAY)
    before = len(phone)

    await reply(hass, "7:00")

    assert entry.runtime_data.data.absences == []
    assert any("Nicht übernommen" in v(c)["message"] for c in phone[before:])
    assert not any(v(c)["data"].get("actions") for c in phone[before:])


async def test_a_reply_does_not_replace_another_absence(hass, freezer):
    entry, _ = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")
    await call(
        hass, "add_absence", start_date=DAY, end_date=DAY, kind="krank", force=True
    )

    await reply(hass, "7:00")

    (absence,) = entry.runtime_data.data.absences
    assert (absence.kind.value, absence.office_minutes) == ("krank", None)


async def test_entering_the_hours_elsewhere_clears_the_question(hass, freezer):
    _, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")

    await call(hass, "set_office_hours", date=DAY, hours="7:00")

    assert cleared_tags(phone) == [OFFICE_TAG]


async def test_hours_entered_before_the_deadline_stop_the_question(hass, freezer):
    _, phone = await office_day(hass, freezer)
    await call(hass, "set_office_hours", date=DAY, hours="0")

    await run_to(hass, freezer, "12:30")

    assert asked(phone) == []


async def test_an_explicit_zero_counts_as_entered(hass, freezer):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")

    await reply(hass, "0")

    assert office_minutes(entry) == 0
    assert cleared_tags(phone) == [OFFICE_TAG]


async def test_a_visit_without_a_buerotag_asks_nothing(hass, freezer):
    phone = phone_of(hass)
    zone(hass)
    await setup_detection(hass, freezer, now=f"{DAY} 07:00", options=ON, person="home")
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "08:30", "home")

    await run_to(hass, freezer, "11:00")

    assert asked(phone) == []


async def test_a_buerotag_entered_by_hand_without_a_zone_visit_asks_nothing(
    hass, freezer
):
    phone = phone_of(hass)
    zone(hass)
    await setup_detection(hass, freezer, now=f"{DAY} 07:00", options=ON, person="home")
    await call(hass, "add_absence", start_date=DAY, end_date=DAY, kind="buerotag")

    await run_to(hass, freezer, "20:00")

    assert asked(phone) == []


async def test_a_buerotag_entered_by_hand_still_asks_after_a_zone_visit(hass, freezer):
    phone = phone_of(hass)
    zone(hass)
    await setup_detection(hass, freezer, now=f"{DAY} 07:00", options=ON, person="home")
    await call(hass, "add_absence", start_date=DAY, end_date=DAY, kind="buerotag")
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "10:00", "not_home")
    await go(hass, freezer, "11:00", "home")

    await run_to(hass, freezer, "12:01")

    assert len(asked(phone)) == 1


async def test_the_deadline_survives_a_reload(hass, freezer):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "11:00")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    await run_to(hass, freezer, "11:59")
    assert asked(phone) == []
    await run_to(hass, freezer, "12:01")

    assert len(asked(phone)) == 1


async def test_a_deadline_that_fell_due_while_down_is_asked_at_the_start(hass, freezer):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "11:00")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await run_to(hass, freezer, "13:00")

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert len(asked(phone)) == 1


async def test_nothing_is_asked_without_the_notify_script(hass, freezer):
    phone = phone_of(hass)
    zone(hass)
    await setup_detection(
        hass, freezer, now=f"{DAY} 07:00", options=OPTS, person="home"
    )
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "10:00", "home")

    await run_to(hass, freezer, "12:30")

    assert phone == []


async def test_the_question_is_not_a_second_buerotag_notification(hass, freezer):
    _, phone = await office_day(hass, freezer)

    await run_to(hass, freezer, "12:01")

    assert [v(c)["message"] for c in phone if "Bürotag erkannt" in v(c)["message"]]
    assert len(asked(phone)) == 1


async def test_a_homecoming_while_home_assistant_was_off_starts_the_hour_at_the_start(
    hass, freezer
):
    phone = phone_of(hass)
    zone(hass)
    entry = await setup_detection(
        hass, freezer, now=f"{DAY} 07:00", options=ON, person="home"
    )
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "10:00", "not_home")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await go(hass, freezer, "11:00", "home")
    await run_to(hass, freezer, "15:00", step=600)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await run_to(hass, freezer, "15:59")
    assert asked(phone) == []
    await run_to(hass, freezer, "16:01")
    assert len(asked(phone)) == 1


TUE = "2026-12-08"


async def test_after_a_restart_entering_the_hours_clears_the_question_sent_before(
    hass, freezer
):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    await call(hass, "set_office_hours", date=DAY, hours="7:30")

    assert cleared_tags(phone) == [OFFICE_TAG]


async def test_a_late_reply_does_not_overwrite_hours_entered_meanwhile(hass, freezer):
    entry, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")
    await call(hass, "set_office_hours", date=DAY, hours="7:30")
    before = len(phone)

    await reply(hass, "5")

    assert office_minutes(entry) == 450
    (refusal,) = [
        v(c)["message"] for c in phone[before:] if "Nicht übernommen" in v(c)["message"]
    ]
    assert "7:30" in refusal
    assert [c for c in phone[before:] if v(c)["data"].get("actions")] == []


async def test_a_refused_reply_for_an_earlier_day_leaves_the_newer_question_alone(
    hass, freezer
):
    _, phone = await office_day(hass, freezer)
    await run_to(hass, freezer, "12:01")
    await call(hass, "add_absence", start_date=TUE, end_date=TUE, kind="buerotag")
    hass.bus.async_fire("arbeitszeit_office_hours_question", {"day": TUE})
    await hass.async_block_till_done()
    assert v(asked(phone)[-1])["message"].startswith("Bürotag Di 08.12.")
    before = len(phone)

    await reply(hass, "viel")

    later = phone[before:]
    assert [c for c in later if v(c)["data"].get("tag") == OFFICE_TAG] == []
    assert not any(v(c)["data"].get("actions") for c in later)
    assert any("Nicht übernommen" in v(c)["message"] for c in later)


async def test_a_question_armed_by_v1_1_1_is_asked_once_at_its_time(
    hass, hass_storage, freezer
):
    snapshot = {
        "zone": {
            "day": DAY,
            "seconds": 7200,
            "since": None,
            "marked_day": DAY,
            "seen_at": None,
            "ask_day": DAY,
        },
        "timers": {"office_ask": "2026-12-07T11:00:00+00:00"},
    }
    buerotag = {"id": "a1", "date": DAY, "kind": "buerotag", "source": "zone"}
    hass_storage[KEY] = file_of({"absences": [buerotag], "snapshot": snapshot})
    phone = phone_of(hass)
    zone(hass)
    await setup_detection(hass, freezer, now=f"{DAY} 11:00", options=ON, person="home")

    await run_to(hass, freezer, "11:59")
    assert asked(phone) == []
    await run_to(hass, freezer, "12:01")
    await go(hass, freezer, "12:30", "not_home")
    await go(hass, freezer, "13:00", "home")
    await run_to(hass, freezer, "15:00")

    assert len(asked(phone)) == 1
