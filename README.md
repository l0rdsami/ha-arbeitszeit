# ha-arbeitszeit

Benutzerdefinierte Home-Assistant-Integration „Arbeitszeit“: Arbeitszeiterfassung mit automatischer Erkennung, Anrechnung von Einsätzen und Zeitkonto.

In Entwicklung. Den Stand zeigen die Pull Requests des Repositorys.

## Kalenderansicht

Mit der Option „Kalenderansicht“ (standardmäßig an) erscheinen die Sitzungen in `calendar.arbeitszeit` und lassen sich dort bearbeiten. Der Kalender-Trigger `end` von Home Assistant erkennt das Ende der Arbeit nicht (eine laufende Sitzung hat kein Ende, und einen Stopp sieht die Abfrage des Triggers nicht); baue darauf keine Automatisierungen. Nimm stattdessen das Ereignis `arbeitszeit_stopped`: Es wird nur ausgelöst, wenn die Erkennung die Sitzung beendet oder sie bei laufender Erkennung gestoppt wird. Ein Stopp ohne Erkennung löst kein Ereignis aus.

## Urlaub per Mail

Leite eine ganztägige Outlook-Einladung „Urlaub“ an ein eigenes Postfach weiter, das in Home Assistant als IMAP-Eintrag eingerichtet ist. Der Automations-Blueprint `blueprints/automation/urlaub_mail_importieren.yaml` liest den Kalenderteil der Mail (samt Übertragungskodierung, auch quoted-printable) und ruft `arbeitszeit.import_absence_mail` auf: Die Einladung (UID) bucht Urlaub für ihre Tage, eine höhere Versionsnummer (SEQUENCE) ersetzt ihn, eine Absage entfernt ihn. Wochenenden und Feiertage werden wie bei `add_absence` übersprungen. Ist die Art unklar (anderer Titel, Termin mit Uhrzeit) oder kollidiert der Urlaub mit einem anderen Eintrag, bleibt die Mail ungelesen, nichts wird gespeichert und eine Benachrichtigung über das Benachrichtigungs-Skript sagt, was zu tun ist. Daten der Teilnehmer werden nie gespeichert.

## Formulare (Script-Blueprints)

Unter `blueprints/script/` liegen sechs Formulare: Abwesenheit eintragen, Sitzung nachtragen, Sitzung korrigieren, Saldo-Korrektur, Gebuchte Stunden und Einsatz bearbeiten. In Home Assistant unter Einstellungen → Automatisierungen & Szenen → Blueprints über die GitHub-URL der Datei importieren; der Blueprint Updater hält sie über ihre `source_url` aktuell, dann aus jedem Blueprint ein Skript anlegen und als Button ins Dashboard setzen.

„Sitzung korrigieren“ und „Einsatz bearbeiten“ wirken auf die Sitzung, die in der Auswahl „Sitzung auswählen“ (Entität `select.*`, der Name der Entität-ID hängt von der Sprache ab) gewählt ist: die letzten 14 Tage, neueste zuerst. Dieselbe Auswahl gilt für die Dienste `edit_session`, `delete_session` und `edit_einsatz`, wenn sie ohne `session_id` aufgerufen werden. Nach dem Eintragen, Ändern oder Löschen nennt eine Benachrichtigung über das Benachrichtigungs-Skript, was geschehen ist. Die Formulare fordern sie über den Dienstparameter `receipt` an; Aufrufe ohne `receipt` bleiben still. Bereits importierte Blueprints müssen dafür aktualisiert werden.

Tipp: die Auswahl als Entitäten-Karte direkt neben die Buttons der beiden Formulare setzen, damit man vor dem Öffnen des Formulars sieht, welche Sitzung gewählt ist.

## Seitenleiste „Arbeitszeit“

Die Integration legt einen eigenen Eintrag „Arbeitszeit“ in der Seitenleiste an
(für alle Benutzer sichtbar, auch in der Companion-App). Er zeigt die Woche mit
Sitzungen, Pausen, Einsätzen und Soll/Ist je Tag, mit Wochen-Navigation; Sitzungen
lassen sich direkt bearbeiten und löschen (dieselben Dienste und Prüfungen wie
sonst, Fehler erscheinen an Ort und Stelle). Im Panel beantwortest du
offene Pausenfragen; die Formular-Skripte (Blueprints oben) öffnen per Knopf, sobald
sie als Skripte angelegt sind. Unten steht „CSV herunterladen“ (siehe nächster Abschnitt).

## CSV-Export

Der Dienst `arbeitszeit.export` schreibt eine Tabelle mit einer Zeile pro Kalendertag und gibt den Pfad als Antwort zurück: `period` ist `this_week`, `last_week`, `this_month`, `last_month`, `this_year`, `last_year` oder `custom` (dann `from` und `to`). Der Zeitraum beginnt frühestens am Saldo-Start und endet spätestens heute; bleibt nichts übrig oder liegt `from` nach `to`, kommt eine Fehlermeldung und nichts wird geschrieben.

- **Ort:** `arbeitszeit/arbeitszeit_<von>_<bis>.csv` im lokalen Medienordner von Home Assistant (unter Home Assistant OS `/media`), nie unter `/config/www`. Derselbe Zeitraum überschreibt seine Datei.
- **Format:** Trennzeichen `;`, UTF-8 mit BOM, damit deutsches Excel die Datei direkt öffnet; Datum `TT.MM.JJJJ`, Stunden als Dezimalzahl mit Komma und zwei Stellen. Leere Zellen heißen „kein Wert“ (z. B. keine Buchung), nicht 0.
- **Spalten:** Datum, Wochentag, Art (Feiertag oder Art der Abwesenheit), Beginn und Ende (erster Start, letztes Ende der Arbeit), Pausen (abgezogen), Soll, Gearbeitet, Einsatz angerechnet, Ist, Differenz, Saldo (am Ende des Tages), Gebucht, Abweichung (gebucht minus erfasst). Alle Zahlen kommen aus der Abrechnung. Ein Bürotag zeigt seine Homeoffice-Stunden, trägt aber nichts zu Differenz und Saldo bei (Differenz leer). Notizen und Kennungen stehen nicht in der Datei.
- **Herunterladen:** Die Mediensuche von Home Assistant zeigt nur Audio, Video und Bilder, eine CSV lässt sich dort nicht öffnen. Deshalb legt „CSV herunterladen“ in der Seitenleiste die Datei an und lädt sie über eine angemeldete Adresse der Integration mit einem kurz gültigen, signierten Pfad herunter. Ausgeliefert werden nur Exportdateien aus dem Ordner `arbeitszeit`. Die Dateien bleiben im Medienordner liegen, auch wenn die Integration entfernt wird; sie lassen sich dort von Hand löschen.
- **Monatsbericht:** Er schreibt zusätzlich die Datei des Vormonats und nennt den Pfad im Ereignis als `csv_path`. Die Benachrichtigung hat die Aktion „CSV im Panel“, die die Seitenleiste öffnet. Schlägt das Schreiben fehl, steht eine Warnung im Protokoll, und der Bericht kommt trotzdem, ohne `csv_path`.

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

Unter **Optionen → Benachrichtigungen** wählst du ein Benachrichtigungs-Skript und die Personen, die es bekommen (Standard: die konfigurierte Person). Existiert `script.notify_people`, wird es als Skript vorgeschlagen. Alle Benachrichtigungen laufen über dieses Skript, es bekommt die Variablen `persons`, `title`, `message` und `data`; Geräte änderst du so an einer Stelle. Stelle das Skript auf `mode: queued` (z. B. `max: 10`): Läuft es im Modus `single`, wirft Home Assistant einen zweiten Aufruf weg, der gleichzeitig von einer anderen Automatisierung kommt, und meldet trotzdem Erfolg. Leerst du das Skriptfeld oder schaltest du „Benachrichtigungen“ aus, wird nichts mehr zugestellt: weder Fragen und Hinweise zur Erkennung (z. B. „Grundlast geändert“) noch Urlaubsmail-Hinweise oder Belege der Formulare. Einen Ersatz über persistente Benachrichtigungen gibt es nicht.

Eine erkannte Sitzung zählt sofort als echte Sitzung. Arbeitszeit fragt während der Sitzung:

- **Laufende Sitzung** (Tag `arbeitszeit_session`): bleibt am Handy stehen, mit Stoppuhr ab Beginn, Kanal „Arbeitszeit“ (leise). Aktionen: „Stoppen“ und „Stimmt nicht“ (verwirft die Sitzung, sie wird als Fehlerkennung protokolliert).
- **Frage beim Verlassen des Schreibtischs** (Tag `arbeitszeit_frage`): „Als ich gegangen bin (10:05)“, „Jetzt“, „Weiterarbeiten“. Kommst du zurück, ersetzt die Pausenfrage („Pause 10:05–10:45 (40 min) abziehen?“, „Ja, abziehen“ / „Nein, war Arbeit“) die Frage. Ohne Antwort endet die Sitzung nach der Wartezeit zum Zeitpunkt des Weggehens.
- **Offene Pausenfragen:** Eine unbeantwortete Pause zählt als „Weiterarbeiten“ (nicht abgezogen). Sie bleibt in Benachrichtigung und Panel beantwortbar, bis die nächste Pause erkannt wird; dann gilt die ältere als nicht abgezogen und wird nicht mehr angeboten. Eine ausdrückliche Antwort gilt immer.
- Eine Frage, die auf irgendeinem Weg erledigt ist (Tap, Dienst, Dashboard, Zeitablauf, PC-Wechsel, Neustart), verschwindet vom Handy. Eine abgelehnte oder zu späte Antwort meldet „Nicht übernommen: …“.
- Die Dienste `arbeitszeit.start`, `stop`, `discard_current`, der Schalter „Tracking“ und der Knopf „Jetzt stoppen“ laufen über dieselbe Zustandsmaschine: Die automatischen Stopps gelten auch für eine von Hand gestartete Sitzung, und nach einem Stopp startet erst eine neue Sitzung, wenn die Erkennung einmal sicher „nicht am Platz“ gemeldet hat (ein unbekannter Sensorwert zählt nicht).

In den Optionen unter „Erkennung“: Einstellungen (fixierte Grundwerte), „Neu einlernen“ (PC-Hardware oder Monitore) und „Laptop-Eingang einlernen“. Die Wartezeiten stehen unter „Verhalten“.

## Berichte und Buchungserinnerung

Alle Zahlen stammen aus der Abrechnung (Ist, Soll, Saldo); gesendet wird über das Benachrichtigungs-Skript, und zu jedem Bericht gibt es ein Ereignis für eigene Automatisierungen. Die Texte sind fest eingebaut. Ohne Skript oder bei ausgeschalteten „Benachrichtigungen“ feuern nur die Ereignisse.

- **Tagesbericht** (`arbeitszeit_report`, `type: daily`) um 16:00 oder 30 Minuten nach dem letzten Stopp, falls später: „Heute 7:12 h (+0:12), Saldo +3:40 h“. Läuft um 16:00 noch eine Sitzung oder ein Einsatz, kommt er 30 Minuten nach deren Ende; wer innerhalb der 30 Minuten weiterarbeitet, startet die Wartezeit neu. Fällig nach Mitternacht gehört er weiter zum Tag der Sitzung. Kein Bericht an einem Tag mit Soll 0 und ohne Arbeit (angerechnete Einsatzzeit zählt als Arbeit) und an einem Gleittag ohne Arbeit. Ein noch laufender, unbestätigter Einsatz hält nur den Bericht seines Starttags an.
- **Antwort auf den Tagesbericht:** Die Aktion „Gebuchte Stunden eintragen“ (Texteingabe, Android) trägt die im Firmensystem gebuchten Stunden (höchstens 24:00) für den Tag des Berichts ein, auch nach Mitternacht: „7,5“ wird 7:30. Eine Eingabe, die nicht lesbar ist, speichert nichts und kommt mit einer kurzen Meldung samt derselben Antwortmöglichkeit zurück.
- **Buchungserinnerung** (`arbeitszeit_booking_reminder`) am letzten Arbeitstag der Woche um 10:00 (Freitag; ist er frei, der letzte Arbeitstag davor; wurde dieser zu spät als frei eingetragen, trotzdem am Freitag; ein Gleittag ist dafür kein Arbeitstag), einmal pro Woche, keine in einer Woche ohne Arbeitstag. Sie listet die erfassten Stunden je Tag (gebuchte mit ✓), die Wochensumme gegen das Soll, den Saldo und die Differenz gebucht/erfasst mit der Zahl der Tage ohne Buchung. Aktionen: „Erledigt“ und „Öffnen“ (Seitenleiste). Es gibt keinen eigenen Wochenbericht.
- **Monatsbericht** (`arbeitszeit_report`, `type: monthly`) am 1. um 10:00 für den Vormonat: Summen, Saldo, Abwesenheiten. Gezählt wird erst ab dem Saldo-Start, damit Summe, Soll und Differenz zum Saldo passen.
- **Zeiten:** Tagesbericht und Erinnerung stehen unter **Optionen → Verhalten** (Standard 16:00 und 10:00); der Monatsbericht ist fest.
- **Neustart:** Jeder Bericht und jede Erinnerung kommt höchstens einmal, auch über einen Neustart hinweg. War Home Assistant zur Fälligkeit aus, wird nach dem Start nachgeholt, solange es noch derselbe Kalendertag ist; sonst entfällt er. Ein Update schickt nichts für vergangene Tage oder Monate.

## Entwicklung

```bash
.venv/bin/pytest                      # alles, ein Worker pro Kern
.venv/bin/pytest -n0 tests/core       # ein Prozess (pdb, einzelner Test)
.venv/bin/pytest tests/core -p no:homeassistant   # die reine Stufe ohne Home Assistant
.venv/bin/pytest -m "not ha"          # ohne die Integrationstests unter tests/ha
.venv/bin/python scripts/check_comments.py
```

`pre-commit install` richtet die Hooks ein. Vor dem Push laufen Lint, die Kommentar-Prüfung und die reine Stufe der Tests; CI führt alles aus. Im Code gibt es keine Kommentare: Entscheidungen stehen in [`docs/adr`](docs/adr/README.md).
