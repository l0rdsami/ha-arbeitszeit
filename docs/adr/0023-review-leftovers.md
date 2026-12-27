# 0023. Leftovers of the reviews: failed saves, late reminder, one coloured button

- Status: Accepted
- Date: 2026-12-27

Amends 0002 and 0020. The points themselves were approved by the user; the details below were not.

## Decision
- A failed save can take effect late. Home Assistant only logs a failed write, but an `OSError` from creating the storage folder reaches us after the wait, when other changes may have happened. So a rollback compares three states, before the change, after it and now, and takes back only what the failed change did: per session, absence, booking, call and break, and per field inside them. Restoring the old state as a whole lost the changes made meanwhile.
- The fields of the running session in the tracker (state, away, question, their timers) belong together. If a later event changed one of them, all of them stay as they are now.
- A booking is taken back only if it is still the very one that failed, because the same total entered again is a new decision.
- If taking back would leave work running that the tracker does not follow, or two works running, the failed change stays in memory and is saved next time. Example: a stop fails and new work was started meanwhile. The user still sees the error. Two running works would be worse.
- Whatever stays after a merge is written again shortly after, because a save queued behind the failed one may have written the failed change.
- Events belong to the action that caused them: a failed action drops only its own.
- The reminder waits until the open hours have an entry, that is from 5 minutes on, unless last week or a call is open. This also holds at the reminder time, and a week before the start date has no entries, so no reminder for it alone. Waiting longer would mean guessing when the work ends.
- A target under 5 minutes is never a full day. Its work goes into the balance, and work before a call is entered as on any other day with a call.
- The coloured button belongs to the warning opened last in the whole panel or card. Of several booking conflicts shown at once it is the first.
- „Nichts zu buchen“ needs a week without a booking. A booked 0:00 stays „alles gebucht“.
