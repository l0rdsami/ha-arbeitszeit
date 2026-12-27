import pytest
from homeassistant.exceptions import ServiceValidationError

from ._export import session
from ._helpers import call, setup
from ._store_data import stored
from .test_einsatz_credit import BASE, DAY, NOW, week
from .test_panel import non_admin_client
from .test_reports import ON, base_from, move_to, phone_of, reports, seed


def einsatz(hass_storage) -> dict:
    (found,) = stored(hass_storage)
    return found


async def ready(hass, hass_storage, freezer, *sessions):
    seed(hass_storage, sessions=list(sessions or [DAY]), **BASE)
    await setup(hass, freezer, NOW)


async def test_older_data_loads_as_form_open(
    hass, hass_ws_client, hass_storage, freezer
):
    await ready(hass, hass_storage, freezer)

    view = await week(hass, hass_ws_client, "2026-12-07")

    assert [q["form_handed_in"] for q in view["einsatz_questions"]] == [None]
    (asked,) = view["einsatz_questions"]
    assert asked["shown"]["employer_minutes"] is None
    assert asked["shown"]["no_credit"] is False
    assert asked["shown"]["start"].startswith("2026-12-08 ")
    (shown,) = view["days"][1]["sessions"]
    assert shown["form_handed_in"] is None


async def test_the_day_is_stored_and_taken_back_without_changing_a_figure(
    hass, hass_ws_client, hass_storage, freezer
):
    await ready(hass, hass_storage, freezer)
    before = await week(hass, hass_ws_client, "2026-12-07")

    await call(hass, "edit_einsatz", session_id="d1", form_handed_in="2026-12-16")

    assert einsatz(hass_storage)["form_handed_in"] == "2026-12-16"
    after = await week(hass, hass_ws_client, "2026-12-07")
    assert [q["form_handed_in"] for q in after["einsatz_questions"]] == ["2026-12-16"]
    assert (after["totals"], after["total"]) == (before["totals"], before["total"])
    assert after["days"][1]["worked_h"] == before["days"][1]["worked_h"]

    await call(hass, "edit_einsatz", session_id="d1", clear_form_handed_in=True)
    assert einsatz(hass_storage)["form_handed_in"] is None


async def test_a_day_in_the_future_is_refused(hass, hass_storage, freezer):
    await ready(hass, hass_storage, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "edit_einsatz", session_id="d1", form_handed_in="2026-12-17")

    assert err.value.translation_key == "in_future"


async def test_the_panel_refuses_a_change_made_meanwhile(
    hass, hass_ws_client, hass_storage, freezer
):
    await ready(hass, hass_storage, freezer)
    await call(hass, "edit_einsatz", session_id="d1", form_handed_in="2026-12-15")
    client = await non_admin_client(hass, hass_ws_client)

    await client.send_json_auto_id(
        {
            "type": "arbeitszeit/save_session",
            "session_id": "d1",
            "clear_form_handed_in": True,
            "shown": {"form_handed_in": "2026-12-16"},
        }
    )

    answer = await client.receive_json()
    assert answer["result"]["conflicts"] == [
        {"field": "form_handed_in", "stored": "2026-12-15"}
    ]
    assert einsatz(hass_storage)["form_handed_in"] == "2026-12-15"


async def test_the_monthly_report_tells_forms_and_credits_apart(
    hass, hass_storage, freezer
):
    def on(sid, day, **more):
        times = (f"{day}T20:30:00+00:00", f"{day}T22:20:00+00:00")
        return session(sid, "einsatz", *times, **more)

    reports(hass)
    phone = phone_of(hass)
    seed(
        hass_storage,
        sessions=[
            on("form", "2026-11-24"),
            on("credit", "2026-11-26", form_handed_in="2026-11-27"),
        ],
        **base_from("2026-11-16"),
    )
    await setup(hass, freezer, "2026-11-30 15:30", options=ON)
    await move_to(hass, freezer, "2026-11-30 23:30")
    phone.clear()
    await move_to(hass, freezer, "2026-12-01 10:00")

    (message,) = [c for c in phone if "November" in c.data["message"]]
    assert message.data["message"].splitlines()[-2:] == [
        "Formular noch abzugeben: Di 24.11. 21:30\N{EN DASH}23:20",
        "Gutschrift offen: Do 26.11. 21:30\N{EN DASH}23:20",
    ]
