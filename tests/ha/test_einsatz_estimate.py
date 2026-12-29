from ._export import session
from ._helpers import setup
from .test_einsatz_credit import week
from .test_reports import base_from, seed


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
