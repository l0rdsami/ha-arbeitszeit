# ha-arbeitszeit

Home Assistant custom integration "Arbeitszeit": work-time tracking with automatic detection, on-call (Einsatz) crediting and a time account.

Work in progress. See the repository's pull requests for status.

## Calendar view

With the option „Kalenderansicht“ (on by default) the sessions appear in `calendar.arbeitszeit` and can be edited there. HA's calendar `end` trigger cannot detect that work has ended (a running session has no end, and a stop is not seen by the trigger's polling), so do not build automations on it. Use the `arbeitszeit_stopped` event instead (planned with the live mode).

## Formulare (Script-Blueprints)

Unter `blueprints/script/` liegen sechs Formulare: Abwesenheit eintragen, Sitzung nachtragen, Sitzung korrigieren, Saldo-Korrektur, Gebuchte Stunden und Einsatz bearbeiten. In Home Assistant unter Einstellungen → Automatisierungen & Szenen → Blueprints importieren (oder per Blueprint Updater), dann aus jedem Blueprint ein Skript anlegen und als Button ins Dashboard setzen.

„Sitzung korrigieren“ und „Einsatz bearbeiten“ wirken auf die Sitzung, die in der Auswahl „Sitzung auswählen“ (Entität `select.*`, der Name der Entität-ID hängt von der Sprache ab) gewählt ist: die letzten 14 Tage, neueste zuerst. Dieselbe Auswahl gilt für die Dienste `edit_session`, `delete_session` und `edit_einsatz`, wenn sie ohne `session_id` aufgerufen werden. Nach dem Ändern oder Löschen nennt eine Meldung die betroffene Sitzung.

Tipp: die Auswahl als Entitäten-Karte direkt neben die Buttons der beiden Formulare setzen, damit man vor dem Öffnen des Formulars sieht, welche Sitzung gewählt ist.

## Schattenwoche: Prüf-Benachrichtigung

Im Schattenmodus (Standard) sind erkannte Sitzungen nur Vorschläge. Zwei Blueprints führen durch die Prüfung:

- `blueprints/automation/erkennung_pruefen.yaml` (Automatisierung): schickt nach jeder erkannten Sitzung eine Frage aufs Handy mit „Stimmt“, „Stimmt nicht“ und „Korrigieren“ und gibt die Antwort an `arbeitszeit.review_shadow` weiter. Als „Handy“ den Dienst der Companion-App eintragen, z. B. `notify.mobile_app_mein_handy`, und den Sensor „Offene Prüfungen“ wählen: Daran räumt die Automatisierung die Frage vom Handy, sobald die Sitzung anders geprüft wurde (Formular, Dashboard, Dienstaufruf). Lehnt Arbeitszeit ein „Stimmt“ ab (z. B. wegen einer Überschneidung), meldet das Handy „Nicht übernommen“ und die Frage bleibt für „Korrigieren“.
- `blueprints/script/erkennung_korrigieren.yaml` (Skript): das Formular hinter „Korrigieren“. Beginn und Ende leer lassen heißt: erkannte Zeit behalten. Ist genau eine Prüfung offen, gilt sie; bei mehreren rät das Formular nicht, sondern listet sie (Kennung ins Feld „Sitzung“).

In den Optionen unter „Erkennung“: Einstellungen (Modus, fixierte Grundwerte), „Neu einlernen“ (PC-Hardware oder Monitore) und „Laptop-Eingang einlernen“. Die Wartezeiten stehen unter „Verhalten“.
