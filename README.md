# ha-arbeitszeit

Home Assistant custom integration "Arbeitszeit": work-time tracking with automatic detection, on-call (Einsatz) crediting and a time account.

Work in progress. See the repository's pull requests for status.

## Calendar view

With the option „Kalenderansicht“ (on by default) the sessions appear in `calendar.arbeitszeit` and can be edited there. HA's calendar `end` trigger cannot detect that work has ended (a running session has no end, and a stop is not seen by the trigger's polling), so do not build automations on it. Use the `arbeitszeit_stopped` event instead.

## Urlaub per Mail

Leite eine ganztägige Outlook-Einladung „Urlaub“ an ein eigenes Postfach weiter, das in Home Assistant als IMAP-Eintrag eingerichtet ist. Der Automations-Blueprint `blueprints/automation/urlaub_mail_importieren.yaml` liest den Kalenderteil der Mail und ruft `arbeitszeit.import_absence_mail` auf: Die Einladung (UID) bucht Urlaub für ihre Tage, eine höhere Versionsnummer (SEQUENCE) ersetzt ihn, eine Absage entfernt ihn. Wochenenden und Feiertage werden wie bei `add_absence` übersprungen. Ist die Art unklar (anderer Titel, Termin mit Uhrzeit) oder kollidiert der Urlaub mit einem anderen Eintrag, bleibt die Mail ungelesen, nichts wird gespeichert und eine Mitteilung in Home Assistant sagt, was zu tun ist. Daten der Teilnehmer werden nie gespeichert.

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

## Lovelace-Karten

Dieselbe Datei bringt fünf Karten mit (`arbeitszeit-summary`, `-week`, `-sessions`,
`-reviews`, `-detection`); sie sind im Karten-Dialog auswählbar und brauchen keine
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

Dasselbe Bundle liefert später auch die Lovelace-Karten.

## Schattenwoche: Prüf-Benachrichtigung

Im Schattenmodus (Standard) sind erkannte Sitzungen nur Vorschläge. Arbeitszeit fragt nach jeder erkannten Sitzung selbst aufs Handy, ganz ohne Automatisierung:

- **Optionen → Benachrichtigungen**: ein Benachrichtigungs-Skript (Standard: `script.notify_people`) und die Personen wählen, die es bekommen (Standard: die konfigurierte Person). Alle Benachrichtigungen laufen über dieses Skript, es bekommt die Variablen `persons`, `title`, `message` und `data`; Geräte änderst du so an einer Stelle. Stelle das Skript auf `mode: queued` (z. B. `max: 10`): Läuft es im Modus `single`, wirft Home Assistant einen zweiten Aufruf weg, der gleichzeitig von einer anderen Automatisierung kommt, und meldet trotzdem Erfolg. Mit einem Skript sind die Benachrichtigungen an (Schalter „Benachrichtigungen“); ohne Skript wird nichts aufs Handy geschickt, und Hinweise zur Erkennung (z. B. „Grundlast geändert“) erscheinen als Benachrichtigung in Home Assistant. Ist der Schalter „Benachrichtigungen“ aus, erscheinen Hinweise zur Erkennung weiterhin als Benachrichtigung in Home Assistant (nichts geht ans Handy). Einstellungen aus älteren Versionen (`notify_targets`) werden übernommen, wenn `script.notify_people` existiert. Die Frage hat „Stimmt“, „Stimmt nicht“ und „Korrigieren“. Die Integration beantwortet die Taps selbst und räumt die Frage vom Handy, sobald die Sitzung geprüft ist (auch per Formular, Dashboard oder Dienstaufruf). Lehnt sie eine Antwort ab (z. B. wegen einer Überschneidung), meldet das Skript „Nicht übernommen: …“ und die Frage bleibt.
- **„Korrigieren“** öffnet das Skript aus dem Blueprint `blueprints/script/erkennung_korrigieren.yaml`, wenn du es bei den Benachrichtigungen als „Korrektur-Formular“ wählst. Beginn und Ende leer lassen heißt: erkannte Zeit behalten. Ist genau eine Prüfung offen, gilt sie; bei mehreren rät das Formular nicht, sondern listet sie (Kennung ins Feld „Sitzung“). Ohne Formular öffnet „Korrigieren“ den Aktionen-Tester (`/developer-tools/action`), dort lässt sich `arbeitszeit.review_shadow` mit `decision: correct` ausführen.
- `blueprints/automation/erkennung_pruefen.yaml` ist nur noch eine Alternative für Leute, die die Frage selbst bauen wollen. Wer ihn zusätzlich zu den eingebauten Benachrichtigungen nutzt, bekommt jede Frage doppelt: dann die eingebauten ausschalten.

## Live-Modus

Unter „Erkennung → Einstellungen“ wählst du den Modus „Live“. Dann zählt eine erkannte Sitzung sofort als echte Sitzung, ohne Prüfung; die Prüf-Fragen des Schattenmodus entfallen. Statt dessen fragt Arbeitszeit während der Sitzung, ebenfalls über das Benachrichtigungs-Skript:

- **Laufende Sitzung** (Tag `arbeitszeit_session`): bleibt am Handy stehen, mit Stoppuhr ab Beginn, Kanal „Arbeitszeit“ (leise). Aktionen: „Stoppen“ und „Stimmt nicht“ (verwirft die Sitzung, sie wird als Fehlerkennung protokolliert).
- **Frage beim Verlassen des Schreibtischs** (Tag `arbeitszeit_frage`): „Als ich gegangen bin (10:05)“, „Jetzt“, „Weiterarbeiten“. Kommst du zurück, ersetzt die Pausenfrage („Pause 10:05–10:45 (40 min) abziehen?“, „Ja, abziehen“ / „Nein, war Arbeit“) die Frage. Ohne Antwort endet die Sitzung nach der Wartezeit zum Zeitpunkt des Weggehens.
- Eine Frage, die auf irgendeinem Weg erledigt ist (Tap, Dienst, Dashboard, Zeitablauf, PC-Wechsel, Neustart), verschwindet vom Handy. Eine abgelehnte oder zu späte Antwort meldet „Nicht übernommen: …“.
- Die Dienste `arbeitszeit.start`, `stop`, `discard_current`, der Schalter „Tracking“ und der Knopf „Jetzt stoppen“ laufen im Live-Modus über dieselbe Zustandsmaschine: Die automatischen Stopps gelten auch für eine von Hand gestartete Sitzung, und nach einem Stopp startet erst eine neue Sitzung, wenn die Erkennung einmal sicher „nicht am Platz“ gemeldet hat (ein unbekannter Sensorwert zählt nicht).

**Moduswechsel bei laufender Sitzung** (nichts geht verloren, nichts wird doppelt): Schatten → Live übernimmt die laufende erkannte Sitzung als echte, mit Beginn und Kennung unverändert; eine im Schattenmodus von Hand gestartete echte Sitzung übernimmt die Zustandsmaschine ebenfalls. Live → Schatten beendet nichts: Die laufende echte Sitzung läuft weiter und endet als echte Sitzung (ohne Prüfung); erst neue Erkennungen sind Vorschläge. Bereits offene Prüfungen bleiben beantwortbar.

In den Optionen unter „Erkennung“: Einstellungen (Modus, fixierte Grundwerte), „Neu einlernen“ (PC-Hardware oder Monitore) und „Laptop-Eingang einlernen“. Die Wartezeiten stehen unter „Verhalten“.
