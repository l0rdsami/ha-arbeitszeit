# 0008. Reports and the booking reminder

[0024](0024-removals.md) supersedes the decision about daily and monthly reports.

- Status: Accepted
- Date: 2026-12-16

(Partly replaced by 0018: consequences for credited calls are replaced by 0018.)

## Decision
(Partly replaced by 0018: balance adjustments and the balance are gone, a Gleittag has no target, the daily and monthly reports carry no difference or balance.)

- One check runs on every update signal (the one-minute tick, and every change of data or options). Nothing is scheduled, so a restart, a changed option and a changed absence need no special case: what is due is derived from the data and the clock.
- Sent state is stored in `reports` (`daily`: last day, `monthly`: last month `YYYY-MM`, `reminder`: ISO week), saved before the event is fired. A failed save sends nothing and is retried; a crash loses a report instead of sending it twice. The tracker snapshot field `reminder_sent_week` is not used, because the reminder must work without detection, when there is no snapshot.
- A report is sent only when its due moment falls on the current local day, so downtime across the day skips it, and an update never sends reports for past days. Reminder and monthly report follow the same rule; the Friday fallback of the plan is kept.
- A monthly report is not sent after the first start of this version on the 1st past 10:00: with no record at all, the previous month counts as sent. Without a record on any other day nothing is stored.
- The daily report is due at the report time, or 30 minutes after the end of the last session that started that day, whichever is later. Every ended session starts the 30 minutes, an unconfirmed call too, so that confirming it right after it ended is still in time; an unconfirmed call never counts in the figures. A running work session or confirmed call holds every report. A running unconfirmed call holds only the report of the local day it started, because its 24 h expiry starts only when it ends and it can stay open for days. The 30 minutes are added in UTC, so a changeover of summer time does not move them. A report due after midnight is for the day the session started, with the balance at the end of that day.
- The reporter starts only once Home Assistant has started: notification targets such as `mobile_app` are not set up before, and a report saved as sent could not be delivered. Seeding and the first check wait for it as well.
- A Gleittag keeps its target in the ledger, but for reports it is a day off: it is no working day for the reminder, and without work or credit it has no daily report, no reminder row and no missing booking. With work it counts like any worked day off.
- (Replaced by 0017.) A booking has at most 24 hours; `set_booking` refuses more before saving, so the ledger never sees a value that overflows. Balance adjustments stay unlimited.
- The monthly report counts only days from the balance start date on, so its total, target and difference match the balance. The month sensor is unchanged.
- The figures come from the ledger, the notifier turns the event payloads into the German texts. The events fire whether or not notifications are on.
- Known and accepted, not to be "fixed": a failed disk write that Home Assistant only logs, a tick that sees an edit whose save is still pending, no retry after a failed notify call, the first monthly catch-up before any report was recorded, the quiet period when work resumes after midnight, a report due in the last minute before midnight, an overnight session whose next-day report goes out first and so drops the first day's, sessions across two midnights, an update shortly after midnight that still reports the day before, a reminder at startup before the holidays of that year were loaded, and a failed save of a booking reply (since 0017 of „Woche gebucht“) that is only logged. The Friday fallback also covers downtime on purpose (§5.7 rule 3).

## Consequences
A day with a target and no tracked work still gets a report (0:00 h and the missing hours). Only a day with target 0 and nothing worked or credited gets none, and an unused Gleittag gets none either.
