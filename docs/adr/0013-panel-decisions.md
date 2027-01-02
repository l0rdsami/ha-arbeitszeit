# 0013. Panel decisions

2026-12-26, all decided by the user, rewritten 2027-01-02

- An unconfirmed, ended Einsatz is a question with „Bestätigen“ and „Löschen“. It is removed 24 hours after its end, because the user's own automation confirms accepted alarms later and every alarm they did not go to would remain otherwise.
- Removing an absence range joins days of the same kind and note over days that cannot hold an absence. For a Bürotag no day is skipped.
- A Bürotag is never free for Einsätze (0010).
- „Geplant“ lists upcoming absences however they were entered.

Not wanted: adding breaks by hand, a confirmation after replying with booked hours, absences in the Home Assistant calendar.
