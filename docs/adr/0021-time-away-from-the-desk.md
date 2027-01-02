# 0021. Time away from the desk

2026-12-27

Time away was lost or counted without the user being told. They approved the three changes:

- A PC that becomes active during the away question ends the session, and the absence gets the normal break question.
- After a session ended by the unanswered question, the next start of the same day asks whether the time between was work.
- A laptop that comes into use within two minutes after the desk became empty starts a session that is away from that moment.

- The question names only times that are not counted yet, and is replaced silently when they change, so a tap never counts more than it names. Ending the question at the first entry in between was tried and hid the rest of the time.
- Accepted: where the laptop is only seen by its power draw, „in use“ lags by the two-minute window, so the third case will rarely apply.
