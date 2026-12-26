from ._detect import advance, at, exactly, run_to, setup_detection
from ._helpers import call, local
from ._store_data import stored
from .test_live_mode import SESSION_TAG, break_asked, of_tag, press, working
from .test_notifications import ON, phone_of, v


def when_of(note) -> int:
    return v(note)["data"]["when"]


def stamp(text: str) -> int:
    return int(local(text).timestamp())


async def test_the_text_names_the_start_only_and_the_timer_shows_the_day_so_far(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    (note,) = exactly(of_tag(phone, SESSION_TAG), 1)
    assert v(note)["message"] == "Arbeitszeit läuft seit 08:02"
    assert when_of(note) == stamp("2026-12-07 08:02")


async def test_the_timer_does_not_restart_while_time_just_passes(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    await run_to(hass, freezer, "09:00")

    assert len(of_tag(phone, SESSION_TAG)) == 1


async def test_an_earlier_session_today_moves_the_timer_back_and_a_resend_is_silent(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)

    await call(hass, "add_session", date="2026-12-07", start="06:00:00", end="07:00:00")

    note = of_tag(phone, SESSION_TAG)[-1]
    assert len(of_tag(phone, SESSION_TAG)) == 2
    assert when_of(note) == stamp("2026-12-07 07:02")
    assert v(note)["data"]["alert_once"] is True
    assert v(note)["data"]["importance"] == "low"
    assert v(note)["message"] == "Arbeitszeit läuft seit 08:02"


async def test_a_deducted_break_moves_the_timer_and_restoring_it_moves_it_back(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await break_asked(hass, freezer)
    assert when_of(of_tag(phone, SESSION_TAG)[-1]) == stamp("2026-12-07 08:02")
    (brk,) = stored(hass_storage)[0]["breaks"]

    await press(hass, "BREAK_DEDUCT_" + brk["id"])

    assert when_of(of_tag(phone, SESSION_TAG)[-1]) == stamp("2026-12-07 08:22")
    await entry.runtime_data.set_break(brk["id"], False, "deducted")
    await hass.async_block_till_done()
    assert when_of(of_tag(phone, SESSION_TAG)[-1]) == stamp("2026-12-07 08:02")


async def test_the_timer_follows_the_start_edited_in_the_panel(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    (running,) = stored(hass_storage)

    await call(
        hass, "edit_session", session_id=running["id"], start="2026-12-07 08:00:00"
    )

    note = of_tag(phone, SESSION_TAG)[-1]
    assert when_of(note) == stamp("2026-12-07 08:00")


async def test_the_timer_runs_on_while_away_until_the_question_is_answered(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await working(hass, freezer)
    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:30")

    assert {when_of(n) for n in of_tag(phone, SESSION_TAG)} == {
        stamp("2026-12-07 08:02")
    }


async def test_midnight_restarts_the_timer_for_the_new_day(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, options=ON)
    await advance(hass, freezer, "2026-12-07 23:00")
    await call(hass, "start")
    assert when_of(of_tag(phone, SESSION_TAG)[-1]) == stamp("2026-12-07 23:00")

    await run_to(hass, freezer, "2026-12-08 00:30")

    assert when_of(of_tag(phone, SESSION_TAG)[-1]) == stamp("2026-12-08 00:00")
