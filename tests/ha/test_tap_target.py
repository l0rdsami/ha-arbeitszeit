from .._mail import invite
from ._detect import at, exactly, run_to, setup_detection
from ._helpers import move_to, setup
from ._store_data import file_of
from .test_blueprints import holidays, run_form
from .test_einsatz_runtime import leave_for_call, sent, working
from .test_live_mode import (
    QUESTION_TAG,
    SESSION_TAG,
    asked,
    break_asked,
    cleared_tags,
    of_tag,
    refusals,
    tap,
)
from .test_mail_import import send
from .test_notifications import ON, QUIET, phone_of, v
from .test_reports import base_from, reply, seed, work

KEY = "arbeitszeit.data"
PANEL = "/arbeitszeit"


def opens_the_panel(calls) -> None:
    assert calls
    for one in calls:
        data = v(one)["data"]
        assert (data.get("clickAction"), data.get("url")) == (PANEL, PANEL)


def clears(calls) -> list:
    return [c for c in calls if v(c)["message"] == "clear_notification"]


def assert_bare(calls) -> None:
    assert calls
    for one in calls:
        assert set(v(one)["data"]) == {"tag"}


async def test_session_and_stop_question_open_the_panel(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)

    opens_the_panel(of_tag(phone, SESSION_TAG))
    (question,) = exactly(of_tag(phone, QUESTION_TAG), 1)
    opens_the_panel([question])
    assert [a["action"] for a in v(question)["data"]["actions"]] == [
        "ARBEITSZEIT_STOP_LEFT",
        "ARBEITSZEIT_STOP_NOW",
        "ARBEITSZEIT_CONTINUE",
    ]


async def test_the_break_question_opens_the_panel(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await break_asked(hass, freezer)

    opens_the_panel([of_tag(phone, QUESTION_TAG)[-1]])


async def test_a_refusal_opens_the_panel(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, options=ON)
    await at(hass, freezer, "08:00", presence="on", power="160.0")
    await run_to(hass, freezer, "08:05")

    await tap(hass, "ARBEITSZEIT_CONTINUE")

    opens_the_panel(exactly(refusals(phone), 1))


async def test_a_clear_has_no_tap_target(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await asked(hass, freezer)

    await tap(hass, "ARBEITSZEIT_STOP_NOW")

    assert sorted(cleared_tags(phone)) == [QUESTION_TAG, SESSION_TAG]
    assert_bare(clears(phone))


async def test_an_einsatz_message_opens_the_panel(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await working(hass, freezer)
    await leave_for_call(hass, freezer, "10:00", "10:04")
    await run_to(hass, freezer, "10:30")

    opens_the_panel(exactly(sent(phone), 1))


async def test_the_calibration_notice_opens_the_panel(hass, hass_storage, freezer):
    phone = phone_of(hass)
    await setup_detection(hass, freezer, "2026-12-07 07:00", options=ON, **QUIET)
    await run_to(hass, freezer, "11:00")

    opens_the_panel(exactly(phone, 1))


async def test_reports_reminder_and_refused_booking_open_the_panel(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    seed(hass_storage, **base_from("2026-11-30"))
    await setup(hass, freezer, "2026-11-30 15:30", options=ON)
    await work(hass, freezer, "2026-11-30", "08:00", "15:00")
    for moment in ("2026-11-30 16:00", "2026-12-01 10:00", "2026-12-04 10:00"):
        await move_to(hass, freezer, moment)
    await reply(hass, "ARBEITSZEIT_BOOKING_2026-11-30", "viel")

    messages = [v(c)["message"] for c in phone]
    assert any(m.startswith("Nicht übernommen für") for m in messages)
    assert {v(c)["data"]["tag"] for c in phone} == {
        "arbeitszeit_bericht",
        "arbeitszeit_monatsbericht",
        "arbeitszeit_erinnerung",
    }
    opens_the_panel(phone)


async def test_a_form_receipt_opens_the_panel(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(holidays())
    await setup(hass, freezer, options=ON)
    phone = phone_of(hass)

    await run_form(
        hass, "abwesenheit_eintragen", art="krank", von="2026-12-08", bis="2026-12-08"
    )

    opens_the_panel(exactly(phone, 1))


async def test_a_mail_message_opens_the_panel_and_its_clear_does_not(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await setup(hass, freezer, options=ON)

    await send(hass, invite(summary="Dienstreise"))
    opens_the_panel(exactly(phone, 1))
    phone.clear()
    await send(hass, invite(sequence=1))

    assert_bare(clears(phone))
