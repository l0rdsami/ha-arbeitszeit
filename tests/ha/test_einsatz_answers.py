import pytest
from homeassistant.exceptions import HomeAssistantError

from ._detect import at, run_to
from ._helpers import call, setup
from ._store_data import KEY, file_of, stored
from .test_einsatz_credit import BASE, DAY, NOW, WEEK, of, open_ids, week
from .test_einsatz_runtime import working
from .test_panel import non_admin_client

UNCONFIRMED = {**DAY, "confirmed": False}


def kept(hass_storage, sid="d1"):
    (found,) = [s for s in stored(hass_storage, "sessions") if s["id"] == sid]
    return found


async def save(hass, hass_ws_client, **data):
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id(
        {"type": "arbeitszeit/save_session", "session_id": "d1", **data}
    )
    return await client.receive_json()


@pytest.mark.parametrize("by", ["service", "panel"])
async def test_stored_employer_hours_lift_not_credited(
    hass, hass_ws_client, hass_storage, freezer, by
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [{**DAY, "no_credit": True}]})
    await setup(hass, freezer, NOW)

    if by == "service":
        await call(hass, "edit_einsatz", session_id="d1", employer_credit_hours="0:45")
    else:
        assert (await save(hass, hass_ws_client, employer_credit_hours="0:45"))[
            "success"
        ]

    shown = of(await week(hass, hass_ws_client), "d1")
    assert (shown["no_credit"], shown["credited_h"]) == (False, 0.75)


async def test_an_explicit_not_credited_beside_the_hours_stays(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [DAY]})
    await setup(hass, freezer, NOW)

    await call(
        hass,
        "edit_einsatz",
        session_id="d1",
        employer_credit_hours="0:45",
        no_credit=True,
    )

    assert kept(hass_storage)["no_credit"] is True


@pytest.mark.parametrize("text", ["45", "24:01"])
async def test_more_than_a_day_of_employer_hours_is_refused(
    hass, hass_ws_client, hass_storage, freezer, text
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [DAY]})
    await setup(hass, freezer, NOW)

    with pytest.raises(HomeAssistantError) as refused:
        await call(hass, "edit_einsatz", session_id="d1", employer_credit_hours=text)
    answer = await save(hass, hass_ws_client, employer_credit_hours=text)

    assert refused.value.translation_key == "credit_too_long"
    assert answer["success"] is False
    assert kept(hass_storage).get("employer_credit_minutes") is None


async def test_a_whole_day_is_accepted_and_older_longer_values_still_count(
    hass, hass_ws_client, hass_storage, freezer
):
    long = {**DAY, "id": "old", "employer_credit_minutes": 45 * 60}
    hass_storage[KEY] = file_of({**BASE, "sessions": [DAY, long]})
    await setup(hass, freezer, NOW)

    await call(hass, "edit_einsatz", session_id="d1", employer_credit_hours="24:00")

    view = await week(hass, hass_ws_client)
    assert [of(view, s)["credited_h"] for s in ("d1", "old")] == [24.0, 45.0]


async def test_the_duration_skips_the_hour_of_the_spring_clock_change(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": []})
    await setup(hass, freezer, "2027-03-29 12:00")
    added = await call(
        hass,
        "add_session",
        date="2027-03-28",
        start="01:00",
        end="04:00",
        kind="einsatz",
    )

    shown = of(await week(hass, hass_ws_client, "2027-03-22"), added["session_id"])

    assert (shown["start_time"], shown["end_time"]) == ("01:00", "04:00")
    assert shown["lasted_h"] == 2.0


@pytest.mark.parametrize("by", ["service", "panel"])
async def test_employer_hours_confirm_an_unconfirmed_call(
    hass, hass_ws_client, hass_storage, freezer, by
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [UNCONFIRMED]})
    await setup(hass, freezer, NOW)

    if by == "service":
        await call(hass, "edit_einsatz", session_id="d1", employer_credit_hours="0:45")
    else:
        assert (await save(hass, hass_ws_client, employer_credit_hours="0:45"))[
            "success"
        ]

    assert kept(hass_storage)["confirmed"] is True
    view = await week(hass, hass_ws_client, WEEK)
    assert view["einsatz_questions"] == []
    assert open_ids(view) == []


async def test_a_confirmation_by_hours_outlives_the_day_an_unconfirmed_call_has(
    hass, hass_storage, freezer
):
    await working(hass, freezer)
    await at(hass, freezer, "10:00", einsatz_alarm="on")
    await at(hass, freezer, "10:30", einsatz_alarm="off")
    (einsatz,) = [s for s in stored(hass_storage, "sessions") if s["kind"] == "einsatz"]
    assert einsatz["confirmed"] is False

    await call(
        hass, "edit_einsatz", session_id=einsatz["id"], employer_credit_hours="0:45"
    )
    await run_to(hass, freezer, "2026-12-09 10:00", step=600)

    later = kept(hass_storage, einsatz["id"])
    assert (later["confirmed"], later["employer_credit_minutes"]) == (True, 45)


async def test_an_unconfirmed_call_can_be_deleted_from_its_question(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [UNCONFIRMED]})
    await setup(hass, freezer, NOW)

    await call(hass, "delete_session", session_id="d1")

    assert (await week(hass, hass_ws_client))["einsatz_questions"] == []
    assert stored(hass_storage, "sessions") == []
