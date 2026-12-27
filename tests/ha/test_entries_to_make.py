from ._helpers import call
from .test_week_booking import MON, booking_of, setup


async def test_the_week_names_the_entries_and_what_is_open(
    hass, hass_storage, freezer, hass_ws_client
):
    await setup(hass, freezer, "2026-12-11 15:00")
    await call(hass, "add_session", date=MON, start="08:00", end="15:00")
    await call(hass, "add_session", date="2026-12-11", start="08:00", end="10:00")

    booking = await booking_of(hass, hass_ws_client)

    assert booking["entries"] == [
        "Mo: Ganztägige Mobilarbeit (7:00 h)",
        "Fr: Anteilige Mobilarbeit 2:00 h (Rest der Woche)",
    ]
    assert booking["open_h"] == 9.0

    await call(hass, "book_week", date=MON, hours="8:45")
    booking = await booking_of(hass, hass_ws_client)

    assert (booking["entries"], booking["open_h"], booking["booked_h"]) == (
        [],
        0.0,
        8.75,
    )
