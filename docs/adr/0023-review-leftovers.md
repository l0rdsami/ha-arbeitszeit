# 0023. Leftovers of the reviews: failed saves, late reminder, one coloured button

- Status: Accepted
- Date: 2026-12-27

Amends 0002 and 0020. The points themselves were approved by the user; the details below were not.

## Decision
- A failed save can take effect late. Home Assistant only logs a failed write, but an `OSError` from creating the storage folder reaches us after the wait, when other changes may have happened. If nothing else changed meanwhile, the change is taken back and the user sees the error. Otherwise everything stays, is written again shortly after, and only the log mentions it (planner). Every failed save plans another one, because it cancels a planned one. If that fails too, the next change saves everything. Home Assistant treats a failed write the same way.
- Tried and dropped: taking back only the failed change, by comparing the state before, after it and now. Two reviews found hours counted twice, sessions without length and questions for deleted sessions, because a part taken back need not fit the changes made since.
- Events belong to the action that caused them: a failed action drops only its own.
- The reminder waits until the open hours have an entry, that is from 5 minutes on, unless last week or a call is open. This also holds at the reminder time, and a week before the start date has no entries, so no reminder for it alone. Waiting longer would mean guessing when the work ends.
- A target under 5 minutes is never a full day. Its work goes into the balance, and work before a call is entered as on any other day with a call.
- The coloured button belongs to the warning opened last in the whole panel or card. Of several booking conflicts shown at once it is the first.
- „Nichts zu buchen“ needs a week without a booking. A booked 0:00 stays „alles gebucht“.
