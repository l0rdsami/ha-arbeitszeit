"""PR 6 follow-ups: balance start in the future, holiday notes.

Now = Mon 7 Dec 2026 08:00 Berlin; a workday with a 7:00 target and nothing worked.
"""

from __future__ import annotations

import pytest
from homeassistant.data_entry_flow import FlowResultType

from ._helpers import hours, serve_holidays, setup
from .test_holidays import PAYLOAD_2026, PAYLOAD_2027
from .test_options_flow import open_step, submit


async def start_balance_on(hass, entry, day: str) -> None:
    result = await open_step(hass, entry, "balance", "balance_start")
    await submit(hass, result, {"start_date": day, "start_balance": "0:00"})


async def test_balance_with_a_start_tomorrow_shows_nothing_for_today(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    await start_balance_on(hass, entry, "2026-12-08")

    assert hours(hass, entry, "balance") == pytest.approx(0.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(0.0)


async def test_balance_incl_today_counts_today_again_once_the_start_is_today(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    await start_balance_on(hass, entry, "2026-12-07")

    assert hours(hass, entry, "balance") == pytest.approx(0.0)
    assert hours(hass, entry, "balance_incl_today") == pytest.approx(-7.0)


@pytest.mark.parametrize(
    ("note", "shown"),
    [
        (
            "Gilt nur in Gemeinden mit überwiegend katholischer Bevölkerung "
            "(Art. 1 Abs. 1 Nr. 2 Feiertagsgesetz). Näheres beim Landratsamt.",
            "Gilt nur in Gemeinden mit überwiegend katholischer Bevölkerung "
            "(Art. 1 Abs. 1 Nr. 2 Feiertagsgesetz)",
        ),
        (
            "Nach Art. Zwei des Gesetzes nur in Augsburg. Mehr dazu im Netz.",
            "Nach Art. Zwei des Gesetzes nur in Augsburg",
        ),
        (
            "Gilt nur in Schulen, z. B. in Augsburg. Mehr dazu im Netz.",
            "Gilt nur in Schulen, z. B. in Augsburg",
        ),
        ("Nur in Augsburg", "Nur in Augsburg"),
    ],
)
async def test_a_holiday_note_is_not_cut_after_an_abbreviation(
    hass, hass_storage, holiday_api, freezer, note, shown
):
    payload = {"Testtag": {"datum": "2026-12-08", "hinweis": note}}
    serve_holidays(holiday_api, {2026: payload, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, "2026-12-07 08:00")

    result = await open_step(hass, entry, "holidays")

    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"]["notes"] == f"Testtag: {shown}"


async def test_the_known_regional_days_get_fixed_german_labels(
    hass, hass_storage, holiday_api, freezer
):
    serve_holidays(holiday_api, {2026: PAYLOAD_2026, 2027: PAYLOAD_2027})
    entry = await setup(hass, freezer, "2026-12-07 08:00", language="de")

    result = await open_step(hass, entry, "holidays")

    assert result["description_placeholders"]["notes"] == (
        "Mariä Himmelfahrt: Gilt nur in Gemeinden mit überwiegend katholischer "
        "Bevölkerung\n"
        "Augsburger Friedensfest: Gilt nur in der Stadt Augsburg\n"
        "Buß- und Bettag: Kein gesetzlicher Feiertag, nur schulfrei"
    )
