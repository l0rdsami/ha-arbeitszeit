# 0013. Understanding the numbers

[0024](0024-removals.md) supersedes the decision about dashboard cards and report messages.

- Status: Accepted
- Date: 2026-12-26

(Partly replaced by 0018: the credit day question and the credit note are replaced by 0018.)

## Decision
(Partly replaced by 0018: the points on balance corrections, the week difference and the balance column are gone; „start of the balance“ is the start date.)

All points below were decided by the user on 2026-12-26 unless a date says otherwise.
- Balance corrections are shown and removable in the panel (tap on the Saldo), also stored ones. There is no full account history. A correction dated today counts at once (decided 2026-12-02), so the label then reads „Saldo bis gestern, mit Korrektur von heute“. The CSV gets a column „Korrektur“ so that the Saldo adds up from row to row; the reason stays out, because the CSV contains no notes.
- An Einsatz crossing 22:00 without a credit day is a question under „Offene Fragen“ and stays until answered. The user picks the day; nothing is credited before (decided 2026-12-02). The question is asked only if one of the two days could credit anything: a day with no target, or already filled by work and other calls, has no room. Hours stated by the employer are credited whatever the room, so they always make the question worth asking.
- An unconfirmed, ended Einsatz is a question with „Bestätigen“ and „Löschen“. A running one is not: its alarm still decides. The removal 24 hours after the end stays, because the user's own automation confirms accepted alarms later and otherwise every alarm they did not go to would remain.
- The credit shown at an Einsatz („angerechnet 0:43 von 1:28“) is what the ledger credits in total over all days, shown only when less than the duration is credited and the Einsatz is confirmed, not declined and has a credit day.
- The monthly report names the Einsätze of its month that are still open questions. Its CSV button opens the panel with the export of the reported month prefilled; the panel does not download by itself.
- Removing an absence range joins days of the same kind and note over days that cannot hold an absence (weekend, holiday, day without target; for a Bürotag no day is skipped, as when booking). The range is computed by the backend when the service runs; the panel's confirmation shows what it computed at display time.
- A hours field reads `7,45` as 7:27, as the backend always did; the panel shows the reading while typing. Time fields read `12` as 12:00.
- „Gespeichert“ is shown in the open day or, after the menu, under the week bar. A panel shows one error at a time at the top; errors of a form stay above its buttons.
- „Urlaub oder krank“ is called „Abwesenheit oder Bürotag“ everywhere, as the entry also books a Bürotag.
- Review of the first version (2026-12-26): only ended Einsätze ask, and only from the start of the balance on. Panel, sensor attribute (`anrechnungstag_fehlt`), day row and monthly count all use that one list. The week difference counts only days from the start of the balance and is absent for a week entirely before it; day rows before it show no difference. A date outside the current year carries its year, and a question older than six days names its date. The hours preview stays empty for a booking over 24 hours, which the backend refuses.

## Not wanted
Adding breaks by hand, a confirmation after replying with booked hours, absences in the Home Assistant calendar.
