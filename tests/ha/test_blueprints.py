from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from ._helpers import call, entity_id, setup
from ._store_data import KEY, file_of

BLUEPRINTS = Path(__file__).parents[2] / "blueprints" / "script"


def stored(hass_storage: dict, name: str) -> list[dict]:
    return hass_storage[KEY]["data"][name]


async def run_form(hass, name: str, **fields) -> None:
    if not hass.services.has_service("script", name):
        target = Path(hass.config.path("blueprints/script/arbeitszeit"))
        await hass.async_add_executor_job(target.mkdir, 0o755, True, True)
        await hass.async_add_executor_job(
            shutil.copy, BLUEPRINTS / f"{name}.yaml", target / f"{name}.yaml"
        )
        assert await async_setup_component(
            hass,
            "script",
            {
                "script": {
                    name: {
                        "use_blueprint": {
                            "path": f"arbeitszeit/{name}.yaml",
                            "input": {},
                        }
                    }
                }
            },
        )
        await hass.async_block_till_done()
    if not hass.services.has_service("persistent_notification", "create"):
        hass.data["toasts"] = async_mock_service(
            hass, "persistent_notification", "create"
        )
    await hass.services.async_call("script", name, fields, blocking=True)
    await hass.async_block_till_done()


async def choose(hass, entry, option: str) -> None:
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id(entry, hass, "select", "session"), "option": option},
        blocking=True,
    )


ALL = sorted(BLUEPRINTS.parent.glob("*/*.yaml"))


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.stem)
def test_every_blueprint_is_german_with_labelled_fields_and_inputs(path):
    doc = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)

    assert doc["blueprint"]["domain"] == path.parent.name
    assert doc["blueprint"]["name"].startswith("Arbeitszeit: ")
    assert doc["blueprint"]["description"]
    labelled = [*doc.get("fields", {}).items(), *doc["blueprint"]["input"].items()]
    assert labelled or path.parent.name == "automation"
    for key, item in labelled:
        assert item.get("name"), f"{key} has no label"


def holidays(*dates: str) -> dict:
    by_year: dict = {}
    for i, day in enumerate(dates):
        by_year.setdefault(day[:4], {})[f"Testfeiertag {i}"] = {
            "datum": day,
            "hinweis": "",
        }
    return {"holidays": by_year}


@pytest.mark.parametrize(
    ("cache", "fields", "dates", "toast"),
    [
        (
            ("2027-01-06",),
            {"art": "urlaub", "von": "2027-01-04", "bis": "2027-01-08"},
            ["2027-01-04", "2027-01-05", "2027-01-07", "2027-01-08"],
            "Urlaub: 4 Tage eingetragen (Feiertag 06.01. übersprungen)",
        ),
        (
            (),
            {"art": "krank", "von": "2026-12-08", "bis": "2026-12-08"},
            ["2026-12-08"],
            "Krank: 1 Tag eingetragen",
        ),
        (
            (),
            {"art": "gleittag", "von": "2026-12-11", "bis": "2026-12-14"},
            ["2026-12-11", "2026-12-14"],
            "Gleittag: 2 Tage eingetragen",
        ),
        (
            ("2026-12-24", "2026-12-25"),
            {"art": "urlaub", "von": "2026-12-23", "bis": "2026-12-25"},
            ["2026-12-23"],
            "Urlaub: 1 Tag eingetragen (Feiertage 24.12., 25.12. übersprungen)",
        ),
        (
            ("2026-12-12",),
            {"art": "urlaub", "von": "2026-12-11", "bis": "2026-12-14"},
            ["2026-12-11", "2026-12-14"],
            "Urlaub: 2 Tage eingetragen",
        ),
    ],
)
async def test_absence_form_books_the_working_days_and_says_what_it_skipped(
    hass, hass_storage, freezer, cache, fields, dates, toast
):
    hass_storage[KEY] = file_of(holidays(*cache))
    await setup(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(hass, "abwesenheit_eintragen", notiz="synthetic", **fields)

    rows = stored(hass_storage, "absences")
    assert [a["date"] for a in rows] == dates
    assert {(a["kind"], a["note"]) for a in rows} == {(fields["art"], "synthetic")}
    assert [t.data["message"] for t in toasts] == [toast]


async def test_absence_over_a_session_needs_the_confirmation_checkbox(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-09 12:00")
    async_mock_service(hass, "persistent_notification", "create")
    await call(hass, "add_session", date="2026-12-08", start="08:00:00", end="10:00:00")
    form = {"art": "urlaub", "von": "2026-12-08", "bis": "2026-12-08"}

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, "abwesenheit_eintragen", **form)
    assert err.value.translation_key == "absence_session_conflict"
    assert stored(hass_storage, "absences") == []

    await run_form(hass, "abwesenheit_eintragen", trotzdem=True, **form)
    assert [a["date"] for a in stored(hass_storage, "absences")] == ["2026-12-08"]


@pytest.mark.parametrize(
    ("fields", "kind", "start", "end"),
    [
        ({"beginn": "08:00:00", "ende": "12:00:00"}, "work", "07:00", "11:00"),
        (
            {"beginn": "20:00:00", "ende": "21:30:00", "art": "einsatz"},
            "einsatz",
            "19:00",
            "20:30",
        ),
        (
            {"beginn": "21:30:00", "ende": "00:30:00", "art": "einsatz"},
            "einsatz",
            "20:30",
            "23:30",
        ),
    ],
)
async def test_add_session_form_books_the_local_times(
    hass, hass_storage, freezer, fields, kind, start, end
):
    await setup(hass, freezer, "2026-12-08 14:00")

    await run_form(
        hass, "sitzung_nachtragen", datum="2026-12-07", notiz="synthetic", **fields
    )

    [s] = stored(hass_storage, "sessions")
    assert (s["kind"], s["source"], s["note"]) == (kind, "manual", "synthetic")
    assert s["start"] == f"2026-12-07T{start}:00+00:00"
    assert s["end"] == f"2026-12-07T{end}:00+00:00"


@pytest.mark.parametrize(
    ("form", "fields", "key", "table"),
    [
        (
            "sitzung_nachtragen",
            {"datum": "2026-12-07", "beginn": "11:00:00", "ende": "13:00:00"},
            "session_overlap",
            "sessions",
        ),
        (
            "sitzung_nachtragen",
            {"datum": "2026-12-07", "beginn": "08:00:00", "ende": "08:00:00"},
            "end_before_start",
            "sessions",
        ),
        ("sitzung_korrigieren", {"notiz": "x"}, "no_session_selected", "sessions"),
        (
            "gebuchte_stunden",
            {"datum": "2026-12-07", "stunden": "abc"},
            "invalid_hours",
            "bookings",
        ),
    ],
)
async def test_a_refused_form_names_the_error_and_changes_nothing(
    hass, hass_storage, freezer, form, fields, key, table
):
    await setup(hass, freezer, "2026-12-08 14:00")
    await call(hass, "add_session", date="2026-12-07", start="10:00:00", end="12:00:00")
    before = stored(hass_storage, table)

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, form, **fields)

    assert err.value.translation_key == key
    assert stored(hass_storage, table) == before


async def two_sessions(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-09 14:00")
    for start, end in (("08:00:00", "10:00:00"), ("11:00:00", "12:00:00")):
        await call(
            hass,
            "add_session",
            date="2026-12-09",
            start=start,
            end=end,
            kind="work",
            note="alt",
        )
    return entry


@pytest.mark.parametrize(
    ("picked", "fields", "left", "toast"),
    [
        (
            "08:00–10:00",
            {
                "neuer_beginn": "2026-12-09 08:30:00",
                "neues_ende": "2026-12-09 10:45:00",
                "notiz": "neu",
            },
            [("07:30", "09:45", "neu"), ("10:00", "11:00", "alt")],
            "Geändert: Mi 09.12. 08:30–10:45 (Arbeit)",
        ),
        (
            "08:00–10:00",
            {"neues_ende": "2026-12-09 11:00:00"},
            [("07:00", "10:00", "alt"), ("10:00", "11:00", "alt")],
            "Geändert: Mi 09.12. 08:00–11:00 (Arbeit)",
        ),
        (
            "11:00–12:00",
            {"loeschen": True},
            [("07:00", "09:00", "alt")],
            "Gelöscht: Mi 09.12. 11:00–12:00 (Arbeit)",
        ),
    ],
)
async def test_correct_form_acts_on_the_selected_session_and_names_it(
    hass, hass_storage, freezer, picked, fields, left, toast
):
    entry = await two_sessions(hass, freezer)
    await choose(hass, entry, f"Mi 09.12. {picked} (Arbeit)")
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(hass, "sitzung_korrigieren", **fields)

    rows = sorted(stored(hass_storage, "sessions"), key=lambda s: s["start"])
    assert [(s["start"][11:16], s["end"][11:16], s["note"]) for s in rows] == left
    assert [t.data["message"] for t in toasts] == [toast]


@pytest.mark.parametrize(
    ("form", "fields", "table", "row"),
    [
        (
            "saldo_korrektur",
            {"stunden": "-1:30", "grund": "synthetic"},
            "adjustments",
            {"date": "2026-12-07", "minutes": -90, "reason": "synthetic"},
        ),
        (
            "saldo_korrektur",
            {"stunden": "2,5", "grund": "synthetic", "datum": "2026-12-03"},
            "adjustments",
            {"date": "2026-12-03", "minutes": 150},
        ),
        (
            "gebuchte_stunden",
            {"datum": "2026-12-07", "stunden": "7,25", "notiz": "synthetic"},
            "bookings",
            {"date": "2026-12-07", "minutes": 435, "note": "synthetic"},
        ),
        (
            "gebuchte_stunden",
            {"datum": "2026-12-07", "stunden": "7:15"},
            "bookings",
            {"minutes": 435},
        ),
    ],
)
async def test_hours_forms_store_signed_minutes(
    hass, hass_storage, freezer, form, fields, table, row
):
    await setup(hass, freezer, "2026-12-07 14:00")

    await run_form(hass, form, **fields)

    [stored_row] = stored(hass_storage, table)
    assert {k: stored_row[k] for k in row} == row


async def _selected_einsatz(hass, freezer):
    entry = await setup(hass, freezer, "2026-12-08 10:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="21:30:00",
        end="23:00:00",
        kind="einsatz",
        note="",
    )
    await choose(hass, entry, "Mo 07.12. 21:30–23:00 (Einsatz)")
    return entry


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        (
            [{"angerechnet_am": "folgetag", "arbeitgeber_stunden": "0:45"}],
            (True, False, 45),
        ),
        ([{"angerechnet_am": "starttag", "anrechnung": "nein"}], (False, True, None)),
        (
            [
                {
                    "angerechnet_am": "folgetag",
                    "anrechnung": "nein",
                    "arbeitgeber_stunden": "0:45",
                },
                {"arbeitgeber_stunden": "1:00"},
            ],
            (True, True, 60),
        ),
        (
            [
                {"anrechnung": "nein", "arbeitgeber_stunden": "0:45"},
                {"anrechnung": "ja", "arbeitgeber_entfernen": True},
            ],
            (None, False, None),
        ),
    ],
)
async def test_einsatz_form_changes_only_what_it_is_given(
    hass, hass_storage, freezer, steps, expected
):
    await _selected_einsatz(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    for fields in steps:
        await run_form(hass, "einsatz_bearbeiten", **fields)

    [s] = stored(hass_storage, "sessions")
    got = (s.get("credit_next_day"), s["no_credit"], s.get("employer_credit_minutes"))
    assert got == expected
    assert {t.data["message"] for t in toasts} == {
        "Einsatz geändert: Mo 07.12. 21:30–23:00 (Einsatz)"
    }


async def test_einsatz_form_refuses_a_work_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-08 10:00")
    await call(hass, "add_session", date="2026-12-07", start="08:00:00", end="10:00:00")
    await choose(hass, entry, "Mo 07.12. 08:00–10:00 (Arbeit)")

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, "einsatz_bearbeiten", anrechnung="nein")

    assert err.value.translation_key == "not_einsatz"
