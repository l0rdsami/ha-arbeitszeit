# 0017. One booked total per week, fewer ways

2026-12-26, decided by the user unless marked

- The hours typed into the company system per day are not exact; only the weekly total has to match. Form blueprints, calendar editing and booking per day were second ways to do what the panel does, and are gone.
- „Woche gebucht“ stores the totals the message showed. If one was changed meanwhile, nothing is overwritten.
- Bookings per day of older versions are added up by the decoder when loaded.
- The services have new names (`book_week`, `delete_week_booking`), so that an old automation fails instead of storing a wrong total (planner).
- A form field shows the stored total or is empty, never the recorded hours (planner): a prefilled total would replace a deliberately different one, and saving last week on a Monday would also book this week's first hours.
