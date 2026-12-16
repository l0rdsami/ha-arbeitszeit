# 0004. Every notification goes through the notify script

- Status: Accepted
- Date: 2026-12-13 (recorded from inline comments)

## Decision
- Notifications are sent only through the configured script (`script.notify_people` is only suggested and counts once the options page was submitted with a script), never through `notify.*`. It receives `persons`, `title`, `message` and `data`.
- The script is called as its own service, `script.<config key>`, with `blocking=True`. The config key comes from the registry's `unique_id`, so a renamed entity still works. `script.turn_on` would return as soon as the run started, and a script in mode `single` silently drops a second run.
- One lock serialises every send of the integration, with a timeout.
- A clear is an entry task: an unload waits for it instead of cancelling it, which would leave an answered question on the phone.
- The stop question and the break question share one tag. When the stop question is settled while an older break is still open, that break is asked again.
- The panel subscribes to the data-changed signal only. The detection signal fires on every reading and would reload the panel all the time.

## Consequences
Devices are changed in one place, the script. Without a script, or with notifications switched off, nothing is sent at all: no persistent notification replaces it. Vacation-mail notices and the receipts of the form blueprints use the same script, with their own tags.
