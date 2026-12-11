"""PR 16: the office zone feeds the Bürotag (IMPLEMENTATION §5.6b).

The person's state names the zone they are in; one hour per local day in the
configured zone makes a Bürotag. Synthetic names only.
"""

from __future__ import annotations

from ._detect import DAY, at, run_to, setup_detection

ZONE = "zone.test_office"
ZONE_NAME = "Test Office"
OPTS = {"office_zone": ZONE}


def zone(hass, name: str = ZONE_NAME) -> None:
    hass.states.async_set(ZONE, "0", {"friendly_name": name})


def where(hass, place: str) -> None:
    hass.states.async_set("person.test_user", place)


async def go(hass, freezer, when: str, place: str) -> None:
    await at(hass, freezer, when)
    where(hass, place)
    await hass.async_block_till_done()


def days(entry) -> list[tuple[str, str, str]]:
    return [
        (a.date.isoformat(), a.kind.value, a.source.value)
        for a in entry.runtime_data.data.absences
    ]


async def start(hass, freezer, now: str = f"{DAY} 07:00", **states):
    zone(hass)
    return await setup_detection(
        hass, freezer, now=now, options=OPTS, **{"person": "home", **states}
    )


async def test_an_hour_in_the_zone_makes_a_buerotag(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME)
    await run_to(hass, freezer, "08:59")
    assert days(entry) == []
    await run_to(hass, freezer, "09:01")
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_the_zone_name_is_compared_case_insensitively(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME.upper())
    await run_to(hass, freezer, "09:01")
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_two_visits_of_30_minutes_add_up(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "08:30", "not_home")
    await go(hass, freezer, "13:00", ZONE_NAME)
    await run_to(hass, freezer, "13:29")
    assert days(entry) == []
    await run_to(hass, freezer, "13:31")
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_59_minutes_make_nothing(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "08:59", "not_home")
    await run_to(hass, freezer, "20:00")
    assert days(entry) == []


async def test_home_and_other_zones_do_not_count(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", "home")
    await go(hass, freezer, "09:00", "Some Other Zone")
    await run_to(hass, freezer, "12:00")
    assert days(entry) == []


async def test_flapping_between_away_and_the_zone_keeps_the_daily_total(hass, freezer):
    """Real data: the person flaps for 1-4 minutes; the day's total still adds up."""
    entry = await start(hass, freezer)
    for when, place in (
        ("08:00", ZONE_NAME),
        ("08:20", "not_home"),
        ("08:23", ZONE_NAME),
        ("08:40", "not_home"),
        ("08:41", ZONE_NAME),
        ("09:00", "not_home"),
        ("09:04", ZONE_NAME),
    ):
        await go(hass, freezer, when, place)
    # 20 + 17 + 19 = 56 minutes so far, the 4 more come at 09:08
    await run_to(hass, freezer, "09:07")
    assert days(entry) == []
    await run_to(hass, freezer, "09:09")
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_unknown_person_or_missing_zone_changes_nothing(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME)
    await go(hass, freezer, "08:30", "unknown")
    await run_to(hass, freezer, "09:05")
    # unknown neither counts as time in the zone nor resets what was counted
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_without_the_option_there_is_no_buerotag(hass, freezer):
    zone(hass)
    entry = await setup_detection(hass, freezer, now=f"{DAY} 07:00")
    await go(hass, freezer, "08:00", ZONE_NAME)
    await run_to(hass, freezer, "10:00")
    assert days(entry) == []


async def test_a_zone_that_is_renamed_is_followed(hass, freezer):
    entry = await start(hass, freezer)
    zone(hass, "Renamed Place")
    await go(hass, freezer, "08:00", "Renamed Place")
    await run_to(hass, freezer, "09:01")
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_an_existing_manual_entry_for_the_day_is_kept(hass, freezer):
    from custom_components.arbeitszeit.core.model import AbsenceKind

    from ._helpers import call

    entry = await start(hass, freezer)
    await call(
        hass,
        "add_absence",
        start_date=DAY,
        end_date=DAY,
        kind=AbsenceKind.GLEITTAG.value,
        note="synthetic",
    )
    await go(hass, freezer, "08:00", ZONE_NAME)
    await run_to(hass, freezer, "09:05")
    assert days(entry) == [(DAY, "gleittag", "manual")]


async def test_the_time_in_the_zone_survives_a_restart(hass, freezer):
    entry = await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME)
    await run_to(hass, freezer, "08:30")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, "08:40")  # downtime, the person stays in the zone
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await run_to(hass, freezer, "08:55")
    assert days(entry) == []
    await run_to(hass, freezer, "09:01")
    assert days(entry) == [(DAY, "buerotag", "zone")]


async def test_the_day_is_saved(hass, hass_storage, freezer):
    from ._store_data import KEY

    await start(hass, freezer)
    await go(hass, freezer, "08:00", ZONE_NAME)
    await run_to(hass, freezer, "09:01")
    await hass.async_block_till_done()
    stored = hass_storage[KEY]["data"]["absences"]
    assert [(a["date"], a["kind"], a["source"]) for a in stored] == [
        (DAY, "buerotag", "zone")
    ]
