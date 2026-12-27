# 0005. Running sessions in calendar trigger windows

[0024](0024-removals.md) supersedes the decision about calendar entity and trigger windows.

- Status: Accepted
- Date: 2026-12-13 (recorded from inline comments)

## Context
HA's calendar trigger polls 15 minutes ahead. Its windows run a little longer when a poll is late.

## Decision
- A window up to twice the poll interval counts as a trigger window. There, a running session ends after the window, so the trigger does not see an `end` at every poll.
- Day, week and month views show a running session up to now.
- (Editing replaced by 0017: the calendar is read-only.) The calendar is only a view on the store. Edits made in it go through the same runtime operations, and the same validation, as the services. Validation errors are raised again in the user's language, because HA's calendar handlers send the English `str(error)`.
