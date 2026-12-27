import pytest

from ._export import absence, session
from ._helpers import call, setup
from .test_einsatz_credit import week
from .test_panel import non_admin_client, ok_week
from .test_reports import base_from, seed

H = pytest.approx


async def overview(hass, hass_ws_client) -> dict:
    client = await non_admin_client(hass, hass_ws_client)
    await client.send_json_auto_id({"type": "arbeitszeit/overview"})
    msg = await client.receive_json()
    assert msg["success"], msg
    return msg["result"]


def work(sid, day, start, end):
    return session(sid, "work", f"{day}T{start}:00+00:00", f"{day}T{end}:00+00:00")


def by_week(result) -> dict:
    return {w["week_start"]: w for w in result["weeks"]}


async def test_every_week_from_the_start_date_has_its_hours_and_what_is_open(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(
        hass_storage,
        sessions=[
            work("mon", "2026-11-02", "07:00", "15:00"),
            work("open", "2026-11-09", "07:00", "13:00"),
            work("short", "2026-11-16", "07:00", "17:00"),
        ],
        **base_from("2026-11-04"),
    )
    await setup(hass, freezer, "2026-12-16 12:00")
    await call(hass, "book_week", date="2026-11-02", hours="8:00")
    await call(hass, "book_week", date="2026-11-16", hours="9:01")
    await call(hass, "book_week", date="2026-11-23", hours="0:48")

    result = await overview(hass, hass_ws_client)

    assert result["start_date"] == "2026-11-04"
    assert result["today"] == "2026-12-16"
    assert [w["week_start"] for w in result["weeks"]] == [
        "2026-11-02",
        "2026-11-09",
        "2026-11-16",
        "2026-11-23",
        "2026-11-30",
        "2026-12-07",
        "2026-12-14",
    ]
    weeks = by_week(result)
    assert weeks["2026-11-02"] == {
        "week_start": "2026-11-02",
        "worked_h": 8.0,
        "booked_h": 8.0,
        "open_h": 0.0,
        "calls": 0,
        "off": None,
    }
    assert weeks["2026-11-09"]["booked_h"] is None
    assert weeks["2026-11-09"]["open_h"] == 6.0
    assert weeks["2026-11-16"]["open_h"] == H(59 / 60, abs=1e-3)
    assert weeks["2026-11-23"]["worked_h"] == 0.0
    assert weeks["2026-11-23"]["open_h"] == H(-0.8)


async def test_the_overview_and_the_week_view_show_the_same_figures(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(
        hass_storage,
        sessions=[
            work("a", "2026-12-07", "07:00", "13:25"),
            work("night", "2026-12-12", "22:30", "23:45"),
        ],
        **base_from("2026-12-07"),
    )
    await setup(hass, freezer, "2026-12-16 12:00")
    await call(hass, "book_week", date="2026-12-07", hours="7:00")

    row = by_week(await overview(hass, hass_ws_client))["2026-12-07"]
    booking = (await week(hass, hass_ws_client, "2026-12-07"))["booking"]

    assert row["worked_h"] == booking["recorded_h"]
    assert row["booked_h"] == booking["booked_h"]
    assert row["open_h"] == booking["open_h"]


async def test_the_night_the_clocks_change_counts_the_hours_really_worked(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(
        hass_storage,
        sessions=[
            session(
                "dst",
                "work",
                "2026-10-24T23:00:00+00:00",
                "2026-10-25T03:00:00+00:00",
            )
        ],
        **base_from("2026-10-19"),
    )
    await setup(hass, freezer, "2026-10-28 12:00")

    weeks = by_week(await overview(hass, hass_ws_client))

    assert weeks["2026-10-19"]["worked_h"] == 4.0
    assert weeks["2026-10-26"]["worked_h"] == 0.0


async def test_a_call_is_missing_until_handed_in_and_again_after_fourteen_days(
    hass, hass_ws_client, hass_storage, freezer
):
    def on(sid, day, **more):
        return session(
            sid,
            "einsatz",
            f"{day}T09:00:00+00:00",
            f"{day}T10:00:00+00:00",
            **more,
        )

    seed(
        hass_storage,
        sessions=[
            on("form", "2026-11-03"),
            on("young", "2026-11-10", form_handed_in="2026-12-02"),
            on("late", "2026-11-17", form_handed_in="2026-12-01"),
            on("none", "2026-11-24", no_credit=True),
            on("done", "2026-11-25", employer_credit_minutes=60),
            on("unsure", "2026-11-26", confirmed=False),
        ],
        **base_from("2026-11-02"),
    )
    await setup(hass, freezer, "2026-12-16 08:00")

    weeks = by_week(await overview(hass, hass_ws_client))

    assert [weeks[d]["calls"] for d in ("2026-11-02", "2026-11-09")] == [1, 0]
    assert [weeks[d]["calls"] for d in ("2026-11-16", "2026-11-23")] == [1, 0]


async def test_a_call_over_sunday_midnight_belongs_to_the_week_it_began_in(
    hass, hass_ws_client, hass_storage, freezer
):
    seed(
        hass_storage,
        sessions=[
            session(
                "over",
                "einsatz",
                "2026-12-06T22:30:00+00:00",
                "2026-12-06T23:30:00+00:00",
            )
        ],
        **base_from("2026-11-30"),
    )
    await setup(hass, freezer, "2026-12-16 08:00")

    weeks = by_week(await overview(hass, hass_ws_client))

    assert weeks["2026-11-30"]["calls"] == 1
    assert weeks["2026-12-07"]["calls"] == 0
    days = (await week(hass, hass_ws_client, "2026-11-30"))["days"]
    assert [s["id"] for s in days[6]["sessions"]] == ["over"]


async def test_a_week_off_is_named_by_its_absence_or_called_free_when_mixed(
    hass, hass_ws_client, hass_storage, freezer
):
    def days(month, first, last, kind):
        return [absence(f"2026-{month}-{d:02d}", kind) for d in range(first, last + 1)]

    seed(
        hass_storage,
        sessions=[],
        absences=[
            *days("11", 2, 6, "urlaub"),
            absence("2026-11-09", "urlaub"),
            *days("11", 10, 13, "gleittag"),
            *days("11", 16, 19, "urlaub"),
        ],
        **base_from("2026-11-02"),
    )
    await setup(hass, freezer, "2026-12-16 08:00")

    weeks = by_week(await overview(hass, hass_ws_client))

    assert weeks["2026-11-02"]["off"] == "urlaub"
    assert weeks["2026-11-09"]["off"] == "frei"
    assert weeks["2026-11-16"]["off"] is None
    assert weeks["2026-11-23"]["off"] is None


async def test_a_ledger_without_entries_has_its_weeks_with_nothing_in_them(
    hass, hass_ws_client, freezer
):
    await setup(hass, freezer, "2026-12-16 08:00")

    result = await overview(hass, hass_ws_client)

    assert result["weeks"] == [
        {
            "week_start": "2026-12-14",
            "worked_h": 0.0,
            "booked_h": None,
            "open_h": 0.0,
            "calls": 0,
            "off": None,
        }
    ]


async def test_the_week_says_that_the_overview_exists(hass, hass_ws_client, freezer):
    await setup(hass, freezer, "2026-12-16 08:00")
    client = await non_admin_client(hass, hass_ws_client)

    assert (await ok_week(client))["lookback"] is True
