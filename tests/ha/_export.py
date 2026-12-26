from pathlib import Path

from homeassistant.setup import async_setup_component

from ._helpers import call, setup
from ._store_data import KEY, file_of

NOW = "2026-12-11 13:00"
HEADER = [
    "Datum",
    "Wochentag",
    "Art",
    "Beginn",
    "Ende",
    "Pausen",
    "Soll",
    "Gearbeitet",
    "Büro",
    "Einsatz angerechnet",
    "Ist",
    "Differenz",
    "Korrektur",
    "Saldo",
    "Gebucht",
    "Abweichung",
]


def session(sid, kind, start, end, **more) -> dict:
    return {
        "id": sid,
        "kind": kind,
        "start": start,
        "end": end,
        "source": "manual",
        "note": "private note",
        "breaks": [],
        "confirmed": True,
        "no_credit": False,
        "employer_credit_minutes": None,
        "credit_next_day": None,
        **more,
    }


def absence(day, kind) -> dict:
    return {
        "id": f"a-{day}",
        "date": day,
        "kind": kind,
        "source": "manual",
        "note": "private note",
    }


def month_data() -> dict:
    return {
        "sessions": [
            session(
                "s1",
                "work",
                "2026-12-03T07:00:00+00:00",
                "2026-12-03T15:30:00+00:00",
                breaks=[
                    {
                        "id": "b1",
                        "start": "2026-12-03T11:00:00+00:00",
                        "end": "2026-12-03T11:30:00+00:00",
                        "status": "deducted",
                    },
                    {
                        "id": "b2",
                        "start": "2026-12-03T09:00:00+00:00",
                        "end": "2026-12-03T09:20:00+00:00",
                        "status": "kept",
                    },
                ],
            ),
            session(
                "s2", "work", "2026-12-07T08:00:00+00:00", "2026-12-07T10:00:00+00:00"
            ),
            session(
                "s3", "work", "2026-12-08T07:00:00+00:00", "2026-12-08T11:00:00+00:00"
            ),
            session(
                "s4",
                "einsatz",
                "2026-12-08T19:00:00+00:00",
                "2026-12-08T20:30:00+00:00",
            ),
            session(
                "s5", "work", "2026-12-11T07:00:00+00:00", "2026-12-11T11:00:00+00:00"
            ),
        ],
        "absences": [
            absence("2026-12-04", "gleittag"),
            absence("2026-12-07", "buerotag"),
            absence("2026-12-10", "urlaub"),
        ],
        "adjustments": [
            {"id": "j1", "date": "2026-12-10", "minutes": 120, "reason": "secret"}
        ],
        "bookings": [
            {"date": "2026-12-03", "minutes": 480, "note": "n"},
            {"date": "2026-12-07", "minutes": 120, "note": "n"},
            {"date": "2026-12-08", "minutes": 300, "note": "n"},
        ],
        "balance_base": {"start_date": "2026-12-03", "start_minutes": 60},
        "holidays": {"2026": {"Testtag": {"datum": "2026-12-09", "hinweis": ""}}},
        "holidays_fetched_at": "2026-12-10T03:00:00+00:00",
    }


MONTH_ROWS = [
    line.split(";")
    for line in (
        "03.12.2026;Do;;08:00;16:30;0,50;7,00;8,00;;0,00;8,00;1,00;;2,00;8,00;0,00",
        "04.12.2026;Fr;Gleittag;;;;7,00;0,00;;0,00;0,00;-7,00;;-5,00;;",
        "05.12.2026;Sa;;;;;0,00;0,00;;0,00;0,00;0,00;;-5,00;;",
        "06.12.2026;So;;;;;0,00;0,00;;0,00;0,00;0,00;;-5,00;;",
        "07.12.2026;Mo;Bürotag;09:00;11:00;0,00;0,00;2,00;;0,00;2,00;;;-5,00;2,00;0,00",
        "08.12.2026;Di;;08:00;12:00;0,00;7,00;4,00;;1,50;5,50;-1,50;;-6,50;5,00;-0,50",
        "09.12.2026;Mi;Feiertag;;;;0,00;0,00;;0,00;0,00;0,00;;-6,50;;",
        "10.12.2026;Do;Urlaub;;;;0,00;0,00;;0,00;0,00;0,00;2,00;-4,50;;",
        "11.12.2026;Fr;;08:00;12:00;0,00;7,00;4,00;;0,00;4,00;-3,00;;-7,50;;",
    )
]


async def month(hass, hass_storage, freezer, now: str = NOW, **extra) -> None:
    hass_storage[KEY] = file_of({**month_data(), **extra})
    await setup(hass, freezer, now)


def parsed(path: str | Path) -> list[list[str]]:
    raw = Path(path).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    return [line.split(";") for line in raw.decode("utf-8-sig").splitlines()]


async def export(hass, period: str, **more) -> dict:
    return await call(hass, "export", period=period, **more)


async def http_up(hass) -> None:
    assert await async_setup_component(hass, "http", {})


async def admin_token(hass) -> str:
    user = await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
    refresh = await hass.auth.async_create_refresh_token(
        user, "https://example.com/app"
    )
    return hass.auth.async_create_access_token(refresh)
