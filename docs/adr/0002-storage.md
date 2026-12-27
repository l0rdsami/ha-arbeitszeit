# 0002. Storage

- Status: Accepted
- Date: 2026-12-13 (recorded from inline comments)

## Decision
- All data lives in one store file with a fixed key; only one entry is allowed. Removing the integration deletes both store files (data and learner) in `async_remove_entry`, as HA integrations usually do, so a new entry starts empty. There is no takeover of old data.
- Data written by a newer version is never overwritten: the main file then fails to load, and the learner file falls back to defaults without being saved.
- Datetimes are written as timezone-aware UTC ISO strings.
- Unknown keys are ignored on load and dropped on the next save. This is how files from the removed shadow mode still load.
- The learner store's `schedule_save` is one delayed write; later calls do nothing while it waits, because `Store.async_delay_save` restarts its timer on every call and calling it per reading would never write. The main store's `schedule_save` does restart the timer on every call. Both encode the data when the write runs, and HA flushes a waiting write on shutdown.
- The learned calibration and its sample histories sit in a separate file that is written rarely. The histories are capped at 20 000 samples each.
- Every operation validates first, changes memory, saves, and only then updates the entities. A failed save rolls the change back, unless something else changed meanwhile (0023). Totals are never stored; they are recomputed from the facts.

## Consequences
Store migrations are not kept. A format change must stay readable by the decoder, or bring its own migration.
