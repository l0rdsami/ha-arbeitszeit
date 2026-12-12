"""Vacation mail (IMPLEMENTATION §5.8): the text/calendar part of a forwarded invite.

Synthetic invites only. Dec 2026: Fr 4, Sa 5, So 6, Mo 7 .. Mi 9, Do 10.
"""

from __future__ import annotations

import base64
from datetime import date

import pytest

from custom_components.arbeitszeit.core.mail_import import (
    Ask,
    Ignore,
    Import,
    MailError,
    Remove,
    evaluate,
)
from custom_components.arbeitszeit.core.model import AbsenceKind


def invite(
    *,
    method: str = "REQUEST",
    uid: str = "uid-0001@example.invalid",
    sequence: int | None = 0,
    summary: str = "Urlaub",
    start: str = "DTSTART;VALUE=DATE:20261204",
    end: str | None = "DTEND;VALUE=DATE:20261210",
    extra: str = "",
) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "PRODID:-//Synthetic//Test//EN",
        "VERSION:2.0",
        f"METHOD:{method}",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"SUMMARY:{summary}",
        start,
    ]
    if end:
        lines.append(end)
    if sequence is not None:
        lines.append(f"SEQUENCE:{sequence}")
    if extra:
        lines.append(extra)
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"


def test_an_all_day_request_is_the_dates_4_to_9_because_dtend_is_exclusive():
    decision = evaluate(invite(), known_sequence=None)

    assert isinstance(decision, Import)
    assert (decision.first, decision.last) == (date(2026, 12, 4), date(2026, 12, 9))
    assert decision.kind is AbsenceKind.URLAUB
    assert decision.uid == "uid-0001@example.invalid"
    assert decision.sequence == 0


def test_an_all_day_event_without_dtend_is_that_one_day():
    decision = evaluate(invite(end=None), known_sequence=None)

    assert isinstance(decision, Import)
    assert (decision.first, decision.last) == (date(2026, 12, 4), date(2026, 12, 4))


def test_the_calendar_part_may_arrive_base64_encoded_as_imap_delivers_it():
    encoded = base64.encodebytes(invite().encode()).decode()

    decision = evaluate(encoded, known_sequence=None)

    assert isinstance(decision, Import)
    assert decision.last == date(2026, 12, 9)


def test_folded_lines_and_lower_case_summary_are_read():
    text = invite().replace("SUMMARY:Urlaub", "SUMMARY:urlaub\r\n  ")

    decision = evaluate(text, known_sequence=None)

    assert isinstance(decision, Import)
    assert decision.kind is AbsenceKind.URLAUB


def test_a_higher_sequence_replaces_the_import():
    later = invite(
        sequence=2,
        start="DTSTART;VALUE=DATE:20261207",
        end="DTEND;VALUE=DATE:20261209",
    )

    decision = evaluate(later, known_sequence=1)

    assert isinstance(decision, Import)
    assert (decision.first, decision.last) == (date(2026, 12, 7), date(2026, 12, 8))
    assert decision.sequence == 2


@pytest.mark.parametrize("known", [1, 2, 5])
def test_a_lower_or_equal_sequence_is_ignored(known):
    decision = evaluate(invite(sequence=1), known_sequence=known)

    assert isinstance(decision, Ignore)


def test_a_missing_sequence_counts_as_zero():
    assert isinstance(evaluate(invite(sequence=None), known_sequence=0), Ignore)
    assert isinstance(evaluate(invite(sequence=None), known_sequence=None), Import)


def test_a_cancel_of_a_known_invite_removes_it():
    cancel = invite(method="CANCEL", sequence=3)

    decision = evaluate(cancel, known_sequence=2)

    assert decision == Remove(uid="uid-0001@example.invalid", sequence=3)


@pytest.mark.parametrize("sequence", [2, 3])
def test_a_cancel_with_an_equal_or_higher_sequence_removes_it(sequence):
    decision = evaluate(invite(method="CANCEL", sequence=sequence), known_sequence=2)

    assert decision == Remove(uid="uid-0001@example.invalid", sequence=sequence)


def test_a_cancel_works_without_dates():
    cancel = invite(method="CANCEL", sequence=3, end=None)

    assert isinstance(evaluate(cancel, known_sequence=2), Remove)


def test_a_cancel_of_an_unknown_invite_is_remembered_as_a_tombstone():
    # the request may still arrive later; Remove records the sequence
    decision = evaluate(invite(method="CANCEL", sequence=3), known_sequence=None)

    assert decision == Remove(uid="uid-0001@example.invalid", sequence=3)


def test_a_cancel_with_a_lower_sequence_is_ignored():
    assert isinstance(
        evaluate(invite(method="CANCEL", sequence=1), known_sequence=2), Ignore
    )


def test_an_unknown_summary_asks_for_the_kind():
    decision = evaluate(invite(summary="Dienstreise"), known_sequence=None)

    assert isinstance(decision, Ask)
    assert decision.summary == "Dienstreise"


def test_a_timed_event_asks_for_the_kind_even_when_called_urlaub():
    timed = invite(
        start="DTSTART;TZID=W. Europe Standard Time:20261204T080000",
        end="DTEND;TZID=W. Europe Standard Time:20261204T170000",
    )

    assert isinstance(evaluate(timed, known_sequence=None), Ask)


def test_a_stale_sequence_is_ignored_before_the_kind_is_asked():
    assert isinstance(
        evaluate(invite(summary="Dienstreise", sequence=0), known_sequence=4), Ignore
    )


@pytest.mark.parametrize(
    "text",
    [
        "",
        "just some text",
        "BEGIN:VCALENDAR\r\nMETHOD:REQUEST\r\nEND:VCALENDAR\r\n",  # no event
        invite().replace("UID:uid-0001@example.invalid\r\n", ""),
        invite(method="REPLY"),
        invite(start="DTSTART;VALUE=DATE:2026-13-45"),
        invite(end="DTEND;VALUE=DATE:20261204"),  # ends where it starts
        invite(end="DTEND;VALUE=DATE:20261201"),  # ends before it starts
        invite(sequence=None).replace("END:VEVENT", "SEQUENCE:x\r\nEND:VEVENT"),
        invite().replace("DTSTART;VALUE=DATE:20261204\r\n", ""),
        invite()
        .replace("BEGIN:VEVENT", "BEGIN:VTODO")
        .replace("END:VEVENT", "END:VTODO"),
    ],
)
def test_a_malformed_mail_is_an_error(text):
    with pytest.raises(MailError):
        evaluate(text, known_sequence=None)


def test_attendee_data_is_not_part_of_any_decision_or_error():
    extra = (
        "ORGANIZER;CN=Synthetic Boss:mailto:boss@example.invalid\r\n"
        "ATTENDEE;CN=Synthetic Person:mailto:person@example.invalid"
    )
    decision = evaluate(invite(extra=extra), known_sequence=None)
    with pytest.raises(MailError) as caught:
        evaluate(invite(method="REPLY", extra=extra), known_sequence=None)

    shown = repr(decision) + repr(caught.value) + str(caught.value)
    for secret in ("Synthetic", "boss@", "person@"):
        assert secret not in shown
