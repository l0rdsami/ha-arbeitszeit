# 0022. Look back: a year at a glance

- Status: Accepted
- Date: 2026-12-27

## Context
Looking back at past weeks was poor. The question is: is every week entered, and if not, which one? The user chose one tile per week over a list (needs scrolling) and bars (no words, too small to tap). Points marked „user“ were decided by them; all others were not.

## Decision
- A year on one phone screen, one tile per week, a month per row (user).
- A week belongs to the month of its Friday, the day it is entered (planner). No target anywhere (0018).
- A tile opens the normal week view with its booking form, not a second copy (planner). A finished week there keeps its figures.
- A credit counts as missing once the form is not handed in, or 14 days after handing in (planner; the user says credits take about a week).
- The `arbeitszeit/overview` command uses the ledger's figures; nothing is stored. The week answer says `lookback`, so a panel loaded before the restart hides the button.
- Left out: accepting an intended difference, suggested entries, a chart, targets, tapping a month. Removing the `⋯` menu, CSV, monthly message and „Insgesamt gebucht“ is the user's decision and still open.

## Not decided by the user
Decided by the implementer:
- The running week is never open, also not for an Einsatz in it; it is still in the open calls of the panel.
- A call belongs to the week it started in, at the earliest the week of the start date. An unconfirmed call does not count.
- A week off is named by its absence, „frei“ with several kinds or only holidays.
- Month and year hours include the running week.
- The overview stays in the page while a week is open, so typed input and the scroll position survive. A tile of another week with unsaved input shows the current week and „Erst speichern oder abbrechen.“
