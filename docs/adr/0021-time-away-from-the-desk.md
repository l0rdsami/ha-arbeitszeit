# 0021. Time away from the desk

- Status: Accepted
- Date: 2026-12-27

Time away was lost or counted without the user being told. The user approved the three changes; points marked „planner“ were decided by the planner session, the rest by the implementation. No threshold changed. Amends 0012.

## Decision
- A PC that becomes active while the away question is out still ends the session (user), and the absence until then gets the normal break question (user). It counts as work unanswered, and it replaces an older unanswered break like a desk return does. A PC that was active before the question went out changes nothing.
- After a session ended by the unanswered away question, the next work start of the same day asks whether the time between was work (user). „War Arbeit“ moves the new start back to the old end (planner), open until the end of the day (planner). The question carries both session IDs and is valid only while the old end and the new start are unchanged, so edits and deletions settle it without extra state.
- A laptop that comes into use within two minutes (planner) after the desk became empty starts a session that is away from that moment (user). Both changes must be seen as changes from a known reading; a restart forgets them. If such a session ends unanswered it has no length and is dropped, and the gap question starts at that moment, or at the earlier unanswered end if one is still waiting.

- Entering work or an Einsatz inside the gap ends the question, because "not counted" would then be wrong. An old „War Arbeit“ tap still explains the overlap (planner).
- Discarding a false start hands the gap on to the next start of the day; undoing the discard gives it back (planner).
- The PC decides first: while its 30 seconds run, an unanswered question does not end the session. The laptop starts nothing if the PC was in use when it came on (planner).

## Deliberately not
Where the laptop is only seen by its power draw, „in use“ follows the two-minute power window, so the walked-off start will rarely apply there.
