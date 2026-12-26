import pytest

from ._export import session
from ._helpers import call, setup
from ._store_data import KEY, file_of
from .test_panel import NOW, non_admin_client, ok_week
from .test_reports import ON, base_from, move_to, phone_of, reports, seed

WEEK = "2026-12-07"
BASE = {"balance_base": {"start_date": "2026-12-01", "start_minutes": 0}}
NIGHT = session(
    "n1", "einsatz", "2026-12-08T20:30:00+00:00", "2026-12-08T22:20:00+00:00"
)


def question(
    kind="credit_day", sid="n1", date="2026-12-08", start="21:30", end="23:20"
):
    return {
        "kind": kind,
        "session_id": sid,
        "date": date,
        "start_time": start,
        "end_time": end,
    }


async def questions(hass, hass_ws_client):
    client = await non_admin_client(hass, hass_ws_client)
    return (await ok_week(client, week_start=WEEK))["einsatz_questions"]


async def test_an_einsatz_over_22_oclock_stays_a_question_until_answered(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT]})
    await setup(hass, freezer, NOW)

    assert await questions(hass, hass_ws_client) == [question()]

    await call(hass, "edit_einsatz", session_id="n1", credit_next_day=True)

    assert await questions(hass, hass_ws_client) == []


async def test_declining_an_einsatz_answers_its_question(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT]})
    await setup(hass, freezer, NOW)

    await call(hass, "edit_einsatz", session_id="n1", no_credit=True)

    assert await questions(hass, hass_ws_client) == []


async def test_nothing_is_credited_before_the_day_is_chosen(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT]})
    entry = await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    days = (await ok_week(client, week_start=WEEK))["days"]

    assert [d["einsatz_credit_h"] for d in days] == [0.0] * 7
    assert entry.runtime_data.summary.today.credit.total_seconds() == 0


async def test_no_question_when_neither_day_could_credit_anything(
    hass, hass_ws_client, hass_storage, freezer
):
    full = [
        session("w1", "work", "2026-12-08T07:00:00+00:00", "2026-12-08T15:00:00+00:00"),
        session("w2", "work", "2026-12-09T07:00:00+00:00", "2026-12-09T15:00:00+00:00"),
    ]
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT, *full]})
    await setup(hass, freezer, NOW)

    assert await questions(hass, hass_ws_client) == []


async def test_an_unconfirmed_einsatz_is_a_question_until_confirmed(
    hass, hass_ws_client, hass_storage, freezer
):
    waiting = session(
        "u1",
        "einsatz",
        "2026-12-09T17:00:00+00:00",
        "2026-12-09T17:40:00+00:00",
        confirmed=False,
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [waiting]})
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)
    expected = question("unconfirmed", "u1", "2026-12-09", "18:00", "18:40")

    assert (await ok_week(client, week_start=WEEK))["einsatz_questions"] == [expected]

    await client.send_json_auto_id(
        {"type": "arbeitszeit/confirm_session", "session_id": "u1"}
    )
    assert (await client.receive_json())["success"]

    assert (await ok_week(client, week_start=WEEK))["einsatz_questions"] == []


async def test_an_unconfirmed_einsatz_can_be_deleted_from_the_question(
    hass, hass_ws_client, hass_storage, freezer
):
    waiting = session(
        "u1",
        "einsatz",
        "2026-12-09T17:00:00+00:00",
        "2026-12-09T17:40:00+00:00",
        confirmed=False,
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [waiting]})
    await setup(hass, freezer, NOW)

    await call(hass, "delete_session", session_id="u1")

    assert await questions(hass, hass_ws_client) == []


async def test_a_running_unconfirmed_einsatz_is_no_question_yet(
    hass, hass_ws_client, hass_storage, freezer
):
    running = session(
        "u1", "einsatz", "2026-12-11T14:00:00+00:00", None, confirmed=False
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [running]})
    await setup(hass, freezer, NOW)

    assert await questions(hass, hass_ws_client) == []


async def test_an_einsatz_shows_what_was_credited_of_what_it_lasted(
    hass, hass_ws_client, hass_storage, freezer
):
    worked = session(
        "w1", "work", "2026-12-07T07:00:00+00:00", "2026-12-07T13:17:00+00:00"
    )
    call_ = session(
        "e1", "einsatz", "2026-12-07T18:00:00+00:00", "2026-12-07T19:28:00+00:00"
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [worked, call_]})
    await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    monday = (await ok_week(client, week_start=WEEK))["days"][0]

    shown = next(s for s in monday["sessions"] if s["id"] == "e1")
    assert shown["credited_h"] == pytest.approx(43 / 60, abs=1e-3)
    assert shown["lasted_h"] == pytest.approx(88 / 60, abs=1e-3)
    assert next(s for s in monday["sessions"] if s["id"] == "w1")["credited_h"] is None


LATE = session(
    "m1", "einsatz", "2026-11-24T20:30:00+00:00", "2026-11-24T22:20:00+00:00"
)
DECIDED = session(
    "m2",
    "einsatz",
    "2026-11-25T20:30:00+00:00",
    "2026-11-25T22:20:00+00:00",
    credit_next_day=True,
)
OCTOBER = session(
    "m3", "einsatz", "2026-10-27T20:30:00+00:00", "2026-10-27T22:20:00+00:00"
)


async def monthly(hass, hass_storage, freezer, sessions):
    seen, phone = reports(hass), phone_of(hass)
    seed(hass_storage, sessions=sessions, **base_from("2026-10-01"))
    await setup(hass, freezer, "2026-11-30 15:30", options=ON)
    await move_to(hass, freezer, "2026-11-30 20:00")
    seen.clear()
    phone.clear()
    await move_to(hass, freezer, "2026-12-01 10:00")
    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    (message,) = [c for c in phone if "November" in c.data["message"]]
    return report.data, message


async def test_the_monthly_report_counts_the_einsaetze_of_its_month_without_a_day(
    hass, hass_storage, freezer
):
    data, message = await monthly(hass, hass_storage, freezer, [LATE, DECIDED, OCTOBER])

    assert data["calls_without_credit_day"] == 1
    assert message.data["message"].splitlines()[-1] == "1 Einsatz ohne Anrechnungstag"


async def test_the_monthly_report_pluralises_and_stays_silent_without_any(
    hass, hass_storage, freezer
):
    second = session(
        "m4", "einsatz", "2026-11-26T20:30:00+00:00", "2026-11-26T22:20:00+00:00"
    )
    data, message = await monthly(hass, hass_storage, freezer, [LATE, second])
    assert data["calls_without_credit_day"] == 2
    assert "2 Einsätze ohne Anrechnungstag" in message.data["message"]


async def test_a_month_without_open_einsaetze_has_no_extra_line(
    hass, hass_storage, freezer
):
    data, message = await monthly(hass, hass_storage, freezer, [DECIDED])

    assert data["calls_without_credit_day"] == 0
    assert "Anrechnungstag" not in message.data["message"]
