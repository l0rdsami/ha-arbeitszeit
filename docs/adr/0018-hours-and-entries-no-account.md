# 0018. Hours worked and hours entered, no account

- Status: Accepted
- Date: 2026-12-26

Replaces the Saldo, office hours and difference parts of 0008, 0009, 0013, 0014, 0016 and 0017. All points were decided by the user on 2026-12-26 unless listed under „Not decided by the user“.

## Context
Tracking the actual working hours is the employer's job. The user only wants the hours worked at home and the hours entered into the company system. Comparing with the target is fine for the week, not for the month, the year or in total.

## Decision
- Office hours are removed: the day menu entry, `office_minutes`, the services, the phone question, the CSV column. The automatic Bürotag from the zone, entering one by hand and ADR 0010 stay. A Bürotag has target 0.
- The Saldo is removed with its sensors, starting balance, reset and corrections. The start date stays, with its stored value.
- Day rows show hours only. The week shows hours of target and the booked line. The month shows hours, absences, open calls and the weeks not fully entered. There is no target or difference for the month.
- A Gleittag no longer adds to the week's target. Hours worked then still count, and an Einsatz on it is credited up to the normal target of the day, never free.
- Stored office hours, corrections, a starting balance and a pending office question are ignored and dropped at the next save (0002). Sessions, breaks, absences, week totals and the start date stay unchanged.

## Not decided by the user
Decided by the planner session:
- One number for hours worked everywhere: recorded work plus credited Einsatz, home work on a Bürotag included.
- The month lists the finished weeks from the start date on that touch it and have less entered than recorded, each with its open hours.
- The month sensor counts from the start date, like the monthly report, so both agree in the start month.
- The total in the panel is recorded minus booked, net over all finished weeks from the start date on; a week without a total counts in full, the current week only once it has one. „Abweichung gesamt“ is the same figure as booked minus recorded.
- The week card keeps bars and „x von y“ without a target line per day. The week keeps its target, the day keeps it for „noch“ in the status bar.

Decided by the implementer:
- The target of a Gleittag is 0 everywhere, including „Soll heute“ and the daily event.
- The first week from the start date counts with all its days, as in 0017.
- A tap or reply to an office question sent by an older version does nothing.
- The week card totals always include the Einsatz credit; `show_einsatz` only hides its own bar part.
