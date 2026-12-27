# 0024. One panel and one booking reminder

- Date: 2026-12-27
- Status: Accepted

The user chose to maintain one interface for recorded hours and one reminder for booking them. The four dashboard cards, editors, summary and detection commands, calendar view, daily and monthly messages and their report events are retired. CSV creation is explicit through the panel menu or the export action, so a month change writes no file and a link cannot preselect a report. The Friday reminder, month and difference sensors, controls, schedules, holidays and optional Einsatz credit remain.

The user chose continued learning instead of fixed power settings. The last calibration remains the starting point. Ignore obsolete options and report fields. Preserve recorded facts, imported sessions and daily booking conversion because backups from 1.0 and the running 1.1.1 installation must load. Remove retired 1.1.1 registry entries. The user accepts losing old notification actions and mixed frontend/backend versions to reduce maintenance. A tap still needs its matching current context.

The planner made removal of the registry wait conditional on a successful cold load and hard reload. The implementer kept the wait pending verification with Home Assistant's registry. Only the panel loads the module.
