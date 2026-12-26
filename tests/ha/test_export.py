import asyncio
import threading
import time
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from ._export import (
    HEADER,
    MONTH_ROWS,
    NOW,
    export,
    month,
    month_data,
    parsed,
    session,
)
from ._helpers import call, setup
from ._store_data import KEY, file_of


async def test_a_scripted_month_has_one_row_per_day_with_the_ledger_figures(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)

    result = await export(hass, "this_month")

    assert parsed(result["path"]) == [HEADER, *MONTH_ROWS]


async def test_the_file_is_in_the_media_folder_and_named_after_the_range(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)

    result = await export(hass, "this_month")

    expected = media / "arbeitszeit" / "arbeitszeit_2026-12-03_2026-12-11.csv"
    assert result == {"path": str(expected)}
    assert expected.is_file()
    assert [p.name for p in (media / "arbeitszeit").iterdir()] == [expected.name]
    assert not str(expected).startswith(hass.config.path("www"))


async def test_the_same_period_overwrites_its_file(hass, hass_storage, freezer, media):
    await month(hass, hass_storage, freezer)
    first = await export(hass, "this_month")
    await call(hass, "add_session", date="2026-12-11", start="12:00", end="12:45")

    second = await export(hass, "this_month")

    assert second == first
    last = parsed(second["path"])[-1]
    assert last[6] == "4,75"
    assert len(list((media / "arbeitszeit").iterdir())) == 1


async def test_no_notes_ids_or_reasons_are_in_the_file(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)

    result = await export(hass, "this_month")

    text = Path(result["path"]).read_text(encoding="utf-8-sig")
    for secret in ("private note", "secret", "s1", "j1", "b1"):
        assert secret not in text


async def test_a_session_over_midnight_shows_24_00_and_00_00(
    hass, hass_storage, freezer, media
):
    data = {
        "sessions": [
            session(
                "s1", "work", "2026-12-07T21:00:00+00:00", "2026-12-08T01:00:00+00:00"
            )
        ],
        "balance_base": {"start_date": "2026-12-07", "start_minutes": 0},
    }
    hass_storage[KEY] = file_of(data)
    await setup(hass, freezer, "2026-12-08 12:00")

    rows = parsed((await export(hass, "this_month"))["path"])

    assert rows[1][3:5] == ["22:00", "24:00"]
    assert rows[2][3:5] == ["00:00", "02:00"]


@pytest.mark.parametrize(
    ("period", "first", "last"),
    [
        ("this_week", "2026-12-07", "2026-12-11"),
        ("last_week", "2026-11-30", "2026-12-06"),
        ("this_month", "2026-12-01", "2026-12-11"),
        ("last_month", "2026-11-01", "2026-11-30"),
        ("this_year", "2026-01-01", "2026-12-11"),
        ("last_year", "2025-01-01", "2025-12-31"),
    ],
)
async def test_each_period_gives_its_range_cut_to_today(
    hass, hass_storage, freezer, media, period, first, last
):
    hass_storage[KEY] = file_of(
        {"balance_base": {"start_date": "2025-01-01", "start_minutes": 0}}
    )
    await setup(hass, freezer, NOW)

    result = await export(hass, period)

    assert result["path"].endswith(f"arbeitszeit_{first}_{last}.csv")
    rows = parsed(result["path"])
    assert rows[1][0] == date.fromisoformat(first).strftime("%d.%m.%Y")
    assert rows[-1][0] == date.fromisoformat(last).strftime("%d.%m.%Y")
    assert (
        len(rows) - 1 == (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
    )


async def test_a_custom_range_is_cut_to_the_balance_start_and_today(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)

    result = await export(hass, "custom", **{"from": "2026-11-20", "to": "2027-01-31"})

    assert result["path"].endswith("arbeitszeit_2026-12-03_2026-12-11.csv")


async def test_the_period_is_cut_to_the_balance_start(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)

    result = await export(hass, "last_week")

    assert result["path"].endswith("arbeitszeit_2026-12-03_2026-12-06.csv")


@pytest.mark.parametrize(
    "bounds",
    [
        {"period": "custom", "from": "2026-12-09", "to": "2026-12-08"},
        {"period": "custom", "from": "2026-11-01", "to": "2026-12-02"},
        {"period": "custom", "from": "2026-12-12", "to": "2026-12-20"},
        {"period": "last_month"},
        {"period": "last_year"},
        {"period": "custom", "from": "2026-12-05"},
        {"period": "custom", "to": "2026-12-05"},
        {"period": "custom"},
    ],
)
async def test_a_range_with_nothing_to_export_is_refused_and_writes_nothing(
    hass, hass_storage, freezer, media, bounds
):
    await month(hass, hass_storage, freezer)

    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "export", **bounds)

    assert err.value.translation_key.startswith("export_")
    assert list(media.iterdir()) == []


async def test_without_a_media_folder_the_export_fails_cleanly(
    hass, hass_storage, freezer
):
    await month(hass, hass_storage, freezer)
    hass.config.media_dirs = {}

    with pytest.raises(HomeAssistantError) as err:
        await export(hass, "this_month")

    assert err.value.translation_key == "export_no_media_folder"


async def test_a_file_that_cannot_be_written_is_an_error_not_a_crash(
    hass, hass_storage, freezer, tmp_path
):
    blocker = tmp_path / "blocked"
    blocker.write_text("")
    hass.config.media_dirs = {"local": str(blocker)}
    await month(hass, hass_storage, freezer)

    with pytest.raises(HomeAssistantError) as err:
        await export(hass, "this_month")

    assert err.value.translation_key == "export_write_failed"


async def test_a_year_of_tracked_days_exports_quickly(
    hass, hass_storage, freezer, media
):
    sessions = []
    day = date(2026, 1, 1)
    while day <= date(2026, 12, 10):
        if day.weekday() < 5:
            sessions.append(
                session(
                    f"s{day}",
                    "work",
                    f"{day}T07:00:00+00:00",
                    f"{day}T15:00:00+00:00",
                )
            )
        day += timedelta(days=1)
    data = {
        "sessions": sessions,
        "balance_base": {"start_date": "2026-01-01", "start_minutes": 0},
    }
    hass_storage[KEY] = file_of(data)
    await setup(hass, freezer, NOW)

    started = time.perf_counter()
    result = await export(hass, "this_year")
    took = time.perf_counter() - started

    rows = parsed(result["path"])
    assert len(rows) == 1 + 345
    assert took < 5


async def test_two_overlapping_exports_of_one_period_both_succeed_with_a_complete_file(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)
    barrier = threading.Barrier(2, timeout=5)
    original = Path.replace

    def meeting(self, target):
        barrier.wait()
        return original(self, target)

    with patch.object(Path, "replace", meeting):
        first, second = await asyncio.gather(
            export(hass, "this_month"), export(hass, "this_month")
        )

    assert first == second
    assert len(parsed(first["path"])) == 1 + len(MONTH_ROWS)
    assert [p.name for p in (media / "arbeitszeit").iterdir()] == [
        "arbeitszeit_2026-12-03_2026-12-11.csv"
    ]


async def test_a_failed_write_leaves_no_temporary_file_behind(
    hass, hass_storage, freezer, media
):
    await month(hass, hass_storage, freezer)

    def refuse(self, target):
        raise PermissionError

    with patch.object(Path, "replace", refuse), pytest.raises(HomeAssistantError):
        await export(hass, "this_month")

    assert list((media / "arbeitszeit").iterdir()) == []


async def test_today_with_a_running_session_has_no_end(
    hass, hass_storage, freezer, media
):
    running = session("s9", "work", "2026-12-11T11:00:00+00:00", None)
    data = month_data()
    data["sessions"] = [*data["sessions"][:-1], running]
    hass_storage[KEY] = file_of(data)
    await setup(hass, freezer, NOW)

    last = parsed((await export(hass, "this_month"))["path"])[-1]

    assert last[0] == "11.12.2026"
    assert last[3:5] == ["12:00", ""]
    assert last[6] == "1,00"
