# 0003. Unknown readings and restarts

2026-12-13

- Sensors drop out, and Home Assistant restarts while a session runs. Neither may start, stop or move a session. An unknown reading is never a "no": a change that "simplifies" unknown into false breaks this.
- Not configured is not unknown: an amp that was not picked is off, a picked one that is missing is unknown.
- After a restart the run of the alarm automation is gone, so a helper reading "off" is not the end of a call. The user is asked instead.
