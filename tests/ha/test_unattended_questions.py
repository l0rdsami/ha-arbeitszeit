from ._detect import advance, exactly, run_to, setup_detection, utc
from ._helpers import call, local
from ._store_data import stored
from .test_live_mode import (
    QUESTION_TAG,
    action_ids,
    cleared_tags,
    of_tag,
    press,
    status,
)
from .test_notifications import ON, phone_of, v


async def sofa_session(hass, freezer):
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, options=ON)
    await advance(hass, freezer, "18:00")
    await call(hass, "start")
    return entry, phone


async def test_two_hours_after_a_sofa_start_the_phone_asks_if_you_are_still_at_it(
    hass, hass_storage, freezer
):
    entry, phone = await sofa_session(hass, freezer)

    await run_to(hass, freezer, "19:59")
    assert of_tag(phone, QUESTION_TAG) == []
    await run_to(hass, freezer, "20:01")

    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    assert v(question)["message"] == "Arbeitszeit läuft seit 18:00. Noch dabei?"
    (running,) = stored(hass_storage)
    token = f"{running['id']}:{int(local('2026-12-07 20:00').timestamp())}"
    assert action_ids(question) == [
        (f"ARBEITSZEIT_CONTINUE:{token}", "Weiterarbeiten"),
        (f"ARBEITSZEIT_STOP_NOW:{token}", "Jetzt beenden"),
    ]
    assert v(question)["data"]["sticky"] is True
    assert status(hass, entry) == "arbeitet"


async def test_continue_asks_again_two_hours_later_and_clears_the_question(
    hass, hass_storage, freezer
):
    _, phone = await sofa_session(hass, freezer)
    await run_to(hass, freezer, "20:10")

    await press(hass, "CONTINUE")

    assert QUESTION_TAG in cleared_tags(phone)
    await run_to(hass, freezer, "22:05")
    assert len(of_tag(phone, QUESTION_TAG)) == 1
    await run_to(hass, freezer, "22:11")
    assert len(of_tag(phone, QUESTION_TAG)) == 2
    await run_to(hass, freezer, "23:30")
    (done,) = stored(hass_storage)
    assert done["end"] == utc("22:10")


async def test_jetzt_beenden_ends_the_session_at_the_answer(
    hass, hass_storage, freezer
):
    entry, phone = await sofa_session(hass, freezer)
    await run_to(hass, freezer, "20:05")

    await press(hass, "STOP_NOW")

    (done,) = stored(hass_storage)
    assert done["end"] == utc("20:05")
    assert status(hass, entry) == "inaktiv"
    assert QUESTION_TAG in cleared_tags(phone)


async def test_no_answer_for_an_hour_ends_it_at_the_time_of_the_question(
    hass, hass_storage, freezer
):
    _, phone = await sofa_session(hass, freezer)

    await run_to(hass, freezer, "21:05")

    (done,) = stored(hass_storage)
    assert done["end"] == utc("20:00")
    assert QUESTION_TAG in cleared_tags(phone)


async def test_a_restart_with_the_question_open_keeps_it_and_its_deadline(
    hass, hass_storage, freezer
):
    entry, phone = await sofa_session(hass, freezer)
    await run_to(hass, freezer, "20:10")
    before = len(of_tag(phone, QUESTION_TAG))

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert len(of_tag(phone, QUESTION_TAG)) == before
    await run_to(hass, freezer, "21:05")
    (done,) = stored(hass_storage)
    assert done["end"] == utc("20:00")
