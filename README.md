# ha-arbeitszeit

Home Assistant custom integration "Arbeitszeit": work-time tracking with automatic detection, on-call (Einsatz) crediting and a time account.

Work in progress. See the repository's pull requests for status.

## Calendar view

With the option „Kalenderansicht“ (on by default) the sessions appear in `calendar.arbeitszeit` and can be edited there. HA's calendar `end` trigger cannot detect that work has ended (a running session has no end, and a stop is not seen by the trigger's polling), so do not build automations on it. Use the `arbeitszeit_stopped` event instead (planned with the live mode).
