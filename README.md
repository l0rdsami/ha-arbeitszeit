# ha-arbeitszeit

Home Assistant custom integration "Arbeitszeit": work-time tracking with automatic detection, on-call (Einsatz) crediting and a time account.

Work in progress. See the repository's pull requests for status.

## Calendar view

With the option „Kalenderansicht“ (on by default) the sessions appear in `calendar.arbeitszeit` and can be edited there. HA's calendar `end` trigger cannot detect that work has ended (a running session has no end, and a stop is not seen by the trigger's polling), so do not build automations on it. Use the `arbeitszeit_stopped` event instead; it fires only when detection ends the session or it is stopped while detection runs. A stop without detection fires no event.

## Urlaub per Mail

Leite eine ganztägige Outlook-Einladung „Urlaub“ an ein eigenes Postfach weiter, das in Home Assistant als IMAP-Eintrag eingerichtet ist. Der Automations-Blueprint `blueprints/automation/urlaub_mail_importieren.yaml` liest den Kalenderteil der Mail und ruft `arbeitszeit.import_absence_mail` auf: Die Einladung (UID) bucht Urlaub für ihre Tage, eine höhere Versionsnummer (SEQUENCE) ersetzt ihn, eine Absage entfernt ihn. Wochenenden und Feiertage werden wie bei `add_absence` übersprungen. Ist die Art unklar (anderer Titel, Termin mit Uhrzeit) oder kollidiert der Urlaub mit einem anderen Eintrag, bleibt die Mail ungelesen, nichts wird gespeichert und eine Mitteilung in Home Assistant sagt, was zu tun ist. Daten der Teilnehmer werden nie gespeichert.

## Formulare (Script-Blueprints)

Unter `blueprints/script/` liegen sechs Formulare: Abwesenheit eintragen, Sitzung nachtragen, Sitzung korrigieren, Saldo-Korrektur, Gebuchte Stunden und Einsatz bearbeiten. In Home Assistant unter Einstellungen → Automatisierungen & Szenen → Blueprints über die GitHub-URL der Datei importieren; der Blueprint Updater hält sie über ihre `source_url` aktuell, dann aus jedem Blueprint ein Skript anlegen und als Button ins Dashboard setzen.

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

## Lovelace-Karten

Dieselbe Datei bringt vier Karten mit (`arbeitszeit-summary`, `-week`, `-sessions`,
`-detection`); sie sind im Karten-Dialog auswählbar und brauchen keine
manuelle Ressource. Alle laden bei Änderungen sofort nach; die Erkennungs-Karte
(Messwerte ändern sich ständig) aktualisiert sich alle 60 s.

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

## Benachrichtigungen

Unter **Optionen → Benachrichtigungen** wählst du ein Benachrichtigungs-Skript (Standard: `script.notify_people`) und die Personen, die es bekommen (Standard: die konfigurierte Person). Alle Benachrichtigungen laufen über dieses Skript, es bekommt die Variablen `persons`, `title`, `message` und `data`; Geräte änderst du so an einer Stelle. Stelle das Skript auf `mode: queued` (z. B. `max: 10`): Läuft es im Modus `single`, wirft Home Assistant einen zweiten Aufruf weg, der gleichzeitig von einer anderen Automatisierung kommt, und meldet trotzdem Erfolg. Ohne Skript oder mit ausgeschaltetem Schalter „Benachrichtigungen“ geht nichts ans Handy, und Hinweise zur Erkennung (z. B. „Grundlast geändert“) erscheinen als Benachrichtigung in Home Assistant.

Eine erkannte Sitzung zählt sofort als echte Sitzung. Arbeitszeit fragt während der Sitzung:

- **Laufende Sitzung** (Tag `arbeitszeit_session`): bleibt am Handy stehen, mit Stoppuhr ab Beginn, Kanal „Arbeitszeit“ (leise). Aktionen: „Stoppen“ und „Stimmt nicht“ (verwirft die Sitzung, sie wird als Fehlerkennung protokolliert).
- **Frage beim Verlassen des Schreibtischs** (Tag `arbeitszeit_frage`): „Als ich gegangen bin (10:05)“, „Jetzt“, „Weiterarbeiten“. Kommst du zurück, ersetzt die Pausenfrage („Pause 10:05–10:45 (40 min) abziehen?“, „Ja, abziehen“ / „Nein, war Arbeit“) die Frage. Ohne Antwort endet die Sitzung nach der Wartezeit zum Zeitpunkt des Weggehens.
- Eine Frage, die auf irgendeinem Weg erledigt ist (Tap, Dienst, Dashboard, Zeitablauf, PC-Wechsel, Neustart), verschwindet vom Handy. Eine abgelehnte oder zu späte Antwort meldet „Nicht übernommen: …“.
- Die Dienste `arbeitszeit.start`, `stop`, `discard_current`, der Schalter „Tracking“ und der Knopf „Jetzt stoppen“ laufen über dieselbe Zustandsmaschine: Die automatischen Stopps gelten auch für eine von Hand gestartete Sitzung, und nach einem Stopp startet erst eine neue Sitzung, wenn die Erkennung einmal sicher „nicht am Platz“ gemeldet hat (ein unbekannter Sensorwert zählt nicht).

In den Optionen unter „Erkennung“: Einstellungen (fixierte Grundwerte), „Neu einlernen“ (PC-Hardware oder Monitore) und „Laptop-Eingang einlernen“. Die Wartezeiten stehen unter „Verhalten“.

## Entwicklung

```bash
.venv/bin/pytest                      # alles, ein Worker pro Kern
.venv/bin/pytest -n0 tests/core       # ein Prozess (pdb, einzelner Test)
.venv/bin/pytest tests/core -p no:homeassistant   # die reine Stufe ohne Home Assistant
.venv/bin/pytest -m "not ha"          # ohne die Integrationstests unter tests/ha
.venv/bin/python scripts/check_comments.py
```

`pre-commit install` richtet die Hooks ein. Vor dem Push laufen Lint, die Kommentar-Prüfung und die reine Stufe der Tests; CI führt alles aus. Im Code gibt es keine Kommentare: Entscheidungen stehen in [`docs/adr`](docs/adr/README.md).
