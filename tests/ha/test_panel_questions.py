from ._detect import at, run_to, setup_detection
from ._helpers import local
from ._store_data import stored
from .test_cards import ok
from .test_einsatz_runtime import working as einsatz_working
from .test_live_mode import QUESTION_TAG, asked, cleared_tags, press, working
from .test_notifications import ON, phone_of
from .test_panel import non_admin_client, ok_week


def token(sid: str, when: str) -> dict:
    return {
        "session_id": sid,
        "asked": int(local(f"2026-12-07 {when}").timestamp()),
    }


async def now_week(hass, hass_ws_client) -> dict:
    return await ok_week(await non_admin_client(hass, hass_ws_client))


async def answer(client, answer: str, **bound) -> dict:
    await client.send_json_auto_id(
        {"type": "arbeitszeit/answer_question", "answer": answer, **bound}
    )
    return await client.receive_json()


async def test_the_status_says_since_when_you_are_away_before_and_during_the_question(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await working(hass, freezer)
    assert (await now_week(hass, hass_ws_client))["away_since"] is None

    await at(hass, freezer, "09:00", presence="off")
    await run_to(hass, freezer, "09:02")
    before = await now_week(hass, hass_ws_client)
    await run_to(hass, freezer, "09:06")
    during = await now_week(hass, hass_ws_client)

    assert (before["status"], before["away_since"], before["question"]) == (
        "weg",
        "09:00",
        None,
    )
    assert (during["status"], during["away_since"]) == ("nachfrage", "09:00")


async def test_the_open_away_question_stands_in_the_panel_and_answers_like_the_phone(
    hass, hass_ws_client, hass_storage, freezer
):
    phone = phone_of(hass)
    await asked(hass, freezer)
    (running,) = stored(hass_storage)
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client)

    assert week["question"] == {
        "kind": "away",
        "since": "09:00",
        **token(running["id"], "09:05"),
    }
    reply = await answer(client, "stop_left", **token(running["id"], "09:05"))
    assert reply["success"]
    (done,) = stored(hass_storage)
    assert done["end"] == "2026-12-07T08:00:00+00:00"
    assert QUESTION_TAG in cleared_tags(phone)
    assert (await ok_week(client))["question"] is None


async def test_an_answer_on_the_phone_clears_the_panel(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await asked(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)
    assert (await ok_week(client))["question"] is not None

    await press(hass, "CONTINUE")

    week = await ok_week(client)
    assert week["question"] is None
    assert week["status"] == "arbeitet"


async def test_a_late_panel_answer_is_refused_and_changes_nothing(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await asked(hass, freezer)
    (running,) = stored(hass_storage)
    client = await non_admin_client(hass, hass_ws_client)
    before = stored(hass_storage)

    reply = await answer(client, "stop_now", **token(running["id"], "08:55"))

    assert reply["success"] is False
    assert reply["error"]["code"] == "not_found"
    assert stored(hass_storage) == before


async def test_the_sofa_question_is_in_the_panel_too(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await setup_detection(hass, freezer, options=ON)
    await at(hass, freezer, "18:00", presence="off")
    client = await non_admin_client(hass, hass_ws_client)
    shown = (await ok_week(client))["token"]
    await client.send_json_auto_id(
        {"type": "arbeitszeit/start_stop", "action": "start", "shown": shown}
    )
    assert (await client.receive_json())["success"]

    await run_to(hass, freezer, "20:05")
    client = await non_admin_client(hass, hass_ws_client)
    week = await ok_week(client)
    (running,) = stored(hass_storage)

    assert week["question"] == {
        "kind": "check",
        "since": "18:00",
        **token(running["id"], "20:00"),
    }
    assert week["status"] == "arbeitet"
    reply = await answer(client, "continue", **token(running["id"], "20:00"))
    assert reply["success"]
    assert (await ok_week(client))["question"] is None


async def stopped_but_allowed(hass, freezer):
    phone_of(hass)
    await working(hass, freezer)
    await press(hass, "STOP")
    await run_to(hass, freezer, "08:30")


async def test_while_only_the_rearm_rule_blocks_the_start_the_panel_says_paused(
    hass, hass_ws_client, hass_storage, freezer
):
    await stopped_but_allowed(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client)
    detection = await ok(client, "arbeitszeit/detection")
    summary = await ok(client, "arbeitszeit/summary")

    assert (week["status"], week["paused"]) == ("inaktiv", True)
    assert detection["paused"] is True
    assert summary["paused"] is True
    assert detection["signals"]["start_ok"] is True


async def test_leaving_the_desk_lifts_the_pause(
    hass, hass_ws_client, hass_storage, freezer
):
    await stopped_but_allowed(hass, freezer)

    await at(hass, freezer, "08:40", presence="off")
    await run_to(hass, freezer, "08:45")

    client = await non_admin_client(hass, hass_ws_client)
    assert (await ok_week(client))["paused"] is False
    assert (await ok(client, "arbeitszeit/detection"))["paused"] is False


async def test_a_running_or_never_blocked_detection_is_not_paused(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await working(hass, freezer)
    client = await non_admin_client(hass, hass_ws_client)

    assert (await ok_week(client))["paused"] is False
    assert (await ok(client, "arbeitszeit/detection"))["paused"] is False


async def test_an_alarm_after_the_stop_is_not_paused(
    hass, hass_ws_client, hass_storage, freezer
):
    phone_of(hass)
    await einsatz_working(hass, freezer)
    await press(hass, "STOP")
    await at(hass, freezer, "08:35", einsatz_alarm="on")
    await run_to(hass, freezer, "08:36")

    client = await non_admin_client(hass, hass_ws_client)

    assert (await ok_week(client))["paused"] is False
    assert (await ok(client, "arbeitszeit/detection"))["paused"] is False
