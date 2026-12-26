# 0010. Einsatz on free days, one Einsatz push

- Status: Accepted
- Date: 2026-12-26

(Partly replaced by 0018: in the consequences only, how a call is credited; the decision on free days stands.)

## Decision
- „Einsatz erkannt“ and „Einsatz beendet“ are not sent; an automation of the user already announces the alarm. The bus events `arbeitszeit_einsatz_started`, `_ended` and `_check` stay.
- „Einsatz läuft noch?“ stays, with its button „Beendet (jetzt)“, sent after a restart when the alarm is no longer on, also on free days (the target is only checked when the Einsatz ends). Home Assistant restores helpers only from a periodic save, so after a crash the user's own automation can forget a running Einsatz; Arbeitszeit saves at once and is then the only one that notices. With no „beendet“ message left to replace the sticky question, the notifier clears its tag whenever the question is settled (button, `einsatz_end` sensor, end saved in the panel, deletion, new alarm), also when that happens around a restart.
- Ending in the panel is a second way, through `save_session` and `arbeitszeit.edit_session` alike (one shared path). Other changes saved with the end (note, start, credit) are applied together with the close and persisted in one save; a failed save rolls everything back. The 24 h expiry of the call counts from the later of the entered end and the moment of the action, so an end entered days later does not drop the call at once. While the alarm is unanswered the session editor shows the normal end field. Saving an end goes through the tracker (`ActionKind.EINSATZ_ENDED` with the entered moment), so snapshot, store, timers and the ended event stay consistent. The usual checks apply: not before the start, not in the future. While the alarm is really on, the end is still refused.
- A detected Einsatz is removed when it closes if every relevant day is free: the local day of the alarm, the day after it and the Einsatz day (22:00 to 22:00) in which it ends. A day is free if its target is 0 and it is not a Bürotag, so weekend, holiday, Urlaub, Krank and Sonstiges are free; a Bürotag (target 0, still a working day) and a Gleittag are not, whatever their target.
- The rule is `Ledger.on_free_days`. The engine applies it where it handles `CloseSession`, so every way an Einsatz ends takes the same path, also after a restart. While it runs nothing changes.
- A session the user edited is kept: one with a note, with employer hours, or whose source is no longer detected.
- The call stays in the tracker snapshot until its normal expiry. A later `confirm_einsatz` for that alarm therefore matches, succeeds and finds no session to confirm.
- Stored sessions are not migrated, and absences changed later do not bring a removed Einsatz back.

## Consequences
A call on a day off leaves no record and no credit, unless the user marked it. The decision is taken once, at the end; it is not revisited.
