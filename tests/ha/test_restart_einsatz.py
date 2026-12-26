import pytest
from pytest_homeassistant_custom_component.common import async_capture_events

from ._detect import ENTITY, at, put, run_to, setup_detection, span, utc
from ._helpers import hours
from ._store_data import stored
from .test_einsatz_runtime import CHECK, LIVE, TAG, calls_of, pushes
from .test_live_mode import cleared_tags, press, refusals
from .test_notifications import phone_of

WORK = "2026-12-07"
FREE = "2026-12-12"


def when(day: str, clock: str) -> str:
    return f"{day} {clock}"


async def blind_restart(hass, entry, freezer, moment: str, first: str | None) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, moment)
    hass.states.async_remove(ENTITY["einsatz_alarm"])
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    if first is not None:
        freezer.tick(1)
        put(hass, einsatz_alarm=first)
        await hass.async_block_till_done()


async def call_running(hass, freezer, day: str):
    entry = await setup_detection(hass, freezer, now=when(day, "07:50"), options=LIVE)
    await at(hass, freezer, when(day, "08:00"), presence="on", power="160.0")
    await run_to(hass, freezer, when(day, "08:05"))
    await at(hass, freezer, when(day, "10:00"), einsatz_alarm="on")
    await at(hass, freezer, when(day, "10:04"), person="not_home", presence="off")
    await run_to(hass, freezer, when(day, "10:10"))
    return entry


def calls_now(hass_storage) -> list[dict]:
    return calls_of(stored(hass_storage), "einsatz")


@pytest.mark.parametrize("restarts", [1, 2, 3])
async def test_a_restart_with_the_alarm_unknown_and_then_on_keeps_one_call(
    hass, hass_storage, freezer, restarts
):
    phone = phone_of(hass)
    seen = async_capture_events(hass, "arbeitszeit_einsatz_check")
    entry = await call_running(hass, freezer, WORK)
    (first,) = calls_now(hass_storage)

    for i in range(restarts):
        stamp = f"10:{30 + 2 * i}"
        await blind_restart(
            hass, entry, freezer, when(WORK, stamp), "on" if i == restarts - 1 else None
        )
    await run_to(hass, freezer, when(WORK, "11:00"))

    assert calls_now(hass_storage) == [first]
    assert seen == [] and pushes(phone) == []
    assert TAG not in cleared_tags(phone)
    await at(hass, freezer, when(WORK, "11:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(WORK, "11:40"))

    (done,) = calls_now(hass_storage)
    assert span(done) == (utc(when(WORK, "10:00")), utc(when(WORK, "11:30")))
    assert done["confirmed"] is True
    assert done["id"] == first["id"]
    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert span(work) == (utc(when(WORK, "08:02")), utc(when(WORK, "10:00")))
    assert hours(hass, entry, "einsatz_today") == pytest.approx(1.5)
    assert hours(hass, entry, "einsatz_credited_today") == pytest.approx(1.5)
    assert hours(hass, entry, "today") == pytest.approx(118 / 60 + 1.5, abs=1e-3)
    assert pushes(phone) == []


async def test_an_unconfirmed_call_continues_the_same_way(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, options=LIVE)
    await at(hass, freezer, when(WORK, "10:00"), einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:03"))
    (first,) = calls_now(hass_storage)
    assert first["confirmed"] is False

    await blind_restart(hass, entry, freezer, when(WORK, "10:04"), "on")
    await run_to(hass, freezer, when(WORK, "10:06"))

    assert calls_now(hass_storage) == [first]
    assert pushes(phone) == []
    await at(hass, freezer, when(WORK, "10:07"), person="not_home")
    await run_to(hass, freezer, when(WORK, "10:30"))
    (confirmed,) = calls_now(hass_storage)
    assert (confirmed["id"], confirmed["confirmed"]) == (first["id"], True)


async def test_on_a_free_day_the_call_continues_too(hass, hass_storage, freezer):
    phone = phone_of(hass)
    entry = await call_running(hass, freezer, FREE)
    (first,) = calls_now(hass_storage)
    await blind_restart(hass, entry, freezer, when(FREE, "10:30"), "on")
    await run_to(hass, freezer, when(FREE, "11:00"))

    assert calls_now(hass_storage) == [first]
    assert pushes(phone) == []

    await at(hass, freezer, when(FREE, "11:30"), einsatz_alarm="off")
    await run_to(hass, freezer, when(FREE, "11:40"))
    assert calls_now(hass_storage) == []
    assert hours(hass, entry, "today") == pytest.approx(118 / 60, abs=1e-3)


async def test_the_first_known_reading_off_asks_and_the_call_stays(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await call_running(hass, freezer, WORK)
    await blind_restart(hass, entry, freezer, when(WORK, "10:30"), None)
    await run_to(hass, freezer, when(WORK, "10:33"))
    assert pushes(phone) == []

    put(hass, einsatz_alarm="off")
    await run_to(hass, freezer, when(WORK, "10:36"))

    assert pushes(phone) == [CHECK]
    (running,) = calls_now(hass_storage)
    assert running["end"] is None
    await press(hass, "EINSATZ_ENDED")
    (done,) = calls_now(hass_storage)
    assert done["end"] == utc(when(WORK, "10:36"))
    assert refusals(phone) == []


async def test_still_unknown_after_five_minutes_asks_and_on_clears_the_question(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await call_running(hass, freezer, WORK)
    await blind_restart(hass, entry, freezer, when(WORK, "10:30"), None)
    await run_to(hass, freezer, when(WORK, "10:34"))
    assert pushes(phone) == []
    await run_to(hass, freezer, when(WORK, "10:36"))
    assert pushes(phone) == [CHECK]
    (first,) = calls_now(hass_storage)

    put(hass, einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:50"))

    assert calls_now(hass_storage) == [first]
    assert cleared_tags(phone).count(TAG) == 1
    assert pushes(phone) == [CHECK]


async def test_the_end_sensor_ends_the_call_while_the_alarm_is_unknown(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await call_running(hass, freezer, WORK)
    await blind_restart(hass, entry, freezer, when(WORK, "10:30"), None)

    await at(hass, freezer, when(WORK, "10:32"), einsatz_end="on")
    await run_to(hass, freezer, when(WORK, "10:50"))

    (done,) = calls_now(hass_storage)
    assert done["end"] == utc(when(WORK, "10:32"))
    assert pushes(phone) == []


async def test_a_reload_while_the_alarm_is_unknown_does_not_split_the_call(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await call_running(hass, freezer, WORK)
    (first,) = calls_now(hass_storage)
    hass.states.async_set(ENTITY["einsatz_alarm"], "unknown")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, when(WORK, "10:13"))
    put(hass, einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:40"))

    assert calls_now(hass_storage) == [first]
    assert pushes(phone) == []


async def test_a_known_off_alarm_that_turns_on_again_is_a_new_call(
    hass, hass_storage, freezer
):
    entry = await call_running(hass, freezer, WORK)
    await blind_restart(hass, entry, freezer, when(WORK, "10:30"), "off")
    await at(hass, freezer, when(WORK, "10:50"), einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "11:00"))

    first, second = calls_now(hass_storage)
    assert span(first) == (utc(when(WORK, "10:00")), utc(when(WORK, "10:50")))
    assert span(second) == (utc(when(WORK, "10:50")), None)


async def left_during_downtime(hass, freezer):
    entry = await setup_detection(hass, freezer, now=when(WORK, "07:50"), options=LIVE)
    await at(hass, freezer, when(WORK, "08:00"), presence="on", power="160.0")
    await run_to(hass, freezer, when(WORK, "08:05"))
    await at(hass, freezer, when(WORK, "10:00"), einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:02"))
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await run_to(hass, freezer, when(WORK, "10:04"))
    put(hass, person="not_home", presence="off")
    hass.states.async_remove(ENTITY["einsatz_alarm"])
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_a_known_off_after_leaving_during_downtime_asks_and_cuts_nothing(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await left_during_downtime(hass, freezer)
    await run_to(hass, freezer, when(WORK, "10:05"))
    put(hass, einsatz_alarm="off")
    await run_to(hass, freezer, when(WORK, "10:08"))

    assert pushes(phone) == [CHECK]
    (einsatz,) = calls_now(hass_storage)
    assert einsatz["confirmed"] is False
    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert work["end"] is None


async def test_a_known_on_after_leaving_during_downtime_confirms_and_cuts_at_the_alarm(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    await left_during_downtime(hass, freezer)
    await run_to(hass, freezer, when(WORK, "10:05"))
    put(hass, einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:08"))

    (einsatz,) = calls_now(hass_storage)
    assert einsatz["confirmed"] is True
    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert work["end"] == utc(when(WORK, "10:00"))
    assert pushes(phone) == []


async def test_ten_minutes_running_out_while_unknown_still_confirm_a_call_left_in_time(
    hass, hass_storage, freezer
):
    await left_during_downtime(hass, freezer)
    await run_to(hass, freezer, when(WORK, "10:12"))
    put(hass, einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:15"))

    (einsatz,) = calls_now(hass_storage)
    assert einsatz["confirmed"] is True
    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert work["end"] == utc(when(WORK, "10:00"))


async def test_a_first_off_after_an_unknown_start_still_confirms_by_leaving_in_time(
    hass, hass_storage, freezer
):
    phone = phone_of(hass)
    entry = await setup_detection(hass, freezer, now=when(WORK, "07:50"), options=LIVE)
    await at(hass, freezer, when(WORK, "08:00"), presence="on", power="160.0")
    await run_to(hass, freezer, when(WORK, "08:05"))
    await at(hass, freezer, when(WORK, "10:00"), einsatz_alarm="on")
    await run_to(hass, freezer, when(WORK, "10:01"))
    await blind_restart(hass, entry, freezer, when(WORK, "10:03"), "off")
    await at(hass, freezer, when(WORK, "10:05"), person="not_home", presence="off")
    await run_to(hass, freezer, when(WORK, "10:08"))

    (einsatz,) = calls_now(hass_storage)
    assert einsatz["confirmed"] is True
    (work,) = [s for s in stored(hass_storage) if s["kind"] == "work"]
    assert work["end"] == utc(when(WORK, "10:00"))
    assert pushes(phone) == [CHECK]
