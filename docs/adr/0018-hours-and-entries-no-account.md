# 0018. Hours worked and hours entered, no account

[0026](0026-fewer-figures.md) removes the entities „Soll heute“ and „Abweichung“ named here.

- Status: Accepted
- Date: 2026-12-26

Replaces the Saldo, office hours and difference parts of 0008, 0009, 0013, 0014, 0016 and 0017. All points were decided by the user on 2026-12-26 unless listed under „Not decided by the user“.

## Context
Tracking the actual working hours is the employer's job. The user only wants the hours worked at home and the hours entered into the company system. Comparing with the target is fine for the week, not for the month, the year or in total.

## Decision
- Office hours are removed: the day menu entry, `office_minutes`, the services, the phone question, the CSV column. The automatic Bürotag from the zone, entering one by hand and ADR 0010 stay. A Bürotag has target 0.
- The Saldo is removed with its sensors, starting balance, reset and corrections. The start date stays, with its stored value.
- Day rows show hours only. The week shows hours of target and the booked line. The month shows hours, absences, open calls and the weeks not fully booked. There is no target or difference for the month.
- A Gleittag no longer adds to the week's target. Hours worked then still count, and it is never a free day for an Einsatz.
- Stored office hours, corrections, a starting balance and a pending office question are ignored and dropped at the next save (0002). Sessions, breaks, absences, week totals and the start date stay unchanged.

## Amendment after the plan review
Reason (user): they submit a form for every Einsatz, and the credited hours appear in the company system on their own, a week or so later. So the tool shows what is still outstanding and must not ask to book these hours. Replaces the crediting parts of 0010 (consequences only), 0013 and the estimate rules of 0003, 0008, 0014 and 0017.

- Every ended, confirmed Einsatz from the start date on, on any day, stays open until employer hours are stored (0 too) or `no_credit` is set. Removing the hours opens it again.
- While open it counts as an estimate that is always marked (user): on a home day up to the day's target at most, on a Bürotag the full duration. Everything from 22:00 on counts for the next day, whatever the start time; the user states this is German law, not a rule of the employer. So the estimate of a call across 22:00 is split there. Settled it counts exactly the employer's hours.
- The credit day question, `credit_next_day`, „Anrechnungstag fehlt“ and the limit for very long calls are removed.
- Worked (to book) is work sessions without Einsatz. The week against its target is worked plus Einsatz. The total is booked against worked, with the weeks still short listed.
- ADR 0010 stays as it is, including which days it looks at.

## Not decided by the user
Decided by the planner session:
- On a Gleittag an open call is estimated up to the normal target, on other days without a target as 0. Employer hours of settled calls reduce the room for open ones.
- The employer's figure counts whole on the Einsatz day in which the call ends.
- Storing employer hours confirms an unconfirmed call, so it is not removed after 24 h with the hours, and lifts „Nicht angerechnet“ unless that is set in the same step. More than 24:00 per call is refused; stored values still count.
- More than three open calls fold, oldest first, with their number shown.
- The CSV has „Einsatz geschätzt“. The list of open weeks folds beyond three.
- The month lists the finished weeks from the start date on that touch it and have less booked than worked, each with its open hours.
- The month sensor counts from the start date, like the monthly report, so both agree in the start month.
- A week with too much booked never hides an open one. „Abweichung gesamt“ stays booked minus worked over the same weeks.
- The week card keeps bars and „x von y“ without a target line per day. The week keeps its target, the day keeps it for „noch“ in the status bar.

Decided by the implementer:
- The target of a Gleittag is 0 everywhere, including „Soll heute“ and the daily event.
- The first week from the start date counts with all its days, as in 0017.
- A tap or reply to an office question sent by an older version does nothing.
- An open call belongs to the start date by the Einsatz day in which it ends; a running call is not yet asked.
- The booking reminder names only worked days and hours.
- The panel offers no credit day question of an older backend and leaves out the total where the backend sends none.
- The week card totals always include the Einsatz credit; `show_einsatz` only hides its own bar part.
