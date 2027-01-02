# 0020. Booking as it is really done

2026-12-27

The company system takes "Ganztägige Mobilarbeit" and, on the balance day, "Anteilige Mobilarbeit"; only the week's hours have to match.

- The week names the entries to make: full days with the day's target, on a day with a call only the work before it, the rest on Friday (user).
- After a night call only "a couple hours" are entered so the credit does not shrink, and none above "about 5 h" (user). The formula in `core/entries.py` is the planner's reading of this.
- A booking within 15 minutes of the week counts as complete. Without a booking the week stays open (user).
- The weekly message goes out on Friday 10:00 on purpose and is tapped when the day ends, so „Woche gebucht“ stores the hours at the tap. It is not resent or updated (user).
- With nothing to say at the reminder time the week is not marked as sent; the message comes as soon as there is something (planner).
