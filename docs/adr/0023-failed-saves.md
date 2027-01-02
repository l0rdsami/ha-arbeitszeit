# 0023. Failed saves

2026-12-27

- A failed save can take effect late: an `OSError` from creating the storage folder reaches us after the wait, when other changes may have happened. If nothing else changed, the change is taken back and the user sees the error. Otherwise everything stays and is written again shortly after, and only the log mentions it (planner).
- Tried and dropped: taking back only the failed change by comparing states. Two reviews found hours counted twice, sessions without length and questions for deleted sessions, because a part taken back need not fit the changes made since.
