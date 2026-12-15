import quopri
from datetime import date

import pytest

from custom_components.arbeitszeit.core.mail_import import (
    Ask,
    Ignore,
    Import,
    MailError,
    Remove,
    evaluate,
    read,
)

from .._mail import UID, encoded, invite


def decide(text: str, known: int | None = None):
    return evaluate(read(text), known)


def test_an_all_day_request_is_the_dates_4_to_9_because_dtend_is_exclusive():
    decision = decide(invite())

    assert isinstance(decision, Import)
    assert (decision.first, decision.last) == (date(2026, 12, 4), date(2026, 12, 9))
    assert (read(invite()).uid, read(invite()).sequence) == (UID, 0)


def test_an_all_day_event_without_dtend_is_that_one_day():
    decision = decide(invite(end=None))

    assert isinstance(decision, Import)
    assert (decision.first, decision.last) == (date(2026, 12, 4), date(2026, 12, 4))


def test_the_calendar_part_may_arrive_base64_encoded_as_imap_delivers_it():
    decision = decide(encoded(invite()))

    assert isinstance(decision, Import)
    assert decision.last == date(2026, 12, 9)


def test_a_quoted_printable_part_is_decoded_completely_when_declared():
    text = invite(summary="Urlaub", extra="DESCRIPTION:" + "Erholung " * 12)
    part = quopri.encodestring(text.encode()).decode().replace("Urlaub", "=55rlaub")

    event = read(part, "quoted-printable")

    assert event.summary == "Urlaub"
    assert isinstance(evaluate(event, None), Import)


def test_a_literal_equals_sign_in_an_undeclared_part_is_left_alone():
    event = read(invite(uid="a=3Db@example.invalid"))

    assert event.uid == "a=3Db@example.invalid"


def test_folded_lines_and_lower_case_summary_are_read():
    text = invite().replace("SUMMARY:Urlaub", "SUMMARY:urlaub\r\n  ")

    decision = decide(text)

    assert isinstance(decision, Import)


def test_a_higher_sequence_replaces_the_import():
    later = invite(
        sequence=2,
        start="DTSTART;VALUE=DATE:20261207",
        end="DTEND;VALUE=DATE:20261209",
    )

    decision = decide(later, 1)

    assert isinstance(decision, Import)
    assert (decision.first, decision.last) == (date(2026, 12, 7), date(2026, 12, 8))


@pytest.mark.parametrize("known", [1, 2, 5])
def test_a_lower_or_equal_sequence_is_ignored(known):
    decision = decide(invite(sequence=1), known)

    assert isinstance(decision, Ignore)


def test_a_missing_sequence_counts_as_zero():
    assert isinstance(decide(invite(sequence=None), 0), Ignore)
    assert isinstance(decide(invite(sequence=None)), Import)


@pytest.mark.parametrize("sequence", [2, 3])
def test_a_cancel_with_an_equal_or_higher_sequence_removes_it(sequence):
    decision = decide(invite(method="CANCEL", sequence=sequence), 2)

    assert isinstance(decision, Remove)


def test_a_cancel_works_without_dates():
    cancel = invite(method="CANCEL", sequence=3, start=None, end=None)

    assert isinstance(decide(cancel, 2), Remove)


def test_a_cancel_of_an_unknown_invite_is_remembered_as_a_tombstone():
    decision = decide(invite(method="CANCEL", sequence=3))

    assert isinstance(decision, Remove)


def test_a_cancel_with_a_lower_sequence_is_ignored():
    assert isinstance(decide(invite(method="CANCEL", sequence=1), 2), Ignore)


def test_an_unknown_summary_asks_for_the_kind():
    decision = decide(invite(summary="Dienstreise"))

    assert decision == Ask("unknown_kind")


def test_a_timed_event_asks_for_the_kind_even_when_called_urlaub():
    timed = invite(
        start="DTSTART;TZID=W. Europe Standard Time:20261204T080000",
        end="DTEND;TZID=W. Europe Standard Time:20261204T170000",
    )

    assert isinstance(decide(timed), Ask)


def test_a_stale_sequence_is_ignored_before_the_kind_is_asked():
    assert isinstance(decide(invite(summary="Dienstreise", sequence=0), 4), Ignore)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "just some text",
        "BEGIN:VCALENDAR\r\nMETHOD:REQUEST\r\nEND:VCALENDAR\r\n",
        invite().replace("UID:uid-0001@example.invalid\r\n", ""),
        invite(method="REPLY"),
        invite(start="DTSTART;VALUE=DATE:2026-13-45"),
        invite(end="DTEND;VALUE=DATE:20261204"),
        invite(end="DTEND;VALUE=DATE:20261201"),
        invite(sequence=None).replace("END:VEVENT", "SEQUENCE:x\r\nEND:VEVENT"),
        invite().replace("DTSTART;VALUE=DATE:20261204\r\n", ""),
        invite()
        .replace("BEGIN:VEVENT", "BEGIN:VTODO")
        .replace("END:VEVENT", "END:VTODO"),
    ],
)
def test_a_malformed_mail_is_an_error(text):
    with pytest.raises(MailError):
        decide(text)


def test_attendee_data_is_not_part_of_any_decision_or_error():
    extra = (
        "ORGANIZER;CN=Synthetic Boss:mailto:boss@example.invalid\r\n"
        "ATTENDEE;CN=Synthetic Person:mailto:person@example.invalid"
    )
    decision = decide(invite(extra=extra))
    with pytest.raises(MailError) as caught:
        decide(invite(method="REPLY", extra=extra))

    shown = repr(decision) + repr(caught.value) + str(caught.value)
    for secret in ("Synthetic", "boss@", "person@"):
        assert secret not in shown
