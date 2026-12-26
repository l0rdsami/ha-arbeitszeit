from ._detect import exactly, run_to, span, utc
from ._helpers import call
from ._store_data import KEY, stored
from .test_live_mode import (
    SESSION_TAG,
    cleared_tags,
    of_tag,
    press,
    status,
    tap,
    working,
)
from .test_notifications import phone_of, v

DISCARD_TAG = "arbeitszeit_verworfen"
OVERLAP = "The session overlaps an existing session."


def undo_messages(phone) -> list[str]:
    return [v(c)["message"] for c in phone if v(c)["message"].startswith("Nicht rück")]


async def test_the_running_notification_offers_to_discard_the_session(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    (running,) = stored(hass_storage)
    assert [(a["action"], a["title"]) for a in v(note)["data"]["actions"]] == [
        (f"ARBEITSZEIT_STOP:{running['id']}", "Stoppen"),
        (f"ARBEITSZEIT_DISCARD:{running['id']}", "Sitzung verwerfen"),
    ]


async def test_a_discard_by_tap_says_what_was_discarded_and_offers_to_undo_it(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    (running,) = stored(hass_storage)

    await press(hass, "DISCARD")

    assert stored(hass_storage) == []
    (note,) = exactly(of_tag(phone, DISCARD_TAG), 1)
    assert v(note)["message"] == "Verworfen: 08:02–08:05"
    assert [(a["action"], a["title"]) for a in v(note)["data"]["actions"]] == [
        (f"ARBEITSZEIT_UNDO:{running['id']}", "Rückgängig")
    ]
    assert v(note)["data"]["sticky"] is True


async def test_an_undo_within_five_minutes_lets_the_session_run_on(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    (running,) = stored(hass_storage)
    await call(hass, "edit_session", session_id=running["id"], note="Plan")
    before = stored(hass_storage)[0]
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "2026-12-07 08:09:59")

    await press(hass, "UNDO")

    (back,) = stored(hass_storage)
    assert back == before
    assert back["end"] is None
    assert status(hass, entry) == "arbeitet"
    assert DISCARD_TAG in cleared_tags(phone)
    resumed = of_tag(phone, SESSION_TAG)[-1]
    assert "08:02" in v(resumed)["message"]
    await run_to(hass, freezer, "09:00")
    assert stored(hass_storage)[0]["end"] is None


async def test_an_undo_after_five_minutes_restores_it_closed_at_the_discard(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    (running,) = stored(hass_storage)
    await call(hass, "edit_session", session_id=running["id"], note="Plan")
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "2026-12-07 08:10:01")

    await press(hass, "UNDO")

    (back,) = stored(hass_storage)
    assert span(back) == (utc("08:02"), utc("08:05"))
    assert back["note"] == "Plan"
    assert back["id"] == running["id"]
    assert status(hass, entry) == "inaktiv"
    assert DISCARD_TAG in cleared_tags(phone)


async def test_a_session_started_since_keeps_running_and_the_old_one_comes_back_closed(
    hass, hass_storage, freezer
):
    phone_of(hass)
    entry = await working(hass, freezer)
    (running,) = stored(hass_storage)
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "08:06")
    started = await call(hass, "start")
    await run_to(hass, freezer, "08:07")

    await press(hass, "UNDO")

    old, new = sorted(stored(hass_storage), key=lambda s: s["start"])
    assert (old["id"], span(old)) == (running["id"], (utc("08:02"), utc("08:05")))
    assert (new["id"], new["end"]) == (started["session_id"], None)
    assert status(hass, entry) == "arbeitet"


async def test_an_undo_that_would_overlap_changes_nothing_and_says_why(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await press(hass, "DISCARD")
    await run_to(hass, freezer, "08:06")
    await call(hass, "add_session", date="2026-12-07", start="08:03:00", end="08:04:00")
    before = stored(hass_storage)

    await press(hass, "UNDO")

    assert stored(hass_storage) == before
    (refusal,) = exactly(undo_messages(phone), 1)
    assert refusal == f"Nicht rückgängig gemacht: {OVERLAP}"
    assert DISCARD_TAG not in cleared_tags(phone)


async def test_only_the_last_discarded_session_can_be_undone(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await press(hass, "DISCARD")
    first_undo = next(
        a["action"] for a in v(of_tag(phone, DISCARD_TAG)[-1])["data"]["actions"]
    )
    await run_to(hass, freezer, "08:20")
    await call(hass, "start")
    await run_to(hass, freezer, "08:21")
    await press(hass, "DISCARD")
    before = stored(hass_storage)

    await tap(hass, first_undo)

    assert stored(hass_storage) == before
    (refusal,) = exactly(undo_messages(phone), 1)
    assert refusal.startswith("Nicht rückgängig gemacht: ")


async def test_the_undo_survives_a_restart_and_ends_after_24_hours(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await working(hass, freezer)
    (running,) = stored(hass_storage)
    await press(hass, "DISCARD")
    undo = of_tag(phone, DISCARD_TAG)[-1]
    undo_button = v(undo)["data"]["actions"][0]["action"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[KEY]["data"]["last_discard"]["session"]["id"] == running["id"]

    await run_to(hass, freezer, "08:08")
    await tap(hass, undo_button)
    assert stored(hass_storage)[0]["end"] is None

    await press(hass, "DISCARD")
    assert hass_storage[KEY]["data"]["last_discard"] is not None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    cleared = cleared_tags(phone).count(DISCARD_TAG)
    await run_to(hass, freezer, "2026-12-08 08:07", step=3600)
    assert cleared_tags(phone).count(DISCARD_TAG) == cleared
    await run_to(hass, freezer, "2026-12-08 08:09", step=3600)

    assert cleared_tags(phone).count(DISCARD_TAG) == cleared + 1
    assert hass_storage[KEY]["data"]["last_discard"] is None
