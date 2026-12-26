# 0016. Daily use

- Status: Accepted
- Date: 2026-12-26

All points were decided by the user on 2026-12-26 unless listed under „Decided by the planner or the implementer“.

## Decision
(The office hours points are replaced by 0018; the status bar line and „Geplant“ stay.)

- „Heute 5:20 h · noch 1:40 h“ stands in the status bar of the panel and the overview card, with the figures of today's row, also while another week is shown. It replaces the „Heute“ tile; `show_today` now switches the line.
- „Bürozeit“ is in the day menu of every day up to today: the net hours make the day a Bürotag with these hours, wherever the user worked, as they may work at a location the zone does not know. Another absence on that day is replaced only after a confirmation, only that day, in one step. `set_office_hours` does the same and refuses without `force`.
- The office hours question comes one hour after getting home, no longer two hours after leaving the office zone. Returning to the zone cancels it and the next homecoming starts it anew. The rest of 0014 stays.
- „Geplant“ below the week lists upcoming absences however they were entered; a tap opens the week and day of the beginning.

## Not wanted
Suggesting office hours from zone times: break times at the company differ, the time clock is not at the entrance, and the user may clock in or out at another location.

## Decided by the planner or the implementer
- Planner: target reached shows the difference; a Bürotag without hours only the hours; no line with target 0 and nothing counted. Office hours also work on weekends and holidays. Leaving home again within the hour does not cancel. Not home on the calendar day of leaving the office means no phone question; an unknown location decides nothing; a homecoming during downtime starts the hour at the first known „home“. A question armed by v1.1.0/v1.1.1 is neither lost nor sent twice. „Geplant“ is one line per range, grouped like „Ganzen Zeitraum entfernen“, counting entered days, keeping a begun range while days after today are left.
- Implementer: a day that does not count (any absence without office hours, also Gleittag) shows only the hours, as its row does. A new Bürotag cannot be entered for a future day; hours of an existing future Bürotag can. A notification reply never creates a Bürotag or replaces another absence. A question already armed by an older version keeps its old time (two hours after leaving). After a restart, a first „home“ on a later day still asks, within 24 h after the day of the visit, as the homecoming time is unknown. Home Assistant down over midnight and starting with a stale `not_home` drops the phone question; accepted, the panel still shows „Bürozeit fehlt“. The panel replaces only the absence its question named (`replaces`).
