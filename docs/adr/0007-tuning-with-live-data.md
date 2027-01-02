# 0007. Tuning with live data

2026-12-15

- The desk sensor drops out many times a day, usually for seconds (one live day: 129 dropouts under 10 s and 44 between 10 and 60 s while working). A filter in `evaluate` handles this in front of every tracker rule. An earlier smoothing that moved `away_since`, timers and questions was dropped.
- The start of an absence is the sensor's `last_changed`, so a reload needs no stored state. After a Home Assistant restart within the first minute of an absence it counts from the restart. If the event loop stalls until the desk is occupied again, the absence is not counted.
- The fallback threshold for a running PC stays the midpoint of two percentiles. The few low readings of a PC in use come from the two-minute window at wake and sleep edges, which no threshold separates.
- Defaults are not treated as measured loads: that could give a negative base or monitor load, and an idle desk could start a session.
- An unanswered break counts as work (user, 2026-12-14 and 2026-12-26), because they dismiss questions while working on the work phone away from the desk.
- After „Weiterarbeiten“ a single reading while walking past must not end the hold, or the same question comes back five minutes later. A return that is due counts even when it is processed late: one extra question is better than a session that runs on unnoticed.
- A question whose timer fell due during downtime keeps its original deadline. A window counted from the processing could keep a forgotten session open overnight.
- A restart inside the office zone can cost up to about five minutes of zone time.
- A quoted-printable calendar part is decoded only when the mail declares it. Sniffing cannot tell it from plain text with an equals sign, such as `VALUE=DATE`.
