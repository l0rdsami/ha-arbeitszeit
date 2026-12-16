# ha-arbeitszeit

Benutzerdefinierte Home-Assistant-Integration „Arbeitszeit“: erfasst Homeoffice-Zeit, erkennt Arbeit am Laptop am Schreibtisch, rechnet Einsätze an und führt ein Zeitkonto. Ohne Sensoren arbeitet sie im reinen Handbetrieb.

In Entwicklung. Den Stand zeigen die Pull Requests des Repositorys.

- [Voraussetzungen](#voraussetzungen)
- [Installation](#installation)
- [Einrichtung](#einrichtung)
- [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)
- [Täglicher Gebrauch](#täglicher-gebrauch): [Seitenleiste](#seitenleiste), [Nachfragen am Handy](#nachfragen-am-handy), [Einsätze und Bürotage](#einsätze-und-bürotage), [Berichte](#berichte-und-buchungserinnerung)
- [Karten](#karten)
- [Formulare](#formulare)
- [Urlaub per Mail](#urlaub-per-mail)
- [Kalender](#kalender)
- [CSV-Export](#csv-export)
- [Referenz](#referenz): [Entitäten](#entitäten), [Dienste](#dienste), [Ereignisse](#ereignisse)
- [Entwicklung](#entwicklung)

## Voraussetzungen

- Home Assistant 2026.11.0 oder neuer. Die Angabe steht in `hacs.json`; der Marketplace installiert die Integration erst ab dieser Version.
- Feiertage gelten für **Bayern** und werden von `feiertage-api.de` geladen.
- Für Benachrichtigungen ein eigenes [Benachrichtigungs-Skript](#benachrichtigungs-skript); für deren Knöpfe die Home-Assistant-Companion-App.
- Für die automatische Erkennung [passende Sensoren](#2-sensoren).

## Installation

Die Bezeichnungen des Marketplace sind hier englisch angegeben.

1. **Einstellungen → Marketplace → „Add from link“**, unter „GitHub link“ `l0rdsami/ha-arbeitszeit` eintragen und „Add“ wählen. Für eigene Repositorys verlangt der Marketplace eine GitHub-Verbindung. Fragt er nach dem Typ, ist es „Integration“.
2. Das Repository öffnen und „Install“ wählen.
3. Home Assistant neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → „Arbeitszeit“**. Es gibt nur einen Eintrag.

## Einrichtung

### 1. Arbeitszeitmodell

Erster Schritt beim Hinzufügen: Sollzeit je Wochentag.

| Feld | Standard |
| --- | --- |
| Montag, Dienstag, Mittwoch, Donnerstag, Freitag | 7:00 |
| Samstag, Sonntag | 0:00 |

Ein Tag hat höchstens 24 Stunden. Freie Tage stehen auf 0:00. Dieses erste Modell gilt auch rückwirkend; spätere Änderungen kommen als neue Version in den [Optionen](#4-optionen) dazu.

### 2. Sensoren

Zweiter Schritt. Alle Felder sind optional; dieselbe Seite gibt es in den Optionen unter **Sensoren**.

| Feld | Entität | Bedeutung |
| --- | --- | --- |
| Anwesenheit am Schreibtisch | `binary_sensor` | `on`: jemand sitzt am Schreibtisch |
| PC online | `binary_sensor` | `on`: der PC ist wach (nicht im Ruhezustand) |
| PC-Agent erreichbar (aus oder Ruhezustand) | `binary_sensor` | `on`: der Agent auf dem PC meldet sich, auch im Ruhezustand; `off`: PC aus |
| Leistung am Schreibtisch | `sensor` | Leistung in Watt |
| Laptop (Gerätetracker) | `device_tracker` | `home`: der Laptop ist online |
| Monitore (Eingänge) | `sensor` | Zustand als JSON, siehe unten |
| Verstärker (an/aus) | `media_player` | wird von der Leistung abgezogen |
| Verstärker (Musik läuft) | `media_player` | `playing`: zusätzlicher Abzug |
| Einsatz-Alarm | `binary_sensor` | `on`, solange der Einsatz läuft |
| Einsatzende | `binary_sensor` | `on`: Ende eines Einsatzes, der einen Neustart überdauert hat |
| Person | `person` | Anwesenheit zu Hause; Standard-Empfänger der Benachrichtigungen |
| Büro-Zone | `zone` | für [Bürotage](#einsätze-und-bürotage) |

Der Monitor-Sensor liefert je Monitor den gewählten Eingang, mit `aus` für einen dunklen Monitor, und optional `kvm` (`pc` oder `laptop`; auch als Attribut):

```json
{"MONITOR1": "0x11", "MONITOR2": "aus", "kvm": "laptop"}
```

Ohne `kvm` kann die Erkennung „Monitor am Laptop“ feststellen, aber nie „Monitor nicht am Laptop“.

### 3. Was die Erkennung braucht

Eine Sitzung beginnt, wenn zwei Minuten lang alles zutrifft: am Schreibtisch, Laptop online, Laptop in Benutzung, PC nicht aktiv. Als Beginn zählt der Anfang dieser zwei Minuten. „Laptop in Benutzung“ hängt vom PC-Agenten ab:

| Fall | Nötige Felder |
| --- | --- |
| PC-Agent `on` (Monitor liegt am Laptop) | Anwesenheit, Laptop, PC-Agent, Monitore; für „PC aktiv“ und das Einlernen auch PC online |
| PC-Agent `off` (Leistung liegt über der Grundlast) | Anwesenheit, Laptop, PC-Agent, Leistung, Verstärker (an/aus); bei eingeschaltetem Verstärker auch „Musik läuft“ |

Ohne das Feld „PC-Agent“ wird nichts erkannt. Ohne die Entität „Verstärker (an/aus)“ wertet die Erkennung die Leistung nicht aus und lernt keine Messwerte ein.

Eine erkannte Sitzung endet, wenn du gehst und nicht zurückkommst (siehe [Nachfragen am Handy](#nachfragen-am-handy)) oder wenn der PC 30 Sekunden lang aktiv ist. Ein PC gilt als aktiv, wenn er wach ist und der Monitor nicht am Laptop liegt, bei PC-Agent `off` bei hoher Leistung.

### 4. Optionen

**Einstellungen → Geräte & Dienste → Arbeitszeit → Konfigurieren.**

#### Arbeitszeitmodell

| Menüpunkt | Wirkung |
| --- | --- |
| Version hinzufügen | „Gültig ab“ (Standard: Montag dieser Woche, nicht früher) und Sollzeit je Tag |
| Version bearbeiten | ändert eine Version, die frühestens diese Woche beginnt |
| Version löschen | löscht eine solche Version |

Vergangene Wochen behalten ihr altes Soll.

#### Sensoren

Die Felder aus [Schritt 2](#2-sensoren).

#### Erkennung

**Einstellungen**, beide optional (1 bis 2000 W). Ein leeres Feld wird gelernt, ein ausgefülltes fest verwendet.

| Feld | Startwert beim Lernen |
| --- | --- |
| Fixierte Grundlast (W) | 41 |
| Fixierte Schlaf-Last des PCs (W) | 93 (Aufschlag auf die Grundlast) |

**Laptop-Eingang einlernen** (braucht den Monitor-Sensor):

1. Die Monitore stehen auf einem anderen Eingang als dem Laptop. Die Seite öffnen.
2. Einen Monitor auf den Laptop stellen und warten, bis der Sensor den neuen Eingang meldet.
3. Auf Senden drücken.

Es hat geklappt, wenn sich der Dialog ohne Fehler schließt und (bei PC-Agent `on`) unter den Gründen der Erkennung „Laptop-Eingang für Monitor … nicht eingelernt“ für diesen Monitor verschwindet. Ein Monitor, der dabei dunkel wird, gilt als nicht auswertbar.

**Neu einlernen:** „Was hat sich geändert? (PC-Hardware oder Monitore)“ mit „PC-Hardware“ (Standard) oder „Monitore“. Die gelernten Messwerte des Teils werden vergessen; die bisherigen Werte gelten weiter, bis genug neue da sind (je Wert 60 bis 120 Messungen, höchstens eine je Minute in der passenden Lage). Den Fortschritt zeigen die Zähler unter `learner` in der [Diagnose](#diagnose).

#### Benachrichtigungen

| Feld | Standard | Wirkung |
| --- | --- | --- |
| Benachrichtigungs-Skript | `script.notify_people`, falls vorhanden, als Vorschlag | optional; ohne Skript wird nichts gesendet |
| Personen | die Person aus den Sensoren | optional |
| Benachrichtigungen | an | aus: es wird nichts gesendet |

**Diese Seite einmal öffnen und absenden**, auch wenn der Vorschlag passt: Erst dann ist das Skript gespeichert.

#### Verhalten

| Feld | Standard | Wirkung |
| --- | --- | --- |
| Einsätze anrechnen | an | aus: Einsätze zählen nicht zum Ist |
| Kalenderansicht | an | zeigt den [Kalender](#kalender); aus: Kalender weg, Daten bleiben |
| Minuten weg bis zur Nachfrage | 5 (1 bis 120) | Wartezeit, bevor gefragt wird |
| Minuten bis eine unbeantwortete Nachfrage die Sitzung beendet | 60 (1 bis 480) | Ende ist der Zeitpunkt des Weggehens |
| Tagesbericht um | 16:00 | siehe [Berichte](#berichte-und-buchungserinnerung) |
| Buchungserinnerung um | 10:00 | siehe [Berichte](#berichte-und-buchungserinnerung) |

#### Feiertage

Ein Schalter je regional geltendem Feiertag. Augsburger Friedensfest und Buß- und Bettag sind standardmäßig aus, die übrigen an. Die Seite erscheint erst, wenn Feiertage geladen sind.

#### Saldo

| Menüpunkt | Felder | Wirkung |
| --- | --- | --- |
| Start und Anfangssaldo | Startdatum (Standard: Tag der Einrichtung), Anfangssaldo (Stunden) (Standard 0:00; z. B. `7:15`, `-2,5`) | der Saldo zählt ab dem Startdatum |
| Saldo zurücksetzen | „Ja, Saldo zurücksetzen“ | Saldo 0 ab heute; Sitzungen bleiben |

### Benachrichtigungs-Skript

Alle Benachrichtigungen laufen über dieses Skript; es bekommt `persons` (Liste), `title`, `message` und `data`. Beispiel für `scripts.yaml` (im Editor der Oberfläche ohne die erste Zeile), mit deinen Personen und Geräten:

```yaml
notify_people:
  alias: Benachrichtigen
  mode: queued
  max: 10
  fields:
    persons:
      selector:
        object:
    title:
      selector:
        text:
    message:
      selector:
        text:
    data:
      selector:
        object:
  variables:
    ziele:
      person.alex: notify.mobile_app_telefon_alex
  sequence:
    - repeat:
        for_each: "{{ persons }}"
        sequence:
          - if:
              - condition: template
                value_template: "{{ repeat.item in ziele }}"
            then:
              - action: "{{ ziele[repeat.item] }}"
                data:
                  title: "{{ title }}"
                  message: "{{ message }}"
                  data: "{{ data }}"
```

`message` und `data` unverändert durchreichen: Damit werden Benachrichtigungen auch wieder entfernt. `mode: queued` ist nötig, weil Home Assistant im Modus `single` einen gleichzeitigen zweiten Aufruf verwirft und trotzdem Erfolg meldet.

### Die erste Sitzung

Von Hand: den Schalter „Tracking“ einschalten oder `arbeitszeit.start` aufrufen. Automatisch: Laptop an den Schreibtisch stellen und zwei Minuten arbeiten. Der Sensor „Status“ zeigt dann „Arbeitet“.

## Wenn etwas nicht klappt

### Keine Erkennung

Den Sensor „Erkennung“ (Attribut `gruende`) oder die [Erkennungs-Karte](#arbeitszeit-erkennung) ansehen. Fehlt der Sensor, sind keine [Erkennungs-Sensoren](#2-sensoren) gewählt.

| Grund | Nachsehen |
| --- | --- |
| nicht am Schreibtisch, Anwesenheit unbekannt | Anwesenheitssensor |
| Laptop offline, Laptop-Status unbekannt | Gerätetracker |
| PC-Agent unbekannt | Feld „PC-Agent“ |
| Monitor nicht am Laptop, Monitor-Eingang unbekannt, nicht eingelernt, nicht auswertbar | Monitor-Sensor, [Laptop-Eingang einlernen](#erkennung) |
| Leistung unbekannt | Leistungssensor und beide Verstärker-Felder; nach einem Neustart zwei Minuten warten |
| Leistung … W < Schwelle … W | Grundlast unter [Erkennung](#erkennung) |
| PC aktiv | PC ist wach und der Monitor liegt nicht am Laptop, oder die Leistung ist sehr hoch |
| Person unbekannt – Grundlast lernt nicht | Person-Entität |

Ohne Grund startet während eines Einsatzes und [nach einem Stopp](#nach-einem-stopp-startet-nichts) trotzdem nichts.

### Keine Benachrichtigungen

- Wurde die Seite [Benachrichtigungen](#benachrichtigungen) abgesendet, ist der Schalter an und sind Personen gewählt?
- Kennt das [Skript](#benachrichtigungs-skript) die übergebene Person?
- Schlägt das Skript fehl, steht eine Warnung „Notification through …“ im Protokoll.

### Nach einem Stopp startet nichts

Nach einem Stopp von Hand (Dienst, Schalter, Knopf, „Stoppen“ oder Stopp-Antwort auf die Nachfrage), nach „Stimmt nicht“ und nach dem Löschen der laufenden Sitzung startet die Erkennung erst wieder, wenn sie einmal sicher gemeldet hat: nicht am Schreibtisch, Laptop nicht in Benutzung oder PC aktiv. Ein unbekannter Wert zählt nicht.

### Diagnose

**Einstellungen → Geräte & Dienste → Arbeitszeit → ⋮ → Diagnose herunterladen.** Mit Erkennung enthält sie Zustand, gelernte Werte, Gründe und die letzten 50 Einträge des Erkennungsprotokolls; die gewählten Entitäten sind geschwärzt.

## Täglicher Gebrauch

Von Hand steuerst du mit dem Schalter „Tracking“, dem Knopf „Jetzt stoppen“ und den [Diensten](#dienste). Mit Erkennung gelten die automatischen Stopps auch für von Hand gestartete Sitzungen.

Der Saldo ist Anfangssaldo plus Ist minus Soll aller Tage ab dem Startdatum bis gestern, plus Korrekturen. „Saldo inkl. heute“ rechnet heute mit. Gebuchte Stunden (Firmensystem) werden nur verglichen.

### Seitenleiste

Der Eintrag „Arbeitszeit“ ist für alle Benutzer sichtbar, auch in der Companion-App. Er zeigt:

- die Woche mit Wochen-Navigation, Ist, Soll und Differenz,
- offene Pausenfragen zum Beantworten,
- je Tag Sitzungen, Pausen, Einsatz-Anrechnung, Abwesenheit und gebuchte Stunden; Sitzungen lassen sich bearbeiten und löschen,
- Knöpfe für die [Formulare](#formulare), die als Skripte angelegt sind,
- „CSV herunterladen“ (siehe [CSV-Export](#csv-export)).

### Nachfragen am Handy

Eine erkannte Sitzung zählt sofort.

- **Laufende Sitzung:** bleibt am Handy stehen, mit Stoppuhr. Aktionen „Stoppen“ und „Stimmt nicht“ (verwirft die Sitzung).
- **Weg vom Schreibtisch** (oder Laptop nicht mehr in Benutzung): nach der Wartezeit „Als ich gegangen bin (10:05)“, „Jetzt“ oder „Weiterarbeiten“. Ohne Antwort endet die Sitzung zum Zeitpunkt des Weggehens.
- **Zurück während der Frage:** Die Pausenfrage „Pause 10:05–10:45 (40 min) abziehen?“ mit „Ja, abziehen“ und „Nein, war Arbeit“ ersetzt sie. Unbeantwortet zählt die Pause als Arbeit. Beantwortbar bleibt sie, bis die nächste Pause erkannt wird.
- Erledigte Fragen verschwinden vom Handy. Eine zu späte Antwort meldet „Nicht übernommen: …“.

Außerdem kommen Meldungen zur Erkennung (z. B. „Grundlast geändert“), zu Einsätzen, Bürotagen, Urlaubsmails, Belege der Formulare und die Berichte.

### Einsätze und Bürotage

- **Einsatz:** Der Alarm legt eine unbestätigte Einsatz-Sitzung an, sie endet mit dem Alarm. War die Person beim Alarm zu Hause und verlässt danach das Haus, wird der Einsatz bestätigt; eine laufende Arbeitssitzung endet dann zum Alarmzeitpunkt (oder früher, wenn du schon vorher weg warst). Nachträglich bestätigt `arbeitszeit.confirm_einsatz`. Unbestätigte Einsätze werden 24 Stunden nach ihrem Ende verworfen. Ist der Alarm nach einem Neustart nicht `on`, kommt „Einsatz läuft noch?“.
- **Anrechnung:** Bestätigte Einsätze füllen den Tag höchstens bis zum Soll auf. Vom Arbeitgeber angerechnete Stunden zählen genau so. Ein Einsatztag reicht von 22:00 des Vortags bis 22:00. Geht ein Einsatz über 22:00 hinweg, wird er erst angerechnet, wenn der Anrechnungstag gewählt ist; sehr lange Einsätze (mehr als zwei Kalendertage oder zweimal über 22:00) lassen sich keinem Tag zuordnen.
- **Bürotag:** Ist die Person an einem Tag zusammen eine Stunde in der Büro-Zone, wird ein Bürotag eingetragen. Er hat kein Soll; seine Homeoffice-Stunden zählen nicht zum Saldo. Dafür muss außer Person und Büro-Zone mindestens ein Erkennungs- oder Einsatz-Sensor gewählt sein.
- **Abwesenheiten:** Urlaub, Krank und Sonstiges setzen das Soll auf 0. Ein Gleittag behält das Soll.

### Berichte und Buchungserinnerung

Alle Zahlen stammen aus der Abrechnung. Zu jedem Bericht gibt es ein [Ereignis](#ereignisse); ohne Skript oder bei ausgeschalteten Benachrichtigungen gibt es nur das Ereignis. Die Texte sind fest eingebaut.

- **Tagesbericht** zur eingestellten Zeit oder 30 Minuten nach dem letzten Stopp, falls später: „Heute 7:12 h (+0:12), Saldo +3:40 h“. Eine laufende Arbeitssitzung oder ein bestätigter Einsatz verschiebt ihn. Kein Bericht an einem Tag mit Soll 0 und ohne Arbeit oder an einem Gleittag ohne Arbeit.
- **Antwort darauf:** „Gebuchte Stunden eintragen“ (Texteingabe) bucht die Stunden für den Tag des Berichts (höchstens 24:00; „7,5“ wird 7:30). Unlesbare Eingaben werden mit neuer Antwortmöglichkeit zurückgemeldet.
- **Buchungserinnerung** am letzten Arbeitstag der Woche (Montag bis Freitag; wird dieser erst nachträglich frei, trotzdem am Freitag), einmal je Woche. Sie listet die Stunden je Tag (gebuchte mit ✓), Wochensumme gegen Soll, Saldo und gebucht gegen erfasst. Aktionen „Erledigt“ und „Öffnen“.
- **Monatsbericht** am 1. um 10:00 (fest) für den Vormonat: Summen, Saldo, Abwesenheiten, gezählt ab dem Saldo-Start. Er schreibt auch die [CSV-Datei](#csv-export) des Vormonats; die Aktion „CSV im Panel“ öffnet die Seitenleiste.
- **Neustart:** Jeder Bericht kommt höchstens einmal. War Home Assistant zur Fälligkeit aus, wird er nur am selben Kalendertag nachgeholt.

## Karten

Die Karten kommen mit der Integration und brauchen keine eigene Ressource. Hinzufügen: Dashboard bearbeiten → Karte hinzufügen → nach „Arbeitszeit“ suchen. Im Editor lassen sich Titel und Schalter ändern.

Jede Karte hat diese Optionen:

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `type` | Text | – | Kartentyp |
| `title` | Text | je Karte | Überschrift; `""` blendet sie aus (nur in YAML) |

Die Karten laden bei Änderungen der Daten und alle 60 Sekunden neu.

### Arbeitszeit: Übersicht

Status, Heute und Woche (Ist, Soll, Differenz) und Saldo. Standard-Titel „Arbeitszeit“.

```yaml
type: custom:arbeitszeit-summary
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_today` | Bool | `true` | Kachel „Heute“ |
| `show_week` | Bool | `true` | Kachel „Woche“ |
| `show_balance` | Bool | `true` | Kachel „Saldo“ (mit „inkl. heute“) |

### Arbeitszeit: Woche

Die laufende Woche als Balken je Tag mit Soll-Linie und Einsatz-Anrechnung, darüber Ist und Soll. Standard-Titel „Woche“.

```yaml
type: custom:arbeitszeit-week
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_einsatz` | Bool | `true` | Einsatz-Anrechnung in Balken und Summen |

### Arbeitszeit: Sitzungen

Die Sitzungen einer Woche mit Wochen-Navigation, zum Bearbeiten und Löschen. Standard-Titel „Sitzungen“.

```yaml
type: custom:arbeitszeit-sessions
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_breaks` | Bool | `true` | Pausen anzeigen |

### Arbeitszeit: Erkennung

Urteil, Gründe, Signale und Leistung der Erkennung. Braucht eine eingerichtete Erkennung. Standard-Titel „Erkennung“.

```yaml
type: custom:arbeitszeit-detection
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_signals` | Bool | `true` | Signale und Leistung anzeigen |

## Formulare

Sechs Skript-Blueprints unter `blueprints/script/`. Import: **Einstellungen → Automatisierungen & Szenen → Blueprints → Blueprint importieren** mit der GitHub-URL der Datei, dann je Blueprint ein Skript anlegen und als Button ins Dashboard setzen. Der Blueprint Updater hält sie über ihre `source_url` aktuell.

| Datei | Formular | Beleg |
| --- | --- | --- |
| `abwesenheit_eintragen.yaml` | Abwesenheit eintragen | ja |
| `sitzung_nachtragen.yaml` | Sitzung nachtragen (Ende vor Beginn: nächster Tag) | nein |
| `sitzung_korrigieren.yaml` | Sitzung ändern oder löschen | ja |
| `saldo_korrektur.yaml` | Saldo-Korrektur | nein |
| `gebuchte_stunden.yaml` | Gebuchte Stunden | nein |
| `einsatz_bearbeiten.yaml` | Einsatz bearbeiten | ja |

„Beleg“: Eine Benachrichtigung nennt, was eingetragen, geändert oder gelöscht wurde.

„Sitzung korrigieren“ und „Einsatz bearbeiten“ wirken auf die in „Sitzung auswählen“ gewählte Sitzung (die letzten 14 Tage, neueste zuerst). Die Auswahl am besten als Entitäten-Karte neben die beiden Buttons setzen.

## Urlaub per Mail

Eine ganztägige Einladung mit dem Titel „Urlaub“ an ein eigenes Postfach weiterleiten, das als IMAP-Eintrag eingerichtet ist. Den Blueprint `blueprints/automation/urlaub_mail_importieren.yaml` importieren, eine Automatisierung anlegen und als „Urlaubs-Postfach“ diesen Eintrag wählen.

- Die Einladung (UID) bucht Urlaub für ihre Tage. Eine höhere Versionsnummer ersetzt ihn, eine Absage entfernt ihn.
- Wochenenden, freie Tage und Feiertage werden übersprungen.
- Unklare Art (anderer Titel, Termin mit Uhrzeit), Kollision mit Abwesenheit oder Sitzung, oder unbrauchbare Mail: Die Mail bleibt ungelesen, nichts wird gespeichert, eine Benachrichtigung sagt, was zu tun ist.
- Daten der Teilnehmer werden nie gespeichert.

## Kalender

Mit der Option „Kalenderansicht“ erscheinen die Sitzungen im Kalender der Integration. Dort lassen sich Arbeitssitzungen anlegen sowie Sitzungen verschieben und löschen; Titel sind fest, ganztägige und wiederkehrende Termine werden abgelehnt.

Der Kalender-Trigger `end` erkennt das Ende der Arbeit nicht; baue darauf keine Automatisierungen. Nimm das Ereignis `arbeitszeit_stopped`. Ohne Erkennung löst ein Stopp kein Ereignis aus.

## CSV-Export

`arbeitszeit.export` und „CSV herunterladen“ in der Seitenleiste schreiben eine Zeile je Kalendertag. Der Zeitraum beginnt frühestens am Saldo-Start und endet spätestens heute; bleibt nichts übrig, kommt eine Fehlermeldung.

- **Ort:** `arbeitszeit/arbeitszeit_<von>_<bis>.csv` im lokalen Medienordner (unter Home Assistant OS `/media`). Derselbe Zeitraum überschreibt seine Datei.
- **Format:** Trennzeichen `;`, UTF-8 mit BOM, Datum `TT.MM.JJJJ`, Stunden dezimal mit Komma und zwei Stellen. Leere Zellen heißen „kein Wert“.
- **Spalten:** Datum, Wochentag, Art, Beginn, Ende, Pausen, Soll, Gearbeitet, Einsatz angerechnet, Ist, Differenz, Saldo, Gebucht, Abweichung (gebucht minus erfasst). Ein Bürotag zeigt seine Stunden, aber keine Differenz. Notizen und Kennungen fehlen.
- **Herunterladen:** Die Mediensuche von Home Assistant öffnet keine CSV. Die Seitenleiste lädt sie über eine signierte, kurz gültige Adresse.
- Die Dateien bleiben liegen, auch wenn die Integration entfernt wird.
- Schlägt das Schreiben beim Monatsbericht fehl, steht eine Warnung im Protokoll, und der Bericht kommt ohne `csv_path`.

## Referenz

Wird die Integration entfernt, werden ihre gespeicherten Daten gelöscht.

### Entitäten

Die Entitäts-IDs hängen von der Sprache des Systems ab.

| Name | Plattform | Inhalt |
| --- | --- | --- |
| Status | `sensor` | Inaktiv, Arbeitet, Weg, Nachfrage, Einsatz; Attribute `sitzung_beginn`, `weg_seit` |
| Heute, Woche, Monat | `sensor` | Ist in Stunden; Attribute `worked`, `credit`, `target`, `delta` |
| Soll heute | `sensor` | Sollstunden heute |
| Einsatz heute | `sensor` | Einsatzstunden heute |
| Einsatz angerechnet heute | `sensor` | Attribute `anrechnungstag_fehlt`, `manuell_zu_behandeln` |
| Saldo, Saldo inkl. heute | `sensor` | Stunden |
| Wochenübersicht | `sensor` | Ist der Woche; Attribut `tage` |
| Abweichung Woche | `sensor` | gebucht minus erfasst; Attribut `tage_ohne_buchung` |
| Abweichung gesamt | `sensor` | gebucht minus erfasst seit Saldo-Start |
| Tracking | `switch` | an, solange eine Arbeitssitzung läuft; schaltet Start und Stopp |
| Jetzt stoppen | `button` | beendet die laufende Arbeitssitzung |
| Sitzung auswählen | `select` | Sitzung für [Formulare](#formulare) und Dienste |
| Arbeitszeit | `calendar` | nur mit [Kalenderansicht](#kalender) |
| Erkennung | `sensor` (Diagnose) | Arbeit, PC aktiv, Unbekannt, Keine Arbeit; Attribute `gruende`, `signale`, `leistung_w`, `grundlast_w` |
| Grundlast, Schlaf-Last des PCs | `sensor` (Diagnose) | gelernte oder fixierte Werte in Watt |
| Laptop-Arbeit erkannt, Startbedingung erfüllt | `binary_sensor` (Diagnose) | Signale der Erkennung |

Die Diagnose-Entitäten gibt es nur mit Erkennung.

### Dienste

Alle heißen `arbeitszeit.<name>`. **Fett** ist Pflicht. Zeiten ohne Zeitzone sind Ortszeit. `session_id` fehlt: die in „Sitzung auswählen“ gewählte Sitzung. `receipt` (Standard `false`) sendet einen Beleg.

| Dienst | Felder | Antwort |
| --- | --- | --- |
| `start` | `start_time` (jetzt) | `session_id` |
| `stop` | `end_time` (jetzt) | – |
| `discard_current` | – | – |
| `add_session` | **`date`**, **`start`**, **`end`**, `end_date` (= `date`), `kind` (`work`, `einsatz`; Standard `work`), `note` | `session_id` |
| `edit_session` | `session_id`, `start`, `end`, `note`, `receipt`; mindestens eines von `start`, `end`, `note` | `session` |
| `delete_session` | `session_id`, `receipt` | `session` |
| `add_absence` | **`start_date`**, **`end_date`**, **`kind`** (`urlaub`, `krank`, `gleittag`, `sonstiges`, `buerotag`), `note`, `force` (`false`), `receipt` | `created`, `skipped`, `holidays` |
| `delete_absence` | **`date`** | – |
| `adjust_balance` | **`hours`** (auch negativ), **`reason`**, `date` (heute) | – |
| `set_booking` | **`date`**, **`hours`** (0 bis 24), `note` | – |
| `delete_booking` | **`date`** | – |
| `edit_einsatz` | `session_id`, `no_credit`, `employer_credit_hours` (leer entfernt), `credit_next_day`, `clear_employer_credit` (`false`), `receipt`; mindestens eine Änderung, `credit_next_day` nur bei Einsätzen über 22:00 | `session` |
| `confirm_einsatz` | **`alarm_time`** (±2 Minuten; braucht Erkennung) | – |
| `import_absence_mail` | **`calendar`**, `content_transfer_encoding` | `result`, `created`, `removed` |
| `export` | **`period`** (`this_week`, `last_week`, `this_month`, `last_month`, `this_year`, `last_year`, `custom`), `from`, `to` (bei `custom` Pflicht) | `path` |

Sitzungen derselben Art dürfen sich nicht überschneiden und nicht in der Zukunft enden. `force` trägt eine Abwesenheit auch über vorhandene Sitzungen oder Abwesenheiten ein. Beispiel:

```yaml
action: arbeitszeit.add_session
data:
  date: "2026-01-05"
  start: "08:00"
  end: "12:30"
```

### Ereignisse

Die Sitzungs-, Einsatz- und Bürotag-Ereignisse gibt es nur mit Erkennung. Zeitpunkte sind ISO-8601 in UTC.

| Ereignis | Daten |
| --- | --- |
| `arbeitszeit_started` | `session_id`, `start` |
| `arbeitszeit_left_desk` | `since`, `cause` (`desk`, `idle`) |
| `arbeitszeit_resumed` | – |
| `arbeitszeit_break_question` | `break_id`, `start`, `end` |
| `arbeitszeit_break_answered` | `break_id`, `status` (`deducted`, `kept`) |
| `arbeitszeit_stopped` | `session_id`, `end`, `reason` (`left`, `now`, `auto`, `pc`, `manual`, `einsatz`) |
| `arbeitszeit_discarded` | `session_id` |
| `arbeitszeit_einsatz_started` | `session_id`, `alarm_at` (bei Bestätigung durch Verlassen) |
| `arbeitszeit_einsatz_ended` | `session_id`, `end` |
| `arbeitszeit_einsatz_check` | `alarm_at` |
| `arbeitszeit_buerotag_detected` | `day` |
| `arbeitszeit_report` (`type: daily`) | `type`, `date`, `tracked_h`, `target_h`, `delta_h` (leer am Bürotag), `balance_h` |
| `arbeitszeit_report` (`type: monthly`) | `type`, `month`, `tracked_h`, `target_h`, `delta_h`, `balance_h`, `absences`, `csv_path` (falls geschrieben) |
| `arbeitszeit_booking_reminder` | `week`, `days` (`datum`, `erfasst_h`, `gebucht_h`, `buerotag`, `laeuft`), `week_h`, `week_target_h`, `balance_h`, `booked_diff_h`, `days_without_booking` |

## Entwicklung

```bash
.venv/bin/pytest                      # alles, ein Worker pro Kern
.venv/bin/pytest -n0 tests/core       # ein Prozess (pdb, einzelner Test)
.venv/bin/pytest tests/core -p no:homeassistant   # die reine Stufe ohne Home Assistant
.venv/bin/pytest -m "not ha"          # ohne die Integrationstests unter tests/ha
.venv/bin/python scripts/check_comments.py
```

`pre-commit install` richtet die Hooks ein. Vor dem Push laufen Lint, die Kommentar-Prüfung und die reine Stufe der Tests; CI führt alles aus. Im Code gibt es keine Kommentare: Entscheidungen stehen in [`docs/adr`](docs/adr/README.md).

### Frontend

Der Quellcode liegt in `frontend/` (TypeScript + Lit). Das gebaute Bundle `custom_components/arbeitszeit/frontend/arbeitszeit.js` ist **eingecheckt**, damit die Installation ohne Build-Schritt funktioniert; der CI-Job `frontend` prüft, dass es zum Quellcode passt.

```bash
cd frontend
npm ci
npm run lint && npm test
npm run build   # schreibt das Bundle; mit einchecken
```
