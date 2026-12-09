# ha-arbeitszeit

Home Assistant custom integration "Arbeitszeit": work-time tracking with automatic detection, on-call (Einsatz) crediting and a time account.

Work in progress. See the repository's pull requests for status.

## Calendar view

With the option „Kalenderansicht“ (on by default) the sessions appear in `calendar.arbeitszeit` and can be edited there. HA's calendar `end` trigger cannot detect that work has ended (a running session has no end, and a stop is not seen by the trigger's polling), so do not build automations on it. Use the `arbeitszeit_stopped` event instead (planned with the live mode).

## Formulare (Script-Blueprints)

Unter `blueprints/script/` liegen sechs Formulare: Abwesenheit eintragen, Sitzung nachtragen, Sitzung korrigieren, Saldo-Korrektur, Gebuchte Stunden und Einsatz bearbeiten. In Home Assistant unter Einstellungen → Automatisierungen & Szenen → Blueprints importieren (oder per Blueprint Updater), dann aus jedem Blueprint ein Skript anlegen und als Button ins Dashboard setzen.

„Sitzung korrigieren“ und „Einsatz bearbeiten“ wirken auf die Sitzung, die in der Auswahl „Sitzung auswählen“ (Entität `select.*`, der Name der Entität-ID hängt von der Sprache ab) gewählt ist: die letzten 14 Tage, neueste zuerst. Dieselbe Auswahl gilt für die Dienste `edit_session`, `delete_session` und `edit_einsatz`, wenn sie ohne `session_id` aufgerufen werden. Nach dem Ändern oder Löschen nennt eine Meldung die betroffene Sitzung.

Tipp: die Auswahl als Entitäten-Karte direkt neben die Buttons der beiden Formulare setzen, damit man vor dem Öffnen des Formulars sieht, welche Sitzung gewählt ist.

## Seitenleiste „Arbeitszeit“

Die Integration legt einen eigenen Eintrag „Arbeitszeit“ in der Seitenleiste an
(für alle Benutzer sichtbar, auch in der Companion-App). Er zeigt die Woche mit
Sitzungen, Pausen, Einsätzen und Soll/Ist je Tag, mit Wochen-Navigation; Sitzungen
lassen sich direkt bearbeiten und löschen (dieselben Dienste und Prüfungen wie
sonst, Fehler erscheinen an Ort und Stelle). Offene Erkennungs-Rückfragen und
Pausenfragen werden dort beantwortet; die Formular-Skripte (Blueprints oben) öffnen
per Knopf, sobald sie als Skripte angelegt sind.

### Frontend entwickeln

Der Quellcode liegt in `frontend/` (TypeScript + Lit). Das gebaute Bundle
`custom_components/arbeitszeit/frontend/arbeitszeit.js` ist **eingecheckt**, damit
eine Installation über den Marketplace ohne Build-Schritt funktioniert; der
CI-Job `frontend` prüft, dass es zum Quellcode passt.

```bash
cd frontend
npm ci
npm run lint && npm test
npm run build   # schreibt das Bundle; mit einchecken
```

Dasselbe Bundle liefert später auch die Lovelace-Karten.
