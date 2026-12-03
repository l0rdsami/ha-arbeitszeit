"""PR 7: the form blueprints (PLAN §7c): each runs the right service with its fields.

The blueprint files of the repo are copied into a test HA, instantiated as scripts
and run like the dashboard button does. The integration itself is real; only the
notification service is replaced (a boundary), so the toast text can be read.

Dec 2026: Mo 7 .. Fr 11, Sa 12, So 13, Mo 14. Jan 2027: Mo 4 .. Fr 8, Mi 6 = holiday.
"""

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
NAMES = [
    "abwesenheit_eintragen",
    "sitzung_nachtragen",
    "sitzung_korrigieren",
    "saldo_korrektur",
    "gebuchte_stunden",
    "einsatz_bearbeiten",
]
HOLIDAY_CACHE = {
    "holidays": {
        "2027": {"Heilige Drei Könige": {"datum": "2027-01-06", "hinweis": ""}}
    }
}


def stored(hass_storage: dict, name: str) -> list[dict]:
    return hass_storage[KEY]["data"][name]


async def run_form(hass, name: str, **fields) -> None:
    """Instantiate the blueprint as a script (once per test) and press 'run'."""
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


@pytest.mark.parametrize("name", NAMES)
def test_every_blueprint_is_a_german_script_blueprint_with_labelled_fields(name):
    doc = yaml.load(
        (BLUEPRINTS / f"{name}.yaml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )

    assert doc["blueprint"]["domain"] == "script"
    assert doc["blueprint"]["name"].startswith("Arbeitszeit: ")
    fields = doc["fields"]
    assert fields, "a form without fields"
    for key, field in fields.items():
        assert field.get("name"), f"{key} has no label"


# -- Abwesenheit eintragen -------------------------------------------------


async def test_absence_form_books_the_range_and_toasts_what_was_skipped(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(HOLIDAY_CACHE)
    await setup(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(
        hass,
        "abwesenheit_eintragen",
        art="urlaub",
        von="2027-01-04",
        bis="2027-01-08",
        notiz="synthetic",
    )

    rows = stored(hass_storage, "absences")
    assert [a["date"] for a in rows] == [
        "2027-01-04",
        "2027-01-05",
        "2027-01-07",
        "2027-01-08",
    ]
    assert {(a["kind"], a["note"]) for a in rows} == {("urlaub", "synthetic")}
    [toast] = toasts
    assert (
        toast.data["message"]
        == "Urlaub: 4 Tage eingetragen (Feiertag 06.01. übersprungen)"
    )


async def test_absence_form_toast_for_a_single_day_without_skips(
    hass, hass_storage, freezer
):
    await setup(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(
        hass, "abwesenheit_eintragen", art="krank", von="2026-12-08", bis="2026-12-08"
    )

    assert [t.data["message"] for t in toasts] == ["Krank: 1 Tag eingetragen"]


async def test_absence_form_over_a_weekend_does_not_mention_the_weekend(
    hass, hass_storage, freezer
):
    await setup(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    # Fri 11 Dec - Mon 14 Dec: Fri and Mon booked, Sat/Sun are no working days
    await run_form(
        hass,
        "abwesenheit_eintragen",
        art="gleittag",
        von="2026-12-11",
        bis="2026-12-14",
    )

    assert [(a["date"], a["kind"]) for a in stored(hass_storage, "absences")] == [
        ("2026-12-11", "gleittag"),
        ("2026-12-14", "gleittag"),
    ]
    assert [t.data["message"] for t in toasts] == ["Gleittag: 2 Tage eingetragen"]


async def test_absence_over_a_session_needs_the_confirmation_checkbox(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-09 12:00")
    async_mock_service(hass, "persistent_notification", "create")
    await call(
        hass,
        "add_session",
        date="2026-12-08",
        start="08:00:00",
        end="10:00:00",
        kind="work",
    )

    with pytest.raises(ServiceValidationError) as err:
        await run_form(
            hass,
            "abwesenheit_eintragen",
            art="urlaub",
            von="2026-12-08",
            bis="2026-12-08",
        )
    assert err.value.translation_key == "absence_session_conflict"
    assert stored(hass_storage, "absences") == []

    await run_form(
        hass,
        "abwesenheit_eintragen",
        art="urlaub",
        von="2026-12-08",
        bis="2026-12-08",
        trotzdem=True,
    )
    assert [a["date"] for a in stored(hass_storage, "absences")] == ["2026-12-08"]


# -- Sitzung nachtragen ----------------------------------------------------


async def test_add_session_form_defaults_to_work(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")

    await run_form(
        hass,
        "sitzung_nachtragen",
        datum="2026-12-07",
        beginn="08:00:00",
        ende="12:00:00",
        notiz="synthetic",
    )

    [s] = stored(hass_storage, "sessions")
    assert (s["kind"], s["source"], s["note"]) == ("work", "manual", "synthetic")
    assert s["start"] == "2026-12-07T07:00:00+00:00"
    assert s["end"] == "2026-12-07T11:00:00+00:00"


async def test_add_session_form_can_add_an_einsatz(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-08 14:00")

    await run_form(
        hass,
        "sitzung_nachtragen",
        datum="2026-12-07",
        beginn="20:00:00",
        ende="21:30:00",
        art="einsatz",
    )

    [s] = stored(hass_storage, "sessions")
    assert s["kind"] == "einsatz"
    assert s["start"] == "2026-12-07T19:00:00+00:00"
    assert s["end"] == "2026-12-07T20:30:00+00:00"


async def test_add_session_form_shows_the_overlap_error(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")
    await run_form(
        hass,
        "sitzung_nachtragen",
        datum="2026-12-07",
        beginn="08:00:00",
        ende="12:00:00",
    )

    with pytest.raises(ServiceValidationError) as err:
        await run_form(
            hass,
            "sitzung_nachtragen",
            datum="2026-12-07",
            beginn="11:00:00",
            ende="13:00:00",
        )

    assert err.value.translation_key == "session_overlap"
    assert len(stored(hass_storage, "sessions")) == 1


# -- Sitzung korrigieren ---------------------------------------------------


async def test_correct_form_changes_the_selected_sessions_times_and_note(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-09 14:00")
    for start, end in (("08:00:00", "10:00:00"), ("11:00:00", "12:00:00")):
        await call(
            hass,
            "add_session",
            date="2026-12-09",
            start=start,
            end=end,
            kind="work",
            note="",
        )
    await choose(hass, entry, "Mi 09.12. 08:00–10:00 (Arbeit)")

    await run_form(
        hass,
        "sitzung_korrigieren",
        neuer_beginn="2026-12-09 08:30:00",
        neues_ende="2026-12-09 10:45:00",
        notiz="korrigiert",
    )

    by_note = {s["note"]: s for s in stored(hass_storage, "sessions")}
    assert by_note["korrigiert"]["start"] == "2026-12-09T07:30:00+00:00"
    assert by_note["korrigiert"]["end"] == "2026-12-09T09:45:00+00:00"
    assert by_note[""]["start"] == "2026-12-09T10:00:00+00:00"  # the other: untouched


async def test_correct_form_with_only_the_end_keeps_the_start(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-09 14:00")
    await call(
        hass,
        "add_session",
        date="2026-12-09",
        start="08:00:00",
        end="10:00:00",
        kind="work",
        note="alt",
    )
    await choose(hass, entry, "Mi 09.12. 08:00–10:00 (Arbeit)")

    await run_form(hass, "sitzung_korrigieren", neues_ende="2026-12-09 11:00:00")

    [s] = stored(hass_storage, "sessions")
    assert s["start"] == "2026-12-09T07:00:00+00:00"
    assert s["end"] == "2026-12-09T10:00:00+00:00"
    assert s["note"] == "alt"


async def test_correct_form_with_the_delete_checkbox_deletes_the_selected_session(
    hass, hass_storage, freezer
):
    entry = await setup(hass, freezer, "2026-12-09 14:00")
    for start, end in (("08:00:00", "10:00:00"), ("11:00:00", "12:00:00")):
        await call(
            hass,
            "add_session",
            date="2026-12-09",
            start=start,
            end=end,
            kind="work",
            note="",
        )
    await choose(hass, entry, "Mi 09.12. 11:00–12:00 (Arbeit)")

    await run_form(hass, "sitzung_korrigieren", loeschen=True)

    [s] = stored(hass_storage, "sessions")
    assert s["start"] == "2026-12-09T07:00:00+00:00"


async def test_correct_form_without_a_selection_shows_the_error(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-09 14:00")

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, "sitzung_korrigieren", notiz="x")

    assert err.value.translation_key == "no_session_selected"


# -- Saldo-Korrektur, Gebuchte Stunden -------------------------------------


async def test_balance_form_books_signed_hours_with_reason(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")

    await run_form(hass, "saldo_korrektur", stunden="-1:30", grund="synthetic")

    [adj] = stored(hass_storage, "adjustments")
    assert (adj["date"], adj["minutes"], adj["reason"]) == (
        "2026-12-07",
        -90,
        "synthetic",
    )


async def test_balance_form_with_a_date(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")

    await run_form(
        hass, "saldo_korrektur", stunden="2,5", grund="synthetic", datum="2026-12-03"
    )

    [adj] = stored(hass_storage, "adjustments")
    assert (adj["date"], adj["minutes"]) == ("2026-12-03", 150)


async def test_booked_hours_form_stores_the_booking(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")

    await run_form(
        hass, "gebuchte_stunden", datum="2026-12-07", stunden="7,25", notiz="synthetic"
    )

    [b] = stored(hass_storage, "bookings")
    assert (b["date"], b["minutes"], b["note"]) == ("2026-12-07", 435, "synthetic")


async def test_booked_hours_form_shows_the_parse_error(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, "gebuchte_stunden", datum="2026-12-07", stunden="abc")

    assert err.value.translation_key == "invalid_hours"
    assert stored(hass_storage, "bookings") == []


# -- Einsatz bearbeiten ----------------------------------------------------


async def _selected_einsatz(hass, freezer):
    """Mon 7 Dec 21:30-23:00 crosses 22:00, so a credit day can be picked."""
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


async def test_einsatz_form_picks_next_day_and_employer_credit(
    hass, hass_storage, freezer
):
    await _selected_einsatz(hass, freezer)

    await run_form(
        hass,
        "einsatz_bearbeiten",
        angerechnet_am="folgetag",
        arbeitgeber_stunden="0:45",
    )

    [s] = stored(hass_storage, "sessions")
    assert s["credit_next_day"] is True
    assert s["employer_credit_minutes"] == 45
    assert s["no_credit"] is False


async def test_einsatz_form_start_day_and_no_credit(hass, hass_storage, freezer):
    await _selected_einsatz(hass, freezer)

    await run_form(
        hass, "einsatz_bearbeiten", angerechnet_am="starttag", anrechnung="nein"
    )

    [s] = stored(hass_storage, "sessions")
    assert s["credit_next_day"] is False
    assert s["no_credit"] is True


async def test_einsatz_form_leaves_untouched_what_is_left_at_unchanged(
    hass, hass_storage, freezer
):
    await _selected_einsatz(hass, freezer)
    await run_form(
        hass,
        "einsatz_bearbeiten",
        angerechnet_am="folgetag",
        anrechnung="nein",
        arbeitgeber_stunden="0:45",
    )

    # only the employer's hours change now; credit day and "nicht anrechnen" stay
    await run_form(hass, "einsatz_bearbeiten", arbeitgeber_stunden="1:00")

    [s] = stored(hass_storage, "sessions")
    assert (s["credit_next_day"], s["no_credit"], s["employer_credit_minutes"]) == (
        True,
        True,
        60,
    )


async def test_einsatz_form_can_credit_again_and_remove_the_employer_credit(
    hass, hass_storage, freezer
):
    await _selected_einsatz(hass, freezer)
    await run_form(
        hass, "einsatz_bearbeiten", anrechnung="nein", arbeitgeber_stunden="0:45"
    )

    await run_form(
        hass,
        "einsatz_bearbeiten",
        anrechnung="ja",
        arbeitgeber_entfernen=True,
    )

    [s] = stored(hass_storage, "sessions")
    assert s["no_credit"] is False
    assert s["employer_credit_minutes"] is None


async def test_einsatz_form_refuses_a_work_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-08 10:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="10:00:00",
        kind="work",
        note="",
    )
    await choose(hass, entry, "Mo 07.12. 08:00–10:00 (Arbeit)")

    with pytest.raises(ServiceValidationError) as err:
        await run_form(hass, "einsatz_bearbeiten", anrechnung="nein")

    assert err.value.translation_key == "not_einsatz"


async def test_absence_form_names_every_skipped_holiday(hass, hass_storage, freezer):
    hass_storage[KEY] = file_of(
        {
            "holidays": {
                "2026": {
                    "Testfeiertag A": {"datum": "2026-12-24", "hinweis": ""},
                    "Testfeiertag B": {"datum": "2026-12-25", "hinweis": ""},
                }
            }
        }
    )
    await setup(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    # Wed 23 .. Fri 25 Dec: only the Wednesday is bookable
    await run_form(
        hass, "abwesenheit_eintragen", art="urlaub", von="2026-12-23", bis="2026-12-25"
    )

    assert [t.data["message"] for t in toasts] == [
        "Urlaub: 1 Tag eingetragen (Feiertage 24.12., 25.12. übersprungen)"
    ]


async def test_absence_form_does_not_mention_a_holiday_on_a_weekend(
    hass, hass_storage, freezer
):
    hass_storage[KEY] = file_of(
        {"holidays": {"2026": {"Testfeiertag": {"datum": "2026-12-12", "hinweis": ""}}}}
    )
    await setup(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(
        hass, "abwesenheit_eintragen", art="urlaub", von="2026-12-11", bis="2026-12-14"
    )

    assert [t.data["message"] for t in toasts] == ["Urlaub: 2 Tage eingetragen"]


# -- review follow-ups -----------------------------------------------------


async def test_add_session_form_past_midnight_ends_the_next_day(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-08 10:00")

    await run_form(
        hass,
        "sitzung_nachtragen",
        datum="2026-12-07",
        beginn="21:30:00",
        ende="00:30:00",
        art="einsatz",
    )

    [s] = stored(hass_storage, "sessions")
    assert s["kind"] == "einsatz"
    assert s["start"] == "2026-12-07T20:30:00+00:00"
    assert s["end"] == "2026-12-07T23:30:00+00:00"  # 00:30 on Tue 8 Dec, Berlin


async def test_add_session_form_with_end_equal_to_start_is_still_refused(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, "2026-12-08 10:00")

    with pytest.raises(ServiceValidationError) as err:
        await run_form(
            hass,
            "sitzung_nachtragen",
            datum="2026-12-07",
            beginn="08:00:00",
            ende="08:00:00",
        )

    assert err.value.translation_key == "end_before_start"
    assert stored(hass_storage, "sessions") == []


def test_add_session_form_explains_the_next_day_rule():
    doc = yaml.load(
        (BLUEPRINTS / "sitzung_nachtragen.yaml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert "nächsten Tag" in doc["fields"]["ende"]["description"]


def test_einsatz_form_says_nothing_is_credited_until_a_day_is_chosen():
    doc = yaml.load(
        (BLUEPRINTS / "einsatz_bearbeiten.yaml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    assert (
        "Solange kein Tag gewählt ist, wird nichts angerechnet."
        in doc["fields"]["angerechnet_am"]["description"]
    )


async def test_booked_hours_form_takes_hours_and_minutes(hass, hass_storage, freezer):
    await setup(hass, freezer, "2026-12-07 14:00")

    await run_form(hass, "gebuchte_stunden", datum="2026-12-07", stunden="7:15")

    [b] = stored(hass_storage, "bookings")
    assert b["minutes"] == 435


async def test_correct_form_names_the_changed_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-09 14:00")
    await call(
        hass,
        "add_session",
        date="2026-12-09",
        start="08:00:00",
        end="10:00:00",
        kind="work",
        note="",
    )
    await choose(hass, entry, "Mi 09.12. 08:00–10:00 (Arbeit)")
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(hass, "sitzung_korrigieren", neues_ende="2026-12-09 10:45:00")

    assert [t.data["message"] for t in toasts] == [
        "Geändert: Mi 09.12. 08:00–10:45 (Arbeit)"
    ]


async def test_correct_form_names_the_deleted_session(hass, hass_storage, freezer):
    entry = await setup(hass, freezer, "2026-12-15 14:00")
    await call(
        hass,
        "add_session",
        date="2026-12-15",
        start="08:00:00",
        end="10:00:00",
        kind="work",
        note="",
    )
    await choose(hass, entry, "Di 15.12. 08:00–10:00 (Arbeit)")
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(hass, "sitzung_korrigieren", loeschen=True)

    assert stored(hass_storage, "sessions") == []
    assert [t.data["message"] for t in toasts] == [
        "Gelöscht: Di 15.12. 08:00–10:00 (Arbeit)"
    ]


async def test_einsatz_form_names_the_changed_call(hass, hass_storage, freezer):
    await _selected_einsatz(hass, freezer)
    toasts = async_mock_service(hass, "persistent_notification", "create")

    await run_form(hass, "einsatz_bearbeiten", anrechnung="nein")

    assert [t.data["message"] for t in toasts] == [
        "Einsatz geändert: Mo 07.12. 21:30–23:00 (Einsatz)"
    ]
