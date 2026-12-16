# 0009. CSV export

- Status: Accepted
- Date: 2026-12-16

## Decision
- The file is written into the folder `arbeitszeit` of the local media directory, never under `/config/www`, which is served without a login. Home Assistant's media browser and its `/media` view serve only audio, video and images, so a CSV cannot be opened there; the panel downloads it instead through an authenticated view of the integration at `/api/arbeitszeit/export/<name>`. The panel command `arbeitszeit/export` creates the file and returns a path signed for 60 seconds, so the browser can download it without a header. The view serves only names of the form `arbeitszeit_<from>_<to>.csv` and refuses everything else, so no path leaves the folder.
- Every figure comes from the ledger. `Ledger.export_days` returns the day figures plus the first start, the last end, the deducted breaks and the running balance of each day, computed in one pass from the closing balance before the first day; calling `closing_balance` per row would take quadratic time for a year. A session over midnight is cut at midnight, and the end of the first day shows 24:00.
- A Bürotag shows its home-office hours as worked and as Ist, has an empty Differenz and does not move the balance, as in the ledger. Abweichung is booked minus tracked, as in the panel; days without a booking have empty cells.
- The range is cut to the balance start and to today. Nothing is written when nothing is left. The file name carries the cut range.
- The monthly report writes the file of the last month after its sent state is saved and before the event fires. A failed write is logged and the event goes out without `csv_path`; the report is never held back or sent twice because of it.
