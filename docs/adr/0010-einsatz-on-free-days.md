# 0010. Einsatz on free days, one Einsatz push

2026-12-26

- „Einsatz erkannt“ and „Einsatz beendet“ are not sent, because an automation of the user already announces the alarm. The bus events stay.
- „Einsatz läuft noch?“ stays. Home Assistant restores helpers only from a periodic save, so after a crash the user's automation can forget a running Einsatz, and Arbeitszeit is the only one that notices.
- An Einsatz on free days leaves no record unless the user marked it. This is decided once, when it ends. Absences changed later do not bring it back, and stored sessions are not migrated.
- It stays in the tracker snapshot until its normal expiry, so a later `confirm_einsatz` succeeds and finds nothing to confirm.
