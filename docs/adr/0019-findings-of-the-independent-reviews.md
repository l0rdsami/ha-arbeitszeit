# 0019. Findings of the independent reviews of 1.3.0

- Status: Accepted
- Date: 2026-12-27

Three reviewers without project history looked at 1.3.0. The user was told the proposed fixes on 2026-12-26 and did not object. Points marked „user“ were decided by them, „planner“ by the planner session, the rest were proposed with the fixes. Amends 0018.

## Decision
- The hours worked at home lead the week: worked, booked and what is left. The week with Einsatz against the target stands below, and only the part that is an estimate is called one. A day's figure is its work, with the Einsatz below (planner). The total names its last day and also lists weeks booked too high.
- Each open Einsatz has two steps (user): form open, then handed in with the day of the tap. It is one optional date on the Einsatz and changes no figure. The monthly report names the two separately.
- Open Einsätze take one line that unfolds. After an answer the row stays with „Rückgängig“ until the list is folded or the panel left.
- A wrong Einsatz start must not lose work: finished work that ended before the alarm is never cut or deleted automatically, and a running session that began after the edited start is cut at the alarm.
- An Einsatz entered or changed by hand over recorded work, or the reverse, asks first whether to cut the work. Services cut only with `cut_work`.
- Only what the question showed is cut; a change in between asks again. An open break split by the cut stays one question. Confirming over recorded work asks the same. Nothing under a minute counts as overlap or remains as a piece.
- The open list saves only if the Einsatz is still as shown, so „Rückgängig“ restores real values.
- A detected start moves behind work already entered, so nothing counts twice.
- Work longer than 12 hours entered by hand asks once. The end day returns to the start day when the end is after the start again, unless it was picked.

## Not decided by the user
- Only confirmed Einsätze take part in the overlap question, because an unconfirmed one can still be removed after 24 hours.
- Work that would be cut away completely is refused instead of saved as nothing.
- Running work cut while they are already away ends when they left.
- A hand-in day in the future is refused. Setting it confirms nothing.

## Deliberately not
„Stoppen“ while away, adding breaks, another time for the reminder, removing or pushing unconfirmed Einsätze differently, an immediate break switch and Home Assistant's button colour.
