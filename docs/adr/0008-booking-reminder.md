# 0008. Booking reminder

2026-12-16, rewritten 2027-01-02

- One check runs on every update signal. Nothing is scheduled, so a restart, a changed option or a changed absence needs no special case.
- The week counts as sent before the message goes out: a crash loses a reminder instead of sending it twice.
- It is sent only on the local day it is due. The Friday fallback covers downtime on purpose.
- It starts only once Home Assistant has started, because notification targets such as `mobile_app` are not set up before.
- Known and accepted, not to be "fixed": a failed disk write that Home Assistant only logs, a tick that sees an edit whose save is still pending, no retry after a failed notify call, a reminder at startup before the holidays of that year were loaded.
