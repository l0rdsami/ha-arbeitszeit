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

In den Optionen unter „Erkennung“: Einstellungen (Modus, fixierte Grundwerte), „Neu einlernen“ (PC-Hardware oder Monitore) und „Laptop-Eingang einlernen“. Die Wartezeiten stehen unter „Verhalten“.
