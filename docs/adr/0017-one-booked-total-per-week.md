# 0017. One booked total per week, fewer ways

[0024](0024-removals.md) supersedes the decision about dashboard cards and monthly report.

- Status: Accepted
- Date: 2026-12-26

Replaces the booking parts of 0014 and 0008 and the editing part of 0005. All points were decided by the user on 2026-12-26 unless listed under „Not decided by the user“.

(Partly replaced by 0018: credited calls are no longer booked (0018).)

## Context
The hours the user types into the company system per day are not exact; only the weekly total has to match. Form blueprints and calendar editing were second ways to do what the panel does.

## Decision
(Partly replaced by 0018: no Saldo anywhere, a Bürotag counts with all recorded hours including Einsatz credit, and the overall difference covers all finished weeks.)

- Booked hours are one total per week (Monday to Sunday). To book is the sum of the recorded hours the comparison uses (a Bürotag with its home part only), in whole minutes with half a minute up, so that message, panel and sensors compare the same number. The Saldo is never affected.
- The reminder names the total to book, the days as a guide, what is still open in last week, and the Saldo. „Woche gebucht“ stores the totals the message showed, both weeks in one step. If a total was stored or changed meanwhile, nothing is overwritten and a message names the stored value.
- The panel shows booked against recorded per week; „Woche buchen“ has one field, plus one for last week while hours are open there. The conflict question of 0012 stays.
- Booking per day is removed: fields, day menu, day row, the reply to the daily report, `set_booking`, `delete_booking`, `arbeitszeit/save_bookings`, `tage_ohne_buchung`, the CSV columns „Gebucht“ and „Abweichung“.
- Bookings per day stored by older versions are added up per week by the decoder when loaded (0002, no store migration); their notes are joined and kept. Removing a week total also removes these joined notes. A week total is stored on its Monday in the same format, so adding up again changes nothing.
- „Erledigt“ of an older message still only clears it; a reply with hours for a day is refused.
- The form blueprints „Abwesenheit eintragen“, „Sitzung nachtragen“, „Saldo-Korrektur“ and „Gebuchte Stunden“ are removed, and with them the `receipt` option of the services, which only served them.
- The calendar is read-only.
- The panel works without the weekly booking against the backends of 1.1.1 and 1.1.2, one of which runs between download and restart. A page left open over the restart has to be reloaded.

## Not decided by the user
Decided by the planner session: the services are new (`book_week`, `delete_week_booking`) so that an old automation fails instead of storing a wrong total; the sensors for booked minus recorded stay per week, unknown without a total, the overall one over booked weeks only. The limit is 168 h.

Also decided by the planner session: a field of the form shows the stored total or is empty, and a button next to it fills in the recorded hours; untouched fields are not sent, and saving without a change only closes the form. Reason: a prefilled recorded total would replace a deliberately different stored one, and saving last week on a Monday would also book this week's first hours.

Decided by the implementer: the overall difference includes the week the balance starts in, with all its days. Last week is open while less is booked than recorded. „Woche gebucht“ on a total that already is the shown one changes and reports nothing. An emptied field removes a booking.
