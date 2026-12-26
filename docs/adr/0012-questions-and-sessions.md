# 0012. Discard with undo, conflicts, sofa check, paused start

- Status: Accepted
- Date: 2026-12-26

All points were decided by the user on 2026-12-26.

## Decision
- „Stimmt nicht“ is renamed „Sitzung verwerfen“. A discard by tap records the session (`last_discard`, only the last one, kept 24 hours, across restarts) and the phone shows „Verworfen: HH:MM–HH:MM“ with „Rückgängig“ bound to that session. Within five minutes undo puts the session back running (start, breaks, note) unless a later work or confirmed Einsatz session started since or the tracker is not idle; otherwise it restores the session closed at the moment of the discard. Overlap with anything recorded since refuses and says why. Only a tap discard can be undone; deleting in the panel cannot. The message is cleared after an undo and after 24 hours.
- Saving in the panel sends, for each changed field, the value the editor showed when editing began (`shown`). If the stored value differs, nothing is saved and the editor names both values; the user keeps their own value or takes the stored one. Fields: start, end, note, crediting, employer hours, credit day. Untouched fields never conflict. The services used by automations are not checked. The check runs before anything is applied, so a refusal changes nothing.
- The blueprints „Sitzung korrigieren“ and „Einsatz bearbeiten“ and the select „Sitzung auswählen“ are removed (the entity is removed from the registry at the next start). `edit_session`, `delete_session` and `edit_einsatz` stay, with `session_id` required.
- The away question is also shown under „Offene Fragen“ in the panel with the same three answers as the taps, bound to the session and the moment of the question; an answer in one place clears the other. The bar says „Weg seit HH:MM“ while away, also before the question. „Stoppen“ ends the session now.
- A session started by hand at a desk known to be empty keeps the desk hold and asks no question after five minutes. Two hours after the start action the phone asks „Arbeitszeit läuft seit HH:MM. Noch dabei?“ („Weiterarbeiten“, „Jetzt beenden“); after „Weiterarbeiten“ again two hours later. Without an answer within one hour (fixed, independent of the auto-stop option) the session ends at the time of the question. After a desk return the normal rules apply; PC use and a confirmed Einsatz end it as before. With the desk unknown at the start nothing changes. The deadlines survive a restart.
- While only the re-arm rule blocks an automatic start, the bar says why and „Start erlaubt“ reads „Pausiert“. „Starten“ still works; no notification.
- The running notification reads „Arbeitszeit läuft seit HH:MM“; its chronometer starts at now minus the day's total and is resent silently (`alert_once`) whenever the total changes other than by time passing (a 2 second slack ignores rounding).
- An Einsatz settled by button, panel or deletion while the alarm sensor is still unknown after a restart does not start again when the same alarm then reads `on`.
