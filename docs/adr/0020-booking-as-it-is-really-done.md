# 0020. Booking as it is really done

[0026](0026-fewer-figures.md) removes the entities „Abweichung“ named here.

- Status: Accepted
- Date: 2026-12-27

The company system takes "Ganztägige Mobilarbeit" and, on the balance day, "Anteilige Mobilarbeit"; only the week's hours have to match. Points marked „user“ were decided by them; all others were not. Amends 0017 and 0018.

## Decision
- The week names the entries to make (user): full days with the day's target, on a day with a call only the work before it, the rest on Friday.
- After a night call only "a couple hours" are entered so the credit does not shrink, depending on the length of the call, and none above "about 5 h" (user).
- A booking within 15 minutes of the week counts as complete everywhere; without a booking the week stays open (user). "x von y" keeps exact figures.
- On a home day an open Einsatz is estimated up to the target minus what is entered for that day (user).
- The weekly message goes out on Friday 10:00 on purpose and is tapped when the day ends, so „Woche gebucht“ stores the hours at the tap. It is not resent or updated (user).

## Not decided by the user
- If Friday is absent or a holiday, the balance moves to the last earlier day that is not (planner).
- The entry after a night call is the day's target less the length of the calls credited to that day, at most the work of the day, none above 5:00 h together (planner).
- The day of a call is the day or days it is credited to (22:00 rule); the day a call starts at or after 22:00 is a normal day (planner).
- A call reaching over 22:00 counts on the later day only with the part after 22:00.
- The list shows from the balance day of the running week on and for finished weeks, while not fully booked (planner).
- Of equally short full days the later one is dropped first.
- Without crediting there are no days with a call.
- A Gleittag is an absence like any other: its work goes into the balance, so a call there is estimated up to the full target. This raises the estimate compared with 0018.
- The „Abweichung“ sensors keep the exact difference.
- With nothing to say at the reminder time the week is not marked as sent; the message comes that day as soon as there is something (planner); open hours count from 5 minutes on (0023).
- The reminder day is the balance day; a week with every day absent gets none (planner).
- Work before an alarm within 15 minutes of the target is a full day; no entry under 5 minutes (planner).
- A call that began the evening before caps the work before a later call at the target less the calls that began the evening before, also instead of a full day; if those last more than 5:00 h, the day has no entry (planner). Five hours and alarms are compared with exact durations.
- Entries stay for a week booked more than 15 minutes too high (planner).
- A tap on an older reminder neither clears nor replaces a newer one.
- The reminder event keeps its old fields.
