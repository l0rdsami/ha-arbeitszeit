# 0008. Reports and the booking reminder

- Status: Accepted
- Date: 2026-12-16

## Decision
- One check runs on every update signal (the one-minute tick, and every change of data or options). Nothing is scheduled, so a restart, a changed option and a changed absence need no special case: what is due is derived from the data and the clock.
- Sent state is stored in `reports` (`daily`: last day, `monthly`: last month `YYYY-MM`, `reminder`: ISO week), saved before the event is fired. A failed save sends nothing and is retried; a crash loses a report instead of sending it twice. The tracker snapshot field `reminder_sent_week` is not used, because the reminder must work without detection, when there is no snapshot.
- A report is sent only when its due moment falls on the current local day, so downtime across the day skips it, and an update never sends reports for past days. Reminder and monthly report follow the same rule; the Friday fallback of the plan is kept.
- A monthly report is not sent after the first start of this version on the 1st past 10:00: with no record at all, the previous month counts as sent. Without a record on any other day nothing is stored.
- The daily report is due at the report time, or 30 minutes after the end of the last session that started that day, whichever is later, and not while any work session or confirmed Einsatz runs. The 30 minutes are added in UTC, so a changeover of summer time does not move them. A report due after midnight is for the day the session started.
- The figures come from the ledger, the notifier turns the event payloads into the German texts. The events fire whether or not notifications are on.
- Known and accepted, not to be "fixed": a failed disk write that Home Assistant only logs, a tick that sees an edit whose save is still pending, no retry after a failed notify call, the first monthly catch-up before any report was recorded, the quiet period when work resumes after midnight, and a report due in the last minute before midnight. The Friday fallback also covers downtime on purpose (§5.7 rule 3).

## Consequences
A day with a target and no tracked work still gets a report (0:00 h and the missing hours). Only a day with target 0 and nothing worked or credited gets none.
