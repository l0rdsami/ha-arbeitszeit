# 0025. Detection runs only when something can change

- Date: 2026-12-27
- Status: Accepted

Every power reading planned a further run for the moment it left the two minute window, and every run stored another sample. The runs kept each other alive, so a desk with frequent readings was evaluated about once a second. Each run also saved and refreshed all figures when only `desk_due` had moved, which a desk sensor does many times a day (0007).

## Decision
- A power sample is stored only when the value changes. The minimum of the window stays the same.
- `Evaluation.next_at` names the next moment at which the result can change without a new reading: the desk filter, the KVM debounce or a sample leaving the window. Only that moment is planned, besides the tick every minute.
- Samples later than the current moment are dropped. After the clock was set back, an unchanged reading would otherwise not be stored and the power would stay unknown.
- Every action of the user is followed by one run, so that a break or the end at the private PC starts with the action and not with the next tick. A session started by hand while the private PC is in use ends after the PC delay and stays as an entry of that length (30 seconds), as every short session started by hand does.
- `desk_due` does not take part in comparing snapshots. It is derived from the current reading, so it is not worth a save or a refresh of its own.

## Not decided by the user
- The running hours in the sensors no longer move along with every power reading. They follow the tick, so they can be up to a minute behind. Recorded times are exact as before.
- When a monitor disappears from its sensor, a change that used to be seen by chance at one of the many runs can be seen up to a minute later, at the tick. None is missed.
