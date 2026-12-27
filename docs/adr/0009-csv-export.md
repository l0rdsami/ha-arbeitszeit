# 0009. CSV export

[0024](0024-removals.md) supersedes the decision about automatic monthly file and report link.

- Status: Accepted
- Date: 2026-12-16

## Decision
(Partly replaced by 0018: no running balance, no Differenz, Büro, Soll or Korrektur columns.)

- The file is written into the folder `arbeitszeit` of the local media directory, never under `/config/www`, which is served without a login. Home Assistant's media browser and its `/media` view serve only audio, video and images, so a CSV cannot be opened there; the panel downloads it instead through an authenticated view of the integration at `/api/arbeitszeit/export/<name>`. The panel command `arbeitszeit/export` creates the file and returns a path signed for 60 seconds, so the browser can download it without a header. The response is sent with `Cache-Control: no-store`: a proxy such as Cloudflare caches `.csv` files by default and could otherwise serve the file after the signature has expired. The view serves only names of the form `arbeitszeit_<from>_<to>.csv` and refuses everything else, so no path leaves the folder.
- Every figure comes from the ledger. `Ledger.export_days` returns the day figures plus the first start, the last end, the deducted breaks and the running balance of each day, computed in one pass from the closing balance before the first day; calling `closing_balance` per row would take quadratic time for a year. A session over midnight is cut at midnight, and the end of the first day shows 24:00.
- A Bürotag shows its home-office hours as worked and as Ist, has an empty Differenz and does not move the balance, as in the ledger. Abweichung is booked minus tracked, as in the panel; days without a booking have empty cells.
- The range is cut to the balance start and to today. Nothing is written when nothing is left. The file name carries the cut range.
- Each write goes to its own temporary file in the same folder and is then renamed over the target, so two exports of one period never share a file and a reader never sees a half-written CSV; a failed write removes its temporary file.
- The monthly report writes the file of the last month first, then saves its sent state, then fires the event. A slow or cancelled write (a reload in between) therefore loses nothing, because nothing is marked sent yet. A failed write is logged and the event goes out without `csv_path`; the report is still sent at most once.
- A reporter that was stopped (the entry was unloaded or reloaded) while its file was being written returns without saving or firing: the new reporter delivers, and the old task must not overwrite newer data in the store or send the report twice.
- A deducted break counts only for the part inside its session, so shortening a session never subtracts a break that now lies outside it, and the stored break comes back into effect if the session is edited back.
- The ledger index lists a session under every local day it can count for. Time zones whose clock change crosses midnight are not handled specially; this is accepted.
- Ende is empty while a work session is running on that day; the hours so far still count.
