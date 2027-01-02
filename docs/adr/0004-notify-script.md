# 0004. Every notification goes through the notify script

2026-12-13

- Never `notify.*`: devices are changed in one place, the script. Without a script nothing is sent, and no persistent notification replaces it.
- The script is called as its own service with `blocking=True`. `script.turn_on` would return as soon as the run started, and a script in mode `single` silently drops a second run.
- A clear is an entry task: cancelling it at an unload would leave an answered question on the phone.
- The panel subscribes to the data-changed signal only. The detection signal fires on every reading and would reload the panel all the time.
