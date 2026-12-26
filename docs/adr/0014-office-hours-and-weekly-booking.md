# 0014. Office hours and weekly booking

- Status: Accepted
- Date: 2026-12-26

All points were decided by the user on 2026-12-26 unless listed under „Not decided by the user“.

## Decision
- A Bürotag can hold one number, the net hours in the office, stored on the Bürotag absence (`office_minutes`; older data loads without it). With hours the day has its normal target and office, home work and credited Einsatz count towards Ist, difference, week and Saldo. Without hours it stays out as decided on 2026-12-01. An entered 0 counts as entered; removing the hours puts the day out again; past days change only when hours are entered. Removing the Bürotag removes its hours.
- Hours are entered in the panel, by `set_office_hours` / `delete_office_hours`, or by replying to the notification. The CSV has a column „Büro“ after „Gearbeitet“.
- Two hours after leaving the office zone a question is sent if the day is a Bürotag without hours. Returning cancels it, a later leaving starts it anew, and after it was sent a return and a new leaving resend it under the same tag. The deadline is stored in the tracker timers; one that fell due during downtime is sent at the start, one older than 24 h is dropped. If the person was in the zone when Home Assistant stopped and is outside at the start, it is armed two hours after the start. A Bürotag entered by hand without a zone visit asks nothing. Entering hours elsewhere clears the notification.
- „Gebuchte Stunden“ on a Bürotag are home office only and compared with the home work only. A Bürotag is never free for Einsätze (ADR 0010).
- „Woche buchen“ saves the booked hours of all listed days in one step (`arbeitszeit/save_bookings`), or none. Each changed day carries the value it showed; if the stored value differs the save stops and the panel names both values, as in the session editor (ADR 0012). A field the user emptied removes the booking; untouched fields are never sent. Days of last week with work and no booking are listed first. „Erfasste Stunden übernehmen“ fills only empty fields of finished days; today stays empty. The reminder's „Öffnen“ opens the form.

## Not decided by the user
The question after leaving the zone during downtime (armed two hours after the start, as the leaving time is unknown) was decided by the planner session. The calendar still shows sessions only. The 24 h limit of the question counts from its deadline. Office hours are capped at 24 h like bookings.
