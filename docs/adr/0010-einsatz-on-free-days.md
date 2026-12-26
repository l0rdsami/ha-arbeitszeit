# 0010. Einsatz on free days, no Einsatz pushes

- Status: Accepted
- Date: 2026-12-26

## Decision
- No Einsatz notification is sent: not at the start, not on the question after a restart, not at the end. An automation of the user already announces the alarm. The bus events `arbeitszeit_einsatz_started`, `_ended` and `_check` stay.
- The question after a restart ends in the panel instead. While the alarm is unanswered the session editor shows the normal end field. Saving an end goes through the tracker (`ActionKind.EINSATZ_ENDED` with the entered moment), so snapshot, store, timers and the ended event stay consistent. The usual checks apply: not before the start, not in the future. While the alarm is really on, the end is still refused.
- A detected Einsatz is removed when it closes if every relevant day is free: the local day of the alarm, the day after it and the Einsatz day (22:00 to 22:00) in which it ends. A day is free if its target is 0 and it is not a Bürotag, so weekend, holiday, Urlaub, Krank and Sonstiges are free; a Bürotag (target 0, still a working day) and a Gleittag (target stays) are not.
- The rule is `Ledger.on_free_days`. The engine applies it where it handles `CloseSession`, so every way an Einsatz ends takes the same path, also after a restart. While it runs nothing changes.
- A session the user edited is kept: one with a note, with employer hours, or whose source is no longer detected.
- The call stays in the tracker snapshot until its normal expiry. A later `confirm_einsatz` for that alarm therefore matches, succeeds and finds no session to confirm.
- Stored sessions are not migrated, and absences changed later do not bring a removed Einsatz back.

## Consequences
A call on a day off leaves no record and no credit, unless the user marked it. The decision is taken once, at the end; it is not revisited.
