# 0012. Discard with undo, conflicts, sofa check, paused start

2026-12-26, all decided by the user

- Only a discard by tap can be undone, and only the last one. Deleting in the panel cannot.
- Saving in the panel is refused if a changed field no longer has the value the editor showed. The services used by automations are not checked.
- The two-hour check („Noch dabei?“) ends the session at the time of the question if it stays unanswered for an hour, independent of the auto-stop option.
- While only the re-arm rule blocks a start, the bar says why. There is no notification.
