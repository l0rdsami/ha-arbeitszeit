# 0025. Detection runs only when something can change

2026-12-27

- Every reading used to plan a further run, and every run stored a sample, so the runs kept each other alive about once a second. Now only `Evaluation.next_at` is planned, besides the tick every minute.
- `desk_due` does not take part in comparing snapshots: it changes many times a day and is not worth a save or a refresh.
- Accepted: the running hours in the sensors can be up to a minute behind. Recorded times are exact.
