from unittest.mock import ANY

import pytest

from ._export import session
from ._helpers import call, setup, state
from ._store_data import KEY, file_of, stored
from .test_panel import non_admin_client, ok_week
from .test_reports import ON, base_from, move_to, phone_of, reports, seed

WEEK = "2026-12-07"
NOW = "2026-12-16 12:00"
BASE = base_from("2026-12-01")
NIGHT = session(
    "n1", "einsatz", "2026-12-08T20:30:00+00:00", "2026-12-08T22:20:00+00:00"
)
DAY = session("d1", "einsatz", "2026-12-08T17:00:00+00:00", "2026-12-08T17:45:00+00:00")


def work(sid, day):
    return session(sid, "work", f"{day}T07:00:00+00:00", f"{day}T13:00:00+00:00")


async def week(hass, hass_ws_client, day=WEEK):
    client = await non_admin_client(hass, hass_ws_client)
    return await ok_week(client, week_start=day)


def open_ids(view):
    return [q["session_id"] for q in view["einsatz_questions"] if q["kind"] == "open"]


def listed(hass, entry):
    attributes = state(hass, entry, "einsatz_credited_today").attributes
    return [c["id"] for c in attributes["gutschrift_offen"]]


def of(view, sid):
    return next(s for d in view["days"] for s in d["sessions"] if s["id"] == sid)


def credits_(view):
    return [d["einsatz_credit_h"] for d in view["days"][1:3]]


async def test_an_open_call_is_asked_with_its_estimate(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT]})
    entry = await setup(hass, freezer, NOW)

    view = await week(hass, hass_ws_client)

    assert view["einsatz_questions"] == [
        {
            "kind": "open",
            "session_id": "n1",
            "date": "2026-12-08",
            "start_time": "21:30",
            "end_time": "23:20",
            "estimate_h": pytest.approx(11 / 6, abs=1e-3),
            "form_handed_in": None,
            "shown": ANY,
        }
    ]
    assert credits_(view) == [0.5, pytest.approx(4 / 3, abs=1e-3)]
    assert view["totals"]["estimated_h"] == pytest.approx(11 / 6, abs=1e-3)
    shown = of(view, "n1")
    assert (shown["open"], shown["estimated"], shown["credit_date"]) == (
        True,
        True,
        None,
    )
    assert listed(hass, entry) == ["n1"]


@pytest.mark.parametrize(
    ("answer", "credit"),
    [
        ({"employer_credit_hours": "0:45"}, [0.0, 0.75]),
        ({"employer_credit_hours": "0"}, [0.0, 0.0]),
        ({"no_credit": True}, [0.0, 0.0]),
    ],
)
async def test_an_answer_from_the_panel_settles_the_call(
    hass, hass_ws_client, hass_storage, freezer, answer, credit
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT]})
    entry = await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    await client.send_json_auto_id(
        {"type": "arbeitszeit/save_session", "session_id": "n1", **answer}
    )
    assert (await client.receive_json())["success"]

    view = await ok_week(client, week_start=WEEK)
    assert view["einsatz_questions"] == []
    assert credits_(view) == credit
    assert view["totals"]["estimated_h"] == 0.0
    assert listed(hass, entry) == []


@pytest.mark.parametrize(
    ("settle", "reopen"),
    [
        ({"employer_credit_hours": "0"}, {"clear_employer_credit": True}),
        ({"no_credit": True}, {"no_credit": False}),
    ],
)
async def test_taking_the_answer_back_opens_the_call_again(
    hass, hass_ws_client, hass_storage, freezer, settle, reopen
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [DAY]})
    await setup(hass, freezer, NOW)
    await call(hass, "edit_einsatz", session_id="d1", **settle)

    await call(hass, "edit_einsatz", session_id="d1", **reopen)

    view = await week(hass, hass_ws_client)
    assert open_ids(view) == ["d1"]
    assert view["totals"]["estimated_h"] == 0.75


async def test_a_call_on_a_full_day_is_still_asked(
    hass, hass_ws_client, hass_storage, freezer
):
    full = session(
        "w", "work", "2026-12-08T07:00:00+00:00", "2026-12-08T15:00:00+00:00"
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [full, DAY]})
    await setup(hass, freezer, NOW)

    view = await week(hass, hass_ws_client)

    assert open_ids(view) == ["d1"]
    assert view["einsatz_questions"][0]["estimate_h"] == 0.0


@pytest.mark.parametrize(
    ("start", "options", "asked"),
    [
        ("2026-12-09", {}, ["n1"]),
        ("2026-12-10", {}, []),
        ("2026-12-01", {"crediting": False}, []),
    ],
)
async def test_what_is_asked_depends_on_the_start_date_and_the_crediting_option(
    hass, hass_ws_client, hass_storage, freezer, start, options, asked
):
    hass_storage[KEY] = file_of({**base_from(start), "sessions": [NIGHT]})
    entry = await setup(hass, freezer, NOW, options=options)

    assert open_ids(await week(hass, hass_ws_client)) == asked
    assert listed(hass, entry) == asked


async def test_an_unconfirmed_call_is_open_only_once_confirmed(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [{**DAY, "confirmed": False}]})
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    before = await ok_week(client, week_start=WEEK)
    assert [q["kind"] for q in before["einsatz_questions"]] == ["unconfirmed"]

    await client.send_json_auto_id(
        {"type": "arbeitszeit/confirm_session", "session_id": "d1"}
    )
    assert (await client.receive_json())["success"]

    assert open_ids(await ok_week(client, week_start=WEEK)) == ["d1"]


async def test_an_einsatz_shows_what_was_credited_of_what_it_lasted(
    hass, hass_ws_client, hass_storage, freezer
):
    worked = session(
        "w1", "work", "2026-12-07T07:00:00+00:00", "2026-12-07T13:17:00+00:00"
    )
    late = session(
        "e1", "einsatz", "2026-12-07T18:00:00+00:00", "2026-12-07T19:28:00+00:00"
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [worked, late]})
    await setup(hass, freezer, NOW)

    view = await week(hass, hass_ws_client)

    shown = of(view, "e1")
    assert shown["credited_h"] == pytest.approx(43 / 60, abs=1e-3)
    assert shown["lasted_h"] == pytest.approx(88 / 60, abs=1e-3)
    assert of(view, "w1")["credited_h"] is None


@pytest.mark.parametrize("version", ["1.0.0", "1.1.1", "1.2.0"])
@pytest.mark.parametrize(
    ("stored_credit", "stays_open"),
    [
        ({}, True),
        ({"credit_next_day": True}, True),
        ({"employer_credit_minutes": 0, "credit_next_day": False}, False),
        ({"employer_credit_minutes": 45}, False),
        ({"no_credit": True, "credit_next_day": None}, False),
    ],
)
async def test_calls_of_older_versions_keep_their_answer_and_lose_the_credit_day(
    hass, hass_ws_client, hass_storage, freezer, version, stored_credit, stays_open
):
    old = {**NIGHT, **stored_credit}
    booking = {
        "1.0.0": {"date": "2026-12-08", "minutes": 60, "note": ""},
        "1.1.1": {"date": "2026-12-09", "minutes": 60, "note": ""},
        "1.2.0": {"date": "2026-12-07", "minutes": 60, "note": ""},
    }[version]
    data = {**BASE, "sessions": [old], "bookings": [booking]}
    if version == "1.1.1":
        data["absences"] = [
            {
                "id": "a1",
                "date": "2026-12-10",
                "kind": "buerotag",
                "source": "manual",
                "note": "",
                "office_minutes": 300,
            }
        ]
    hass_storage[KEY] = file_of(data)
    await setup(hass, freezer, NOW)

    assert open_ids(await week(hass, hass_ws_client)) == (["n1"] if stays_open else [])

    await call(hass, "book_week", date="2026-12-14", hours="1:00")

    (kept,) = stored(hass_storage, "sessions")
    expected = {k: v for k, v in old.items() if k != "credit_next_day"}
    expected["form_handed_in"] = None
    assert kept == expected


async def test_the_monthly_report_names_the_open_calls_of_its_month(
    hass, hass_storage, freezer
):
    def at(sid, day, **more):
        return session(
            sid,
            "einsatz",
            f"{day}T20:30:00+00:00",
            f"{day}T22:20:00+00:00",
            **more,
        )

    seen, phone = reports(hass), phone_of(hass)
    seed(
        hass_storage,
        sessions=[
            at("open", "2026-11-24"),
            at("stated", "2026-11-25", employer_credit_minutes=30),
            at("december", "2026-11-30"),
        ],
        **base_from("2026-11-16"),
    )
    await setup(hass, freezer, "2026-11-30 15:30", options=ON)
    await move_to(hass, freezer, "2026-11-30 23:30")
    seen.clear()
    phone.clear()
    await move_to(hass, freezer, "2026-12-01 10:00")

    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    assert [c["date"] for c in report.data["open_calls"]] == ["2026-11-25"]
    (message,) = [c for c in phone if "November" in c.data["message"]]
    assert message.data["message"].splitlines()[-1] == (
        "Formular noch abzugeben: Di 24.11. 21:30\N{EN DASH}23:20"
    )


async def test_a_running_confirmed_call_is_not_asked_yet(
    hass, hass_ws_client, hass_storage, freezer
):
    running = session("r1", "einsatz", "2026-12-10T20:28:00+00:00", None)
    hass_storage[KEY] = file_of({**BASE, "sessions": [running]})
    await setup(hass, freezer, "2026-12-10 22:02")

    assert open_ids(await week(hass, hass_ws_client)) == []
