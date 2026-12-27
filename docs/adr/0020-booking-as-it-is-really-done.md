# 0020. Booking as it is really done

- Status: Accepted
- Date: 2026-12-27

The company system takes "Ganztägige Mobilarbeit" and, on the balance day, "Anteilige Mobilarbeit"; only the week's hours have to match. Points marked „user“ were decided by them; all others were not. Amends 0017 and 0018.

## Decision
- The week names the entries to make (user): full days with the day's target, on a day with a call only the work before it, the rest on Friday.
- A booking within 15 minutes of the week counts as complete everywhere; without a booking the week stays open (user). "x von y" keeps exact figures.
- On a home day an open Einsatz is estimated up to the target minus what is entered for that day (user).
- The weekly message goes out on Friday 10:00 on purpose and is tapped when the day ends, so „Woche gebucht“ stores the hours at the tap. It is not resent or updated (user).

## Not decided by the user
- If Friday is absent or a holiday, the balance moves to the last earlier day that is not (planner).
- The day of a call is the day or days it is credited to (22:00 rule), so after a call at 23:33 the next day has nothing before it. A question to the user is still open (planner).
- The list shows from the balance day of the running week on and for finished weeks, while not fully booked (planner).
- Of equally short full days the later one is dropped first.
- Without crediting there are no days with a call.
- A Gleittag is an absence like any other: its work goes into the balance, so a call there is estimated up to the full target. This raises the estimate compared with 0018.
- The „Abweichung“ sensors keep the exact difference.
- The message is left out entirely when there is nothing to book and nothing open, and then not sent later that week.
- The reminder event keeps its old fields.
