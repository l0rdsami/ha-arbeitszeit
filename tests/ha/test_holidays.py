"""PR 5: holidays from feiertage-api.de (IMPL §4, §9 row 5, S-L19/S-L20).

The HTTP boundary is the only mock. The names are the real ones (the regional
defaults depend on them); the dates are invented to fall on weekdays of the test
week. Dec 2026: Mo 7, Di 8, Mi 9, Do 10, Fr 11; Di 29 and Jan 1 2027 for the
year change.
"""

from __future__ import annotations

import asyncio
import re

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from ._helpers import (
    HOLIDAY_URL,
    call,
    holiday_requests,
    move_to,
    serve_holidays,
    setup,
    targets,
)
from ._store_data import KEY, file_of

REGIONAL = "Gilt nur in einem Teil von Bayern"
PAYLOAD_2026 = {
    "Weihnachtstag": {"datum": "2026-12-25", "hinweis": ""},
    "Mariä Himmelfahrt": {"datum": "2026-12-08", "hinweis": REGIONAL},
    "Augsburger Friedensfest": {"datum": "2026-12-10", "hinweis": REGIONAL},
    "Buß- und Bettag": {"datum": "2026-12-11", "hinweis": REGIONAL},
}
# Mo Di Mi Do Fr Sa So: Mariä Himmelfahrt (Di) on, Friedensfest (Do) and
# Buß- und Bettag (Fr) off by default
DEFAULT_WEEK = [7.0, 0.0, 7.0, 7.0, 7.0, 0.0, 0.0]
PAYLOAD_2027 = {"Neujahrstag": {"datum": "2027-01-01", "hinweis": ""}}


async def test_this_and_next_year_are_fetched_with_nothing_but_year_and_state(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})

    entry = await setup(hass, freezer, "2026-12-09 10:00")

    assert sorted(holiday_requests(holiday_api)) == [("2026", "BY"), ("2027", "BY")]
    for _method, url, body, _headers in holiday_api.mock_calls:
        assert body is None
        assert set(url.query) == {"jahr", "nur_land"}
    assert hass_storage[KEY]["data"]["holidays"] == {
        "2026": PAYLOAD_2026,
        "2027": PAYLOAD_2027,
    }
    assert targets(hass, entry) == DEFAULT_WEEK


async def test_regional_days_follow_the_bavarian_defaults(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})

    entry = await setup(hass, freezer, "2026-12-09 10:00")

    # S-L19: Friedensfest and Buß- und Bettag are normal workdays, Mariä Himmelfahrt
    # is a holiday
    assert targets(hass, entry) == DEFAULT_WEEK


async def test_a_fresh_payload_replaces_the_cached_one_of_that_year(
    hass, hass_storage, holiday_api, freezer
):
    hass_storage[KEY] = file_of(
        {
            "holidays": {
                "2026": {"Weihnachtstag": {"datum": "2026-12-09", "hinweis": ""}}
            },
            "holidays_fetched_at": "2026-11-01T10:00:00+00:00",
        }
    )
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})

    entry = await setup(hass, freezer, "2026-12-09 10:00")

    assert targets(hass, entry) == DEFAULT_WEEK  # Wed 9 is a workday again


async def test_failed_fetch_uses_the_cached_holidays_without_an_error(
    hass, hass_storage, holiday_api, freezer
):
    # S-L20
    hass_storage[KEY] = file_of(
        {
            "holidays": {"2026": PAYLOAD_2026, "2027": PAYLOAD_2027},
            "holidays_fetched_at": "2026-11-01T10:00:00+00:00",
        }
    )
    serve_holidays(holiday_api, {})  # everything answers 503

    entry = await setup(hass, freezer, "2026-12-09 10:00")

    assert holiday_requests(holiday_api)  # it did try
    assert targets(hass, entry) == DEFAULT_WEEK
    assert hass_storage[KEY]["data"]["holidays"]["2026"] == PAYLOAD_2026


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param("<html>maintenance</html>", id="not-json"),
        pytest.param([], id="list"),
        pytest.param({"Neujahrstag": {"datum": "soon"}}, id="bad-date"),
        pytest.param({"Neujahrstag": "2027-01-01"}, id="bad-entry"),
    ],
)
async def test_an_unusable_answer_counts_as_a_failed_fetch(
    hass, hass_storage, holiday_api, freezer, answer
):
    hass_storage[KEY] = file_of(
        {
            "holidays": {"2026": PAYLOAD_2026},
            "holidays_fetched_at": "2026-11-01T10:00:00+00:00",
        }
    )
    serve_holidays(holiday_api, {2026: answer})

    entry = await setup(hass, freezer, "2026-12-09 10:00")

    assert targets(hass, entry) == DEFAULT_WEEK
    assert hass_storage[KEY]["data"]["holidays"]["2026"] == PAYLOAD_2026


async def test_fetching_next_year_keeps_this_year(
    hass, hass_storage, holiday_api, freezer
):
    # Mon 28 Dec 2026: this year is cached (fetched 3 days ago), next year is not.
    # This year's fetch fails again; it must stay, next year arrives.
    this_year = {"Jahresendtag": {"datum": "2026-12-29", "hinweis": ""}}
    hass_storage[KEY] = file_of(
        {
            "holidays": {"2026": this_year},
            "holidays_fetched_at": "2026-12-25T10:00:00+00:00",
        }
    )
    serve_holidays(holiday_api, {2027: PAYLOAD_2027})

    entry = await setup(hass, freezer, "2026-12-28 10:00")

    assert holiday_requests(holiday_api)[-1] == ("2027", "BY")
    stored = hass_storage[KEY]["data"]["holidays"]
    assert stored == {"2026": this_year, "2027": PAYLOAD_2027}
    # week Mo 28 Dec - So 3 Jan: Di 29 (cached 2026) and Fr 1 Jan (fetched 2027)
    assert targets(hass, entry) == [7.0, 0.0, 7.0, 7.0, 0.0, 0.0, 0.0]


async def test_a_new_year_fetches_the_new_current_and_next_year(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2027: PAYLOAD_2027, 2028: {}})

    await setup(hass, freezer, "2027-01-04 10:00")

    assert sorted(holiday_requests(holiday_api)) == [("2027", "BY"), ("2028", "BY")]


async def test_the_cache_is_refreshed_after_a_week_and_not_before(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, "2026-12-09 10:00")
    assert len(holiday_requests(holiday_api)) == 2

    changed = {"Weihnachtstag": {"datum": "2026-12-16", "hinweis": ""}}
    serve_holidays(holiday_api, {2026: changed, 2027: PAYLOAD_2027})
    await move_to(hass, freezer, "2026-12-15 10:00")  # 6 days later
    assert holiday_requests(holiday_api) == []

    await move_to(hass, freezer, "2026-12-16 10:00")  # 7 days later
    assert sorted(holiday_requests(holiday_api)) == [("2026", "BY"), ("2027", "BY")]
    assert hass_storage[KEY]["data"]["holidays"]["2026"] == changed
    # Wed 16 Dec is now a holiday
    assert targets(hass, entry)[2] == 0.0


# The freezer also freezes the monotonic clock, so `asyncio.timeout` can never
# fire in this test and a broken reload would hang the whole run. pytest-timeout
# works on the real clock (a signal) and turns the hang into a failure.
@pytest.mark.timeout(20, method="signal")
async def test_a_fetch_still_running_at_reload_cannot_overwrite_newer_data(
    hass, hass_storage, holiday_api, freezer
):
    gate = asyncio.Event()
    calls: list[str] = []

    async def hang_once(method, url, data):
        calls.append(url)
        if len(calls) > 1:
            return AiohttpClientMockResponse(method, url, status=503)
        await gate.wait()
        return AiohttpClientMockResponse(method, url, json=PAYLOAD_2026)

    holiday_api.clear_requests()
    holiday_api.get(re.compile(re.escape(HOLIDAY_URL) + ".*"), side_effect=hang_once)

    entry = await setup(hass, freezer, "2026-12-07 16:30")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="15:00:00",
        kind="work",
    )

    gate.set()  # the old fetch would now finish
    await hass.async_block_till_done()

    assert [s["start"] for s in hass_storage[KEY]["data"]["sessions"]] == [
        "2026-12-07T07:00:00+00:00"
    ]
