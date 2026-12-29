# 0026. Fewer figures

- Date: 2026-12-29
- Status: Accepted

The user chose to remove what is not used any more.

## Decision
- The line "Insgesamt gebucht" below the current week and its list of open weeks are gone. The look back (0022) shows which weeks are open, and the user wants no total beyond the week (0018).
- Nine entities are gone: target today, Einsatz today, credited Einsatz today, week overview, both booked differences, base load, sleep load and the start condition. No automation, script or dashboard used them. Their registry entries are removed at the next start. The sensor "Heute" keeps the target and the credit of the day as attributes, and the diagnostics keep the learned loads.
- Elements are defined as soon as the bundle is loaded, which supersedes 0015. Only the panel loads the bundle, and Home Assistant opens a panel after its own element registry is in place. An element that is already defined is kept, because a page that stays open over an update loads the new bundle next to the old one. That page still runs the old code and stays at "Lädt …" until it is reloaded; the user accepts that (0024).
- Status, today, week, month, detection, laptop work, the tracking switch and the stop button stay.
