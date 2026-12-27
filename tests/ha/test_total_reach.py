import pytest

from ._export import session
from ._helpers import call, setup
from .test_einsatz_credit import week
from .test_reports import base_from, seed


async def test_the_total_says_how_far_it_reaches_and_names_weeks_booked_too_high(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(
        hass_storage,
        sessions=[
            session(
                "a", "work", "2026-11-30T07:00:00+00:00", "2026-11-30T13:00:00+00:00"
            ),
            session(
                "b", "work", "2026-12-07T07:00:00+00:00", "2026-12-07T13:00:00+00:00"
            ),
        ],
        **base_from("2026-11-30"),
    )
    await setup(hass, freezer, "2026-12-16 12:00")
    await call(hass, "book_week", date="2026-11-30", hours="7:11")

    total = (await week(hass, hass_ws_client, "2026-12-14"))["total"]

    assert total["until"] == "2026-12-13"
    assert total["over_weeks"] == [
        {"week_start": "2026-11-30", "over_h": pytest.approx(1 + 11 / 60, abs=1e-3)}
    ]
    assert [w["week_start"] for w in total["open_weeks"]] == ["2026-12-07"]


async def test_a_day_says_how_much_of_its_einsatz_is_estimated(
    hass, hass_ws_client, hass_storage, freezer
):
    def on(sid, start, end, **more):
        day = "2026-12-08"
        return session(
            sid, "einsatz", f"{day}T{start}:00+00:00", f"{day}T{end}:00+00:00", **more
        )

    seed(
        hass_storage,
        sessions=[
            on("stated", "08:00", "09:00", employer_credit_minutes=60),
            on("open", "10:00", "10:30"),
        ],
        **base_from("2026-12-07"),
    )
    await setup(hass, freezer, "2026-12-16 12:00")

    tuesday = (await week(hass, hass_ws_client, "2026-12-07"))["days"][1]

    assert tuesday["einsatz_credit_h"] == 1.5
    assert tuesday["einsatz_estimated_h"] == 0.5
