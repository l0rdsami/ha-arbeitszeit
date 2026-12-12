"""PR 19: vacation mails become absences (IMPLEMENTATION §5.8).

Dec 2026: Fr 4, Sa 5, So 6, Mo 7, Di 8, Mi 9, Do 10. The invite 4.-9. (DTEND the
10th, exclusive) books Fr 4 and Mo 7 - Mi 9: the weekend is skipped like in
`add_absence`. Only the IMAP service and the persistent notification are replaced
(boundaries); the integration is real.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pytest
from homeassistant.core import SupportsResponse
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from ._helpers import call, setup
from ._mail import encoded, invite
from ._store_data import KEY, file_of

BLUEPRINTS = Path(__file__).parents[2] / "blueprints" / "automation"
FULL = ["2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09"]


def absences(hass_storage: dict) -> list[dict]:
    return hass_storage[KEY]["data"]["absences"]


def days(hass_storage: dict) -> list[str]:
    return sorted(a["date"] for a in absences(hass_storage))


async def send(hass, text: str, *, wrap: bool = True) -> dict:
    return await call(
        hass, "import_absence_mail", calendar=encoded(text) if wrap else text
    )


@pytest.fixture
def toasts(hass):
    return {
        "create": async_mock_service(hass, "persistent_notification", "create"),
        "dismiss": async_mock_service(hass, "persistent_notification", "dismiss"),
    }


async def test_a_request_books_the_vacation_days(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer)

    result = await send(hass, invite())

    assert result["result"] == "imported"
    assert result["created"] == 4
    assert days(hass_storage) == FULL
    assert {a["kind"] for a in absences(hass_storage)} == {"urlaub"}
    assert toasts["create"] == []


async def test_plain_text_calendar_is_accepted_too(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer)

    await send(hass, invite(), wrap=False)

    assert days(hass_storage) == FULL


async def test_a_higher_sequence_replaces_the_days_of_that_uid(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await send(hass, invite())

    result = await send(
        hass,
        invite(
            sequence=1,
            start="DTSTART;VALUE=DATE:20261207",
            end="DTEND;VALUE=DATE:20261209",
        ),
    )

    assert result["result"] == "imported"
    assert days(hass_storage) == ["2026-12-07", "2026-12-08"]


async def test_the_uid_and_sequence_survive_a_reload(
    hass, hass_storage, freezer, toasts
):
    entry = await setup(hass, freezer)
    await send(hass, invite(sequence=2))
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    stale = await send(hass, invite(sequence=2, end="DTEND;VALUE=DATE:20261208"))
    newer = await send(hass, invite(sequence=3, end="DTEND;VALUE=DATE:20261208"))

    assert stale["result"] == "ignored"
    assert newer["result"] == "imported"
    assert days(hass_storage) == ["2026-12-04", "2026-12-07"]


async def test_a_cancel_removes_the_days(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer)
    await send(hass, invite())

    result = await send(hass, invite(method="CANCEL", sequence=1))

    assert result["result"] == "removed"
    assert absences(hass_storage) == []


async def test_a_same_sequence_cancel_removes_and_the_old_request_stays_out(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await send(hass, invite(sequence=1))

    cancelled = await send(hass, invite(method="CANCEL", sequence=1))
    again = await send(hass, invite(sequence=1))

    assert cancelled["result"] == "removed"
    assert again["result"] == "ignored"
    assert absences(hass_storage) == []


async def test_a_cancel_before_its_request_keeps_the_vacation_out(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)

    first = await send(hass, invite(method="CANCEL", sequence=2))
    equal = await send(hass, invite(sequence=2))
    lower = await send(hass, invite(sequence=1))
    absences_before = absences(hass_storage)
    higher = await send(hass, invite(sequence=3))

    assert first["result"] == "ignored"
    assert (equal["result"], lower["result"]) == ("ignored", "ignored")
    assert absences_before == []
    assert higher["result"] == "imported"
    assert days(hass_storage) == FULL


async def test_a_cancel_keeps_other_absences(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-10",
        end_date="2026-12-10",
        kind="krank",
    )
    await send(hass, invite())

    await send(hass, invite(method="CANCEL", sequence=1))

    assert days(hass_storage) == ["2026-12-10"]


async def test_a_lower_sequence_changes_nothing(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer)
    await send(hass, invite(sequence=3))

    result = await send(
        hass, invite(sequence=2, end="DTEND;VALUE=DATE:20261208", summary="Urlaub")
    )

    assert result["result"] == "ignored"
    assert days(hass_storage) == FULL


async def test_a_late_request_after_a_cancel_does_not_bring_the_days_back(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await send(hass, invite(sequence=1))
    await send(hass, invite(method="CANCEL", sequence=2))

    stale = await send(hass, invite(sequence=1))
    again = await send(hass, invite(sequence=3))

    assert stale["result"] == "ignored"
    assert again["result"] == "imported"
    assert days(hass_storage) == FULL


async def test_a_cancel_of_an_unknown_invite_changes_nothing(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)

    result = await send(hass, invite(method="CANCEL", sequence=1))

    assert result["result"] == "ignored"
    assert absences(hass_storage) == []
    assert toasts["create"] == []


@pytest.mark.parametrize(
    "text",
    [
        "no calendar here",
        "BEGIN:VCALENDAR\r\nMETHOD:REQUEST\r\nEND:VCALENDAR\r\n",
        invite(method="REPLY"),
        invite(end="DTEND;VALUE=DATE:20261204"),
    ],
)
async def test_a_malformed_mail_notifies_and_stores_nothing(
    hass, hass_storage, freezer, toasts, text
):
    await setup(hass, freezer)

    result = await send(hass, text)

    assert result["result"] == "invalid"
    assert absences(hass_storage) == []
    assert len(toasts["create"]) == 1


async def test_an_unknown_kind_asks_and_stores_nothing(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)

    result = await send(hass, invite(summary="Dienstreise"))

    assert result["result"] == "asked"
    assert absences(hass_storage) == []
    (notice,) = toasts["create"]
    assert "Dienstreise" in notice.data["message"]
    assert "add_absence" in notice.data["message"]


async def test_a_timed_event_asks_and_stores_nothing(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    timed = invite(
        start="DTSTART;TZID=W. Europe Standard Time:20261204T080000",
        end="DTEND;TZID=W. Europe Standard Time:20261204T170000",
    )

    result = await send(hass, timed)

    assert result["result"] == "asked"
    assert absences(hass_storage) == []
    assert len(toasts["create"]) == 1


async def test_the_notification_follows_the_language(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer, language="de")

    await send(hass, invite(summary="Dienstreise"))

    (notice,) = toasts["create"]
    assert "Art der Abwesenheit" in notice.data["message"]


async def test_a_later_good_mail_clears_the_question(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await send(hass, invite(summary="Dienstreise"))
    (asked,) = toasts["create"]

    await send(hass, invite(sequence=1))

    assert [c.data["notification_id"] for c in toasts["dismiss"]] == [
        asked.data["notification_id"]
    ]
    assert days(hass_storage) == FULL


async def test_a_clash_with_another_absence_stores_nothing_and_says_so(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await call(
        hass,
        "add_absence",
        start_date="2026-12-08",
        end_date="2026-12-08",
        kind="krank",
    )

    result = await send(hass, invite())

    assert result["result"] == "conflict"
    assert days(hass_storage) == ["2026-12-08"]
    assert len(toasts["create"]) == 1


async def test_a_clash_with_a_work_day_stores_nothing_and_says_so(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer, "2026-12-07 16:00")
    await call(
        hass,
        "add_session",
        date="2026-12-07",
        start="08:00:00",
        end="10:00:00",
        kind="work",
    )

    result = await send(hass, invite())

    assert result["result"] == "conflict"
    assert absences(hass_storage) == []
    assert len(toasts["create"]) == 1


async def test_a_holiday_inside_the_range_is_not_booked(
    hass, hass_storage, freezer, toasts
):
    hass_storage[KEY] = file_of(
        {
            "holidays": {
                "2027": {"Heilige Drei Könige": {"datum": "2027-01-06", "hinweis": ""}}
            }
        }
    )
    await setup(hass, freezer)

    result = await send(
        hass,
        invite(start="DTSTART;VALUE=DATE:20270104", end="DTEND;VALUE=DATE:20270109"),
    )

    assert result["created"] == 4
    assert days(hass_storage) == [
        "2027-01-04",
        "2027-01-05",
        "2027-01-07",
        "2027-01-08",
    ]


async def test_an_update_with_no_bookable_day_says_so(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await send(hass, invite())

    result = await send(
        hass,
        invite(
            sequence=1,
            start="DTSTART;VALUE=DATE:20261205",
            end="DTEND;VALUE=DATE:20261207",  # Sa 5, So 6
        ),
    )

    assert result["result"] == "imported"
    assert result["created"] == 0
    (notice,) = toasts["create"]
    assert "removed" in notice.data["message"]


async def test_a_first_import_with_no_bookable_day_does_not_claim_a_removal(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)

    await send(
        hass,
        invite(
            start="DTSTART;VALUE=DATE:20261205",
            end="DTEND;VALUE=DATE:20261207",  # Sa 5, So 6
        ),
    )

    (notice,) = toasts["create"]
    assert "removed" not in notice.data["message"]


async def test_a_clashing_update_keeps_the_earlier_import(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    await send(hass, invite(end="DTEND;VALUE=DATE:20261208"))  # 4 and 7
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="krank",
    )

    result = await send(hass, invite(sequence=1))  # now 4. - 9.

    assert result["result"] == "conflict"
    assert days(hass_storage) == ["2026-12-04", "2026-12-07", "2026-12-09"]


async def test_no_attendee_data_is_stored_or_logged(
    hass, hass_storage, freezer, toasts, caplog
):
    caplog.set_level(logging.DEBUG)
    await setup(hass, freezer)
    people = (
        "ORGANIZER;CN=Synthetic Boss:mailto:boss@example.invalid\r\n"
        "ATTENDEE;CN=Synthetic Person:mailto:person@example.invalid"
    )

    await send(hass, invite(extra=people))
    await send(hass, invite(sequence=1, summary="Dienstreise", extra=people))
    await send(hass, invite(sequence=2, method="REPLY", extra=people))
    await send(hass, invite(sequence=3, method="CANCEL", extra=people))
    await send(hass, invite(sequence=4, method="REPLY", extra=people), wrap=False)
    await send(
        hass, invite(sequence=5, summary="Dienstreise", extra=people), wrap=False
    )
    await hass.async_block_till_done()

    everything = (
        repr(hass_storage[KEY]) + caplog.text + repr([c.data for c in toasts["create"]])
    )
    for secret in ("Synthetic", "boss@", "person@"):
        assert secret not in everything


# -- the automation blueprint ------------------------------------------------


async def install_automation(hass, text: str | None = None):
    target = Path(hass.config.path("blueprints/automation/arbeitszeit"))
    await hass.async_add_executor_job(target.mkdir, 0o755, True, True)
    await hass.async_add_executor_job(
        shutil.copy,
        BLUEPRINTS / "urlaub_mail_importieren.yaml",
        target / "urlaub_mail_importieren.yaml",
    )
    fetch = async_mock_service(
        hass,
        "imap",
        "fetch_part",
        response={
            "part_data": encoded(text or invite()),
            "content_type": "text/calendar",
        },
        supports_response=SupportsResponse.OPTIONAL,
    )
    seen = async_mock_service(hass, "imap", "seen")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "arbeitszeit/urlaub_mail_importieren.yaml",
                    "input": {"mailbox": "imap-entry-1"},
                }
            }
        },
    )
    await hass.async_block_till_done()
    return fetch, seen


def as_text(data: dict) -> dict:
    """The IMAP services take `cv.string`: a template's 7 and 7 as text are the same."""
    return {key: str(value) for key, value in data.items()}


def mail_event(entry_id: str = "imap-entry-1") -> dict:
    return {
        "entry_id": entry_id,
        "uid": "7",
        "subject": "WG: Urlaub",
        "sender": "someone@example.invalid",
        "parts": {
            "0": {"content_type": "text/plain"},
            "1": {"content_type": "text/calendar"},
        },
    }


async def test_the_blueprint_imports_the_invite_and_marks_the_mail_seen(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    fetch, seen = await install_automation(hass)

    hass.bus.async_fire("imap_content", mail_event())
    await hass.async_block_till_done()

    assert [as_text(c.data) for c in fetch] == [
        {"entry": "imap-entry-1", "uid": "7", "part": "1"}
    ]
    assert days(hass_storage) == FULL
    assert [as_text(c.data) for c in seen] == [{"entry": "imap-entry-1", "uid": "7"}]


async def test_the_blueprint_leaves_a_mail_unseen_that_needs_the_person(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    _fetch, seen = await install_automation(hass, invite(summary="Dienstreise"))
    hass.bus.async_fire("imap_content", mail_event())
    await hass.async_block_till_done()

    assert absences(hass_storage) == []
    assert len(toasts["create"]) == 1
    assert seen == []


async def test_the_blueprint_ignores_other_mailboxes_and_mails_without_a_calendar(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer)
    fetch, seen = await install_automation(hass)

    hass.bus.async_fire("imap_content", mail_event("other-entry"))
    plain = mail_event()
    plain["parts"] = {"0": {"content_type": "text/plain"}}
    hass.bus.async_fire("imap_content", plain)
    await hass.async_block_till_done()

    assert fetch == []
    assert seen == []
    assert absences(hass_storage) == []
