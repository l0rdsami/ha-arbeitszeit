import logging
import quopri
import shutil
from pathlib import Path

import pytest
from homeassistant.core import SupportsResponse
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from .._mail import encoded, invite
from ._helpers import call, setup
from ._store_data import KEY, file_of, stored
from .test_notifications import ON, phone_of

BLUEPRINTS = Path(__file__).parents[2] / "blueprints" / "automation"
FULL = ["2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09"]


def days(hass_storage: dict) -> list[str]:
    return sorted(a["date"] for a in stored(hass_storage, "absences"))


async def send(hass, text: str, *, wrap: bool = True) -> dict:
    result = await call(
        hass, "import_absence_mail", calendar=encoded(text) if wrap else text
    )
    await hass.async_block_till_done()
    return result


class Notices:
    def __init__(self, phone: list) -> None:
        self.phone = phone

    @property
    def create(self) -> list:
        return [c for c in self.phone if c.data["message"] != "clear_notification"]

    @property
    def clear(self) -> list:
        return [c for c in self.phone if c.data["message"] == "clear_notification"]

    def __getitem__(self, key: str) -> list:
        return getattr(self, key)


@pytest.fixture
def toasts(hass):
    return Notices(phone_of(hass))


async def test_a_request_books_the_vacation_days(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer, options=ON)

    result = await send(hass, invite())

    assert result["result"] == "imported"
    assert result["created"] == 4
    assert days(hass_storage) == FULL
    assert {a["kind"] for a in stored(hass_storage, "absences")} == {"urlaub"}
    assert toasts["create"] == []


CANCEL = {"method": "CANCEL"}
SHORT = {"end": "DTEND;VALUE=DATE:20261208"}
MIDDLE = {"start": "DTSTART;VALUE=DATE:20261207", "end": "DTEND;VALUE=DATE:20261209"}


@pytest.mark.parametrize(
    ("mails", "results", "booked"),
    [
        (
            [(0, {}), (1, MIDDLE)],
            ["imported", "imported"],
            ["2026-12-07", "2026-12-08"],
        ),
        ([(0, {}), (1, CANCEL)], ["imported", "removed"], []),
        ([(1, {}), (1, CANCEL), (1, {})], ["imported", "removed", "ignored"], []),
        (
            [(2, CANCEL), (2, {}), (1, {}), (3, {})],
            ["ignored", "ignored", "ignored", "imported"],
            FULL,
        ),
        ([(3, {}), (2, SHORT)], ["imported", "ignored"], FULL),
        (
            [(1, {}), (2, CANCEL), (1, {}), (3, {})],
            ["imported", "removed", "ignored", "imported"],
            FULL,
        ),
        ([(1, CANCEL)], ["ignored"], []),
    ],
)
async def test_the_sequence_decides_which_mail_of_an_invite_counts(
    hass, hass_storage, freezer, toasts, mails, results, booked
):
    await setup(hass, freezer, options=ON)

    got = [
        (await send(hass, invite(sequence=n, **extra)))["result"] for n, extra in mails
    ]

    assert got == results
    assert days(hass_storage) == booked
    assert toasts["create"] == []


async def test_the_uid_and_sequence_survive_a_reload(
    hass, hass_storage, freezer, toasts
):
    entry = await setup(hass, freezer, options=ON)
    await send(hass, invite(sequence=2))
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    stale = await send(hass, invite(sequence=2, end="DTEND;VALUE=DATE:20261208"))
    newer = await send(hass, invite(sequence=3, end="DTEND;VALUE=DATE:20261208"))

    assert stale["result"] == "ignored"
    assert newer["result"] == "imported"
    assert days(hass_storage) == ["2026-12-04", "2026-12-07"]


async def test_a_cancel_keeps_other_absences(hass, hass_storage, freezer, toasts):
    await setup(hass, freezer, options=ON)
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


TIMED = {
    "start": "DTSTART;TZID=W. Europe Standard Time:20261204T080000",
    "end": "DTEND;TZID=W. Europe Standard Time:20261204T170000",
}


@pytest.mark.parametrize("extra", [{"summary": "Dienstreise"}, TIMED])
async def test_an_unclear_mail_asks_and_stores_nothing(
    hass, hass_storage, freezer, toasts, extra
):
    await setup(hass, freezer, options=ON)

    result = await send(hass, invite(**extra))

    assert result["result"] == "asked"
    assert stored(hass_storage, "absences") == []
    (notice,) = toasts["create"]
    assert "add_absence" in notice.data["message"]


async def test_a_later_good_mail_clears_the_question(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer, options=ON)
    await send(hass, invite(summary="Dienstreise"))
    (asked,) = toasts["create"]

    await send(hass, invite(sequence=1))

    assert [c.data["data"]["tag"] for c in toasts["clear"]] == [
        asked.data["data"]["tag"]
    ]
    assert days(hass_storage) == FULL


async def a_krank_day(hass):
    await call(
        hass,
        "add_absence",
        start_date="2026-12-08",
        end_date="2026-12-08",
        kind="krank",
    )


async def a_work_day(hass):
    await call(hass, "add_session", date="2026-12-07", start="08:00:00", end="10:00:00")


@pytest.mark.parametrize(
    ("clash", "left"), [(a_krank_day, ["2026-12-08"]), (a_work_day, [])]
)
async def test_a_clash_stores_nothing_and_says_so(
    hass, hass_storage, freezer, toasts, clash, left
):
    await setup(hass, freezer, "2026-12-07 15:00", options=ON)
    await clash(hass)

    result = await send(hass, invite())

    assert result["result"] == "conflict"
    assert days(hass_storage) == left
    assert len(toasts["create"]) == 1


async def test_the_clash_notice_says_to_leave_out_the_named_days(hass, freezer, toasts):
    await setup(hass, freezer, "2026-12-07 15:00", language="de", options=ON)
    await a_krank_day(hass)

    await send(hass, invite())

    (notice,) = toasts["create"]
    assert "Lasse dabei die genannten Tage aus" in str(notice)
    assert "force" not in str(notice)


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
    await setup(hass, freezer, options=ON)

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


WEEKEND = {"start": "DTSTART;VALUE=DATE:20261205", "end": "DTEND;VALUE=DATE:20261207"}


@pytest.mark.parametrize(("before", "removal"), [(True, True), (False, False)])
async def test_a_mail_with_no_bookable_day_says_so(
    hass, hass_storage, freezer, toasts, before, removal
):
    await setup(hass, freezer, options=ON)
    if before:
        await send(hass, invite())

    result = await send(hass, invite(sequence=1, **WEEKEND))

    assert (result["result"], result["created"]) == ("imported", 0)
    (notice,) = toasts["create"]
    assert ("removed" in notice.data["message"]) is removal


async def test_a_clashing_update_keeps_the_earlier_import(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer, options=ON)
    await send(hass, invite(end="DTEND;VALUE=DATE:20261208"))
    await call(
        hass,
        "add_absence",
        start_date="2026-12-09",
        end_date="2026-12-09",
        kind="krank",
    )

    result = await send(hass, invite(sequence=1))

    assert result["result"] == "conflict"
    assert days(hass_storage) == ["2026-12-04", "2026-12-07", "2026-12-09"]


async def test_no_attendee_data_is_stored_or_logged(
    hass, hass_storage, freezer, toasts, caplog
):
    caplog.set_level(logging.DEBUG)
    await setup(hass, freezer, options=ON)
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
    await setup(hass, freezer, options=ON)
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
    await setup(hass, freezer, options=ON)
    _fetch, seen = await install_automation(hass, invite(summary="Dienstreise"))
    hass.bus.async_fire("imap_content", mail_event())
    await hass.async_block_till_done()

    assert stored(hass_storage, "absences") == []
    assert len(toasts["create"]) == 1
    assert seen == []


async def test_the_blueprint_ignores_other_mailboxes_and_mails_without_a_calendar(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer, options=ON)
    fetch, seen = await install_automation(hass)

    hass.bus.async_fire("imap_content", mail_event("other-entry"))
    plain = mail_event()
    plain["parts"] = {"0": {"content_type": "text/plain"}}
    hass.bus.async_fire("imap_content", plain)
    await hass.async_block_till_done()

    assert fetch == []
    assert seen == []
    assert stored(hass_storage, "absences") == []


async def test_the_same_mail_replaces_its_notice_under_one_tag(
    hass, hass_storage, freezer, toasts
):
    await setup(hass, freezer, options=ON)

    await send(hass, invite(summary="Dienstreise"))
    await send(hass, invite(sequence=1, summary="Dienstreise"))
    await send(hass, invite(uid="other", summary="Dienstreise"))

    first, again, other = toasts["create"]
    assert first.data["data"]["tag"] == again.data["data"]["tag"]
    assert other.data["data"]["tag"] != first.data["data"]["tag"]


async def test_without_a_script_a_mail_notice_is_silent(hass, hass_storage, freezer):
    toasts = async_mock_service(hass, "persistent_notification", "create")
    await setup(hass, freezer)

    await send(hass, invite(summary="Dienstreise"))
    await send(hass, invite(sequence=1, summary="Dienstreise"), wrap=False)
    await hass.async_block_till_done()

    assert toasts == []


async def test_the_service_decodes_a_part_declared_quoted_printable(
    hass, hass_storage, freezer
):
    await setup(hass, freezer, options=ON)
    part = quopri.encodestring(invite().encode()).decode()

    result = await call(
        hass,
        "import_absence_mail",
        calendar=part,
        content_transfer_encoding="quoted-printable",
    )

    assert result["result"] == "imported"
