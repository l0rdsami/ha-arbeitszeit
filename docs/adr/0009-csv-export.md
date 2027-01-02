# 0009. CSV export

2026-12-16

- The file goes into the local media directory, never under `/config/www`, which is served without a login. Home Assistant's media browser serves only audio, video and images, so the panel downloads the CSV through an own authenticated view.
- `Cache-Control: no-store`, because a proxy such as Cloudflare caches `.csv` by default and could serve the file after the signature has expired.
- Accepted: time zones whose clock change crosses midnight are not handled.
