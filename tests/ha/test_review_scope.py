import pytest

from ._export import session
from ._helpers import setup, state
from ._store_data import KEY, file_of
from .test_einsatz_decisions import BASE, NIGHT, WEEK, question, questions
from .test_panel import NOW, non_admin_client, ok_week
from .test_reports import base_from, move_to, phone_of, reports, seed


def from_day(day):
    return {"balance_base": {"start_date": day, "start_minutes": 0}}


async def test_the_week_loads_while_a_confirmed_einsatz_runs_past_22_oclock(
    hass, hass_ws_client, hass_storage, freezer
):
    running = session("r1", "einsatz", "2026-12-10T20:28:00+00:00", None)
    hass_storage[KEY] = file_of({**BASE, "sessions": [running]})
    await setup(hass, freezer, "2026-12-10 22:02")

    assert await questions(hass, hass_ws_client) == []


async def test_a_question_appears_once_that_einsatz_has_ended(
    hass, hass_ws_client, hass_storage, freezer
):
    ended = session(
        "r1", "einsatz", "2026-12-10T20:28:00+00:00", "2026-12-10T21:31:00+00:00"
    )
    hass_storage[KEY] = file_of({**BASE, "sessions": [ended]})
    await setup(hass, freezer, "2026-12-10 22:40")
    client = await non_admin_client(hass, hass_ws_client)

    asked = (await ok_week(client, week_start=WEEK))["einsatz_questions"]

    assert asked == [question(sid="r1", date="2026-12-10", start="21:28", end="22:31")]


async def test_an_einsatz_before_the_start_of_the_balance_asks_nothing(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**from_day("2026-12-09"), "sessions": [NIGHT]})
    await setup(hass, freezer, NOW)

    assert await questions(hass, hass_ws_client) == []


async def test_an_einsatz_on_the_start_day_of_the_balance_still_asks(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**from_day("2026-12-08"), "sessions": [NIGHT]})
    await setup(hass, freezer, NOW)

    assert await questions(hass, hass_ws_client) == [question()]


FULL = [
    session("w1", "work", "2026-12-08T07:00:00+00:00", "2026-12-08T15:00:00+00:00"),
    session("w2", "work", "2026-12-09T07:00:00+00:00", "2026-12-09T15:00:00+00:00"),
]


async def test_panel_sensor_and_day_row_agree_on_which_einsaetze_lack_a_day(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT, *FULL]})
    entry = await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client, week_start=WEEK)

    assert week["einsatz_questions"] == []
    shown = next(s for s in week["days"][1]["sessions"] if s["id"] == "n1")
    assert shown["credit_question"] is False
    assert (
        state(hass, entry, "einsatz_credited_today").attributes["anrechnungstag_fehlt"]
        == []
    )


async def test_the_day_row_flags_exactly_the_einsatz_that_is_asked(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of({**BASE, "sessions": [NIGHT]})
    entry = await setup(hass, freezer, NOW)
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client, week_start=WEEK)

    shown = next(s for s in week["days"][1]["sessions"] if s["id"] == "n1")
    assert shown["credit_question"] is True
    missing = state(hass, entry, "einsatz_credited_today").attributes[
        "anrechnungstag_fehlt"
    ]
    assert [m["id"] for m in missing] == ["n1"]


async def test_a_past_week_counts_only_the_days_from_the_start_of_the_balance(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of(from_day("2026-12-09"))
    await setup(hass, freezer, "2026-12-16 16:00")
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client, week_start=WEEK)

    assert week["difference_h"] == pytest.approx(-21)
    assert [d["before_start"] for d in week["days"]] == [True, True] + [False] * 5


async def test_a_week_entirely_before_the_start_of_the_balance_has_no_difference(
    hass, hass_ws_client, hass_storage, freezer
):
    hass_storage[KEY] = file_of(from_day("2026-12-14"))
    await setup(hass, freezer, "2026-12-16 16:00")
    client = await non_admin_client(hass, hass_ws_client)

    week = await ok_week(client, week_start=WEEK)

    assert week["difference_h"] is None
    assert all(d["before_start"] for d in week["days"])


LATE_ON_THE_30TH = session(
    "m1", "einsatz", "2026-11-30T20:30:00+00:00", "2026-11-30T22:20:00+00:00"
)
FIRST_OF_DECEMBER = session(
    "m2", "einsatz", "2026-12-01T20:30:00+00:00", "2026-12-01T22:20:00+00:00"
)
BEFORE_BASE = session(
    "m3", "einsatz", "2026-11-09T20:30:00+00:00", "2026-11-09T22:20:00+00:00"
)
FULL_DAY = [
    session("f1", "work", "2026-11-26T07:00:00+00:00", "2026-11-26T15:00:00+00:00")
]
FULL_NOVEMBER_DAY = session(
    "m4", "einsatz", "2026-11-26T20:30:00+00:00", "2026-11-26T22:20:00+00:00"
)


async def november(hass, hass_storage, freezer, sessions):
    seen, phone = reports(hass), phone_of(hass)
    seed(hass_storage, sessions=sessions, **base_from("2026-11-16"))
    await setup(hass, freezer, "2026-11-30 15:30", options={})
    await move_to(hass, freezer, "2026-11-30 20:00")
    seen.clear()
    phone.clear()
    await move_to(hass, freezer, "2026-12-01 10:00")
    (report,) = [e for e in seen if e.data["type"] == "monthly"]
    return report.data


async def test_the_monthly_count_follows_the_local_month_of_the_start(
    hass, hass_storage, freezer
):
    data = await november(
        hass, hass_storage, freezer, [LATE_ON_THE_30TH, FIRST_OF_DECEMBER]
    )

    assert data["calls_without_credit_day"] == 1


async def test_the_monthly_count_leaves_out_einsaetze_before_the_balance_start(
    hass, hass_storage, freezer
):
    data = await november(hass, hass_storage, freezer, [BEFORE_BASE, LATE_ON_THE_30TH])

    assert data["calls_without_credit_day"] == 1


async def test_the_monthly_count_leaves_out_einsaetze_nobody_is_asked_about(
    hass, hass_storage, freezer
):
    full_both = [
        session("f1", "work", "2026-11-30T07:00:00+00:00", "2026-11-30T15:00:00+00:00"),
        session("f2", "work", "2026-12-01T07:00:00+00:00", "2026-12-01T15:00:00+00:00"),
    ]
    data = await november(hass, hass_storage, freezer, [LATE_ON_THE_30TH, *full_both])

    assert data["calls_without_credit_day"] == 0
