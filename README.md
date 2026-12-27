# ha-arbeitszeit

Benutzerdefinierte Home-Assistant-Integration „Arbeitszeit“: erfasst Homeoffice-Zeit, erkennt Arbeit am Laptop am Schreibtisch, hält fest, welche Gutschrift der Arbeitgeber für Einsätze noch schuldet, und vergleicht die gearbeiteten Stunden mit den im Firmensystem gebuchten. Ein Zeitkonto führt sie nicht. Ohne Sensoren arbeitet sie im reinen Handbetrieb.

In Entwicklung. Den Stand zeigen die Pull Requests des Repositorys.

- [Voraussetzungen](#voraussetzungen)
- [Installation](#installation)
- [Einrichtung](#einrichtung)
- [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)
- [Täglicher Gebrauch](#täglicher-gebrauch): [Seitenleiste](#seitenleiste), [Nachfragen am Handy](#nachfragen-am-handy), [Einsätze und Bürotage](#einsätze-und-bürotage), [Berichte](#berichte-und-buchungserinnerung)
- [Karten](#karten)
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
| PC-Agent erreichbar (aus oder Ruhezustand) | `binary_sensor` | `on`: der Agent auf dem PC meldet sich, auch im Ruhezustand; `off`: PC aus (`unavailable` zählt nicht als aus) |
| Leistung am Schreibtisch | `sensor` | Leistung in Watt |
| Laptop (Gerätetracker) | `device_tracker` | `home`: der Laptop ist online |
| Monitore (Eingänge) | `sensor` | Zustand als JSON, siehe unten |
| Verstärker (an/aus) | `media_player` | Abzug von der Leistung: 0 W bei `off`, `standby` oder ohne Auswahl, sonst 40 W; fehlt die gewählte Entität oder ist ihr Zustand unbekannt, wird die Leistung nicht ausgewertet |
| Verstärker (Musik läuft) | `media_player` | `playing`: bei gewähltem, eingeschaltetem Verstärker weitere 20 W Abzug |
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

Eine Sitzung beginnt, wenn zwei Minuten lang alles zutrifft: am Schreibtisch, Laptop online, Laptop in Benutzung, PC nicht aktiv. Als Beginn zählt der Anfang dieser zwei Minuten. Kurze Aussetzer des Anwesenheitssensors unter einer Minute zählen dabei als Anwesenheit.

Kommt der Laptop erst innerhalb von zwei Minuten in Benutzung, nachdem der Schreibtisch leer wurde (hingesetzt, eingeschaltet, weggegangen), beginnt die Sitzung in diesem Moment und gilt sofort als „weg“: Nach der Wartezeit kommt die [Frage](#nachfragen-am-handy). Das gilt nicht, wenn der Laptop schon vorher in Benutzung war, bei aktivem PC, während eines Einsatzes, solange der automatische Start [pausiert](#nach-einem-stopp-startet-nichts), direkt nach einem Neustart oder wenn ein Sensor gerade erst wieder bekannt ist. Ohne Antwort hat die Sitzung keine Dauer und wird nicht behalten.

„Laptop in Benutzung“ hängt vom PC-Agenten ab:

| Fall | Nötige Felder |
| --- | --- |
| PC-Agent `on` (Monitor liegt am Laptop) | Anwesenheit, Laptop, PC-Agent, Monitore; für „PC aktiv“ und das Einlernen auch PC online |
| PC-Agent `off` (Leistung liegt über Grundlast plus Schwelle) | Anwesenheit, Laptop, PC-Agent, Leistung; die Verstärker-Felder, wenn ein Verstärker mitgemessen wird |

Ohne das Feld „PC-Agent“ wird nichts erkannt. Die Verstärker-Felder sind optional, aber ein Verstärker an der Messsteckdose muss ausgewählt sein, sonst kann sein Verbrauch als Arbeit zählen oder als Grundlast gelernt werden. Ist ein gewählter Verstärker (oder bei eingeschaltetem Verstärker „Musik läuft“) unbekannt oder fehlt er, wertet die Erkennung die Leistung nicht aus und lernt keine Messwerte ein.

Eine erkannte Sitzung endet, wenn du gehst und nicht zurückkommst (siehe [Nachfragen am Handy](#nachfragen-am-handy)) oder wenn der PC 30 Sekunden lang aktiv ist. Ein PC gilt als aktiv, wenn er wach ist und der Monitor nicht am Laptop liegt, bei PC-Agent `off` bei hoher Leistung. Auch beim Aufwachen mit noch unbekanntem Monitor-Eingang kann er als aktiv gelten. Läuft dabei schon die Frage „Arbeitszeit beenden?“, endet die Sitzung wie sonst, und für die Zeit vom Weggehen bis zum PC kommt die [Pausenfrage](#nachfragen-am-handy).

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

Gespeichert wird jeder geänderte Eingang der Monitore, die der Sensor schon beim Öffnen der Seite gemeldet hat. Es hat geklappt, wenn sich der Dialog ohne Fehler schließt und (bei PC-Agent `on`) unter den Gründen der Erkennung „Laptop-Eingang für Monitor … nicht eingelernt“ für diesen Monitor verschwindet. Ein Monitor, der dabei dunkel wird, gilt als nicht auswertbar.

**Neu einlernen:** „Was hat sich geändert? (PC-Hardware oder Monitore)“ mit „PC-Hardware“ (Standard) oder „Monitore“. Die gelernten Messwerte des Teils werden vergessen; die bisherigen Werte gelten weiter, bis genug neue da sind (je Wert 60 bis 120 Messungen, höchstens eine je Minute in der passenden Lage). Den Fortschritt zeigen die Zähler unter `learner` in der [Diagnose](#diagnose). „Monitore“ betrifft nur die Leistungsmesswerte der Monitore; eingelernte Laptop-Eingänge bleiben.

Die **Grundlast** wird nur gelernt, wenn zugleich gilt: Schreibtisch seit 10 Minuten leer, Verstärker `off`, `standby` oder keiner gewählt, PC aus oder im Ruhezustand, Laptop offline oder Uhrzeit zwischen 01:00 und 05:00, Person zu Hause (falls gewählt).

Solange die Schlaf-Last weder gelernt noch fixiert ist, wird die Grundlast nur bei ausgeschaltetem PC gelernt. Ist nur die Schlaf-Last fixiert und der PC selten lange aus, auch die Grundlast fixieren. Die Last der Monitore wird erst gelernt, wenn Grundlast und Schlaf-Last gelernt oder fixiert sind.

#### Benachrichtigungen

| Feld | Standard | Wirkung |
| --- | --- | --- |
| Benachrichtigungs-Skript | `script.notify_people`, falls vorhanden, als Vorschlag | ohne Skript wird nichts gesendet |
| Personen | die Person aus den Sensoren | ohne beides bekommt niemand etwas |
| Benachrichtigungen | an | aus: es wird nichts gesendet |

**Diese Seite einmal mit ausgefülltem Skriptfeld absenden**, auch wenn der Vorschlag passt: Erst dann ist das Skript gespeichert; ein leeres Feld speichert keines. Einen Ersatz durch persistente Benachrichtigungen gibt es nicht.

#### Verhalten

| Feld | Standard | Wirkung |
| --- | --- | --- |
| Einsätze anrechnen | an | aus: Einsätze zählen nicht zum Ist und werden nicht als offen geführt |
| Kalenderansicht | an | zeigt den [Kalender](#kalender); aus: Kalender weg, Daten bleiben |
| Minuten weg bis zur Nachfrage | 5 (1 bis 120) | Wartezeit, bevor gefragt wird |
| Minuten bis eine unbeantwortete Nachfrage die Sitzung beendet | 60 (1 bis 480) | Ende ist der Zeitpunkt des Weggehens |
| Tagesbericht um | 16:00 | siehe [Berichte](#berichte-und-buchungserinnerung) |
| Buchungserinnerung um | 10:00 | siehe [Berichte](#berichte-und-buchungserinnerung) |

#### Feiertage

Ein Schalter je regional geltendem Feiertag. Augsburger Friedensfest und Buß- und Bettag sind standardmäßig aus, die übrigen an. Die Seite erscheint erst, wenn Feiertage geladen sind.

#### Startdatum

Standard ist der Tag der Einrichtung. Ab diesem Datum beginnen die Wochen, offenen Fragen, Berichte und die CSV.

### Benachrichtigungs-Skript

Alle Benachrichtigungen laufen über dieses Skript; es bekommt `persons` (Liste), `title`, `message` und `data`. Beispiel für `scripts.yaml` (im Editor der Oberfläche ohne die erste Zeile). `person.alex` und `notify.mobile_app_telefon_alex` sind Platzhalter: Trage unter `ziele` deine Person und die `notify.mobile_app_…`-Aktion deines Handys ein.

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

**Von Hand:** Die Seite „Sensoren“ kann leer abgeschickt werden. Den Schalter „Tracking“ einschalten (oder `arbeitszeit.start`); ausschalten beendet die Sitzung.

**Automatisch**, mit den Feldern aus [Schritt 3](#3-was-die-erkennung-braucht):

- PC-Agent `on`: Zuerst den [Laptop-Eingang einlernen](#erkennung), außer der Monitor-Sensor meldet `kvm: laptop`. Dann am Schreibtisch den Monitor auf den Laptop stellen und zwei Minuten arbeiten (nur mit `kvm` eine Minute länger).
- PC-Agent `off`: Es zählt der niedrigste Wert der letzten zwei Minuten, abzüglich Verstärker. Er muss über Grundlast plus Schwelle und unter der Grenze für „PC aktiv“ liegen; erst dann beginnen die zwei Minuten vor dem Start.

Der Sensor „Status“ zeigt dann „Arbeitet“.

## Wenn etwas nicht klappt

### Keine Erkennung

Den Sensor „Erkennung“ (Attribut `gruende`) oder die [Erkennungs-Karte](#arbeitszeit-erkennung) ansehen. Fehlt der Sensor, sind keine [Erkennungs-Sensoren](#2-sensoren) gewählt.

| Grund | Nachsehen |
| --- | --- |
| nicht am Schreibtisch, Anwesenheit unbekannt | Anwesenheitssensor |
| Laptop offline, Laptop-Status unbekannt | Gerätetracker |
| PC-Agent unbekannt | Feld „PC-Agent“ |
| Monitor nicht am Laptop, Monitor-Eingang unbekannt, nicht eingelernt, nicht auswertbar | Monitor-Sensor, [Laptop-Eingang einlernen](#erkennung) |
| Leistung unbekannt | Leistungssensor und die gewählten Verstärker-Entitäten; nach einem Neustart zwei Minuten warten |
| Leistung … W < Schwelle … W | Grundlast unter [Erkennung](#erkennung) |
| PC aktiv | PC ist wach und der Monitor liegt nicht am Laptop, oder die Leistung ist sehr hoch |
| Person unbekannt – Grundlast lernt nicht | Person-Entität |

Ohne Grund startet während eines Einsatzes und [nach einem Stopp](#nach-einem-stopp-startet-nichts) trotzdem nichts.

### Keine Benachrichtigungen

- Wurde die Seite [Benachrichtigungen](#benachrichtigungen) abgesendet, ist der Schalter an und sind Personen gewählt?
- Kennt das [Skript](#benachrichtigungs-skript) die übergebene Person?
- Schlägt das Skript fehl, steht eine Warnung „Notification through …“ im Protokoll.

### Nach einem Stopp startet nichts

Nach einem Stopp von Hand (Dienst, Schalter, Knopf, „Stoppen“ oder Stopp-Antwort auf die Nachfrage), nach „Sitzung verwerfen“ und nach dem Löschen der laufenden Sitzung startet die Erkennung erst wieder, wenn sie einmal sicher gemeldet hat: nicht am Schreibtisch, Laptop nicht in Benutzung oder PC aktiv. Ein unbekannter Wert zählt nicht.

### Diagnose

**Einstellungen → Geräte & Dienste → Arbeitszeit → ⋮ → Diagnose herunterladen.** Mit Erkennung enthält sie Zustand, gelernte Werte, Gründe und die letzten 50 Einträge des Erkennungsprotokolls; die gewählten Entitäten sind geschwärzt.

## Täglicher Gebrauch

Von Hand steuerst du mit dem Schalter „Tracking“, dem Knopf „Jetzt stoppen“ und den [Diensten](#dienste). Mit Erkennung gelten die automatischen Stopps auch für von Hand gestartete Sitzungen.

**Zwei Zahlen:** *Gearbeitet* sind die Arbeitssitzungen (auch Homeoffice am Bürotag), ohne Einsätze; das ist im Firmensystem zu buchen. *Gegen das Soll* zählen für Tag und Woche zusätzlich die [Einsätze](#einsätze-und-bürotage). Für Monat, Jahr oder gesamt gibt es kein Soll.

### Seitenleiste

Der Eintrag „Arbeitszeit“ ist für alle Benutzer sichtbar, auch in der Companion-App. Ganz oben steht die [Start-Stopp-Leiste](#start-stopp-leiste) mit der Zeile zu heute, darunter die offenen Fragen, die Zeile zu den [offenen Einsätzen](#offene-einsätze) und die Woche: „**30:10** h gearbeitet · gebucht 28:15 · noch 1:55 h zu buchen“ (oder „… · gebucht 30:35 · 0:25 h zu viel“, „… · alles gebucht“; ohne Arbeit und ohne Buchung „Nichts zu buchen“; eine abgeschlossene Woche behält ihre Zahlen: „34:53 h gearbeitet · gebucht 34:50 ✓“), darunter „Mit Einsatz 31:40 von 35:00 h“, bei einer Schätzung mit „davon 1:30 h geschätzt“ (ohne Einsatz „von 35:00 h Soll“), und je Tag eine Zeitleiste (Arbeit, Einsatz, abgezogene Pausen als Lücken) mit den gearbeiteten Stunden des Tages; ein Einsatz steht als „+ 0:24 h Einsatz“ darunter. Die Leiste reicht von 6 bis 24 Uhr und beginnt bei Bedarf früher; was über Mitternacht geht, wird am Folgetag weitergezeichnet.

- **Tag antippen**, dann eine Sitzung: Beginn, Ende (24-Stunden-Format; `12`, `800`, `8,00` und `8.00` gehen auch: `12` wird 12:00, Komma und Punkt werden beim Tippen zum Doppelpunkt, beim Verlassen des Felds steht `08:00` da), Notiz, speichern oder löschen. Gehen die Zeiten über Mitternacht, wählst du für Beginn und Ende den Tag. Ein laufender erkannter Einsatz endet mit dem Alarm; ist der Alarm nach einem Neustart nicht mehr `on` und der Einsatz noch offen, kannst du hier sein Ende eintragen (auch über `arbeitszeit.edit_session`; Notiz, Beginn und Anrechnung werden zusammen mit dem Ende in einem Schritt gespeichert; nicht vor dem Beginn, nicht in der Zukunft). Beim Ändern und bei Zeiten über Mitternacht steht die Dauer dabei.
- **Pausen** lassen sich jederzeit zwischen „Abgezogen“ und „Zählt als Arbeit“ umschalten.
- **Einsatz:** bestätigen, „Als Arbeitszeit anrechnen“ und Stunden laut Arbeitgeber (leer entfernt sie, der Einsatz ist dann wieder offen). Am Eintrag steht „geschätzt 0:23 h“, solange die Gutschrift fehlt.
- **Rückblick:** Der Knopf neben der Wochennavigation zeigt ein Jahr auf einen Blick: je Monat eine Zeile (neuester oben, mit seinen Stunden zu Hause), je Woche eine Kachel („9.–15.“); eine Woche gehört zum Monat ihres Freitags. Oben steht „3 Wochen offen“ oder „Alles eingetragen“, die fehlenden Stunden und Gutschriften, je Jahr die Stunden zu Hause und die eingetragenen. Kacheln: „läuft“ (diese Woche), „fehlt“ (gearbeitet, nichts gebucht), „−0:59“/„+0:48“ (mehr als 15 Minuten zu wenig oder zu viel), „Einsatz“ (Formular nicht abgegeben oder Gutschrift länger als 14 Tage nach der Abgabe offen; ein Einsatz steht in der Woche, in der er begann), „Urlaub“ oder eine andere Abwesenheit („frei“ bei mehreren), „–“ (nichts) und ✓ (erledigt). Ein Tipp öffnet die Woche (bei offenen Stunden mit „Woche buchen“); „Ansehen“ öffnet die neueste offene. Dort führen „Zurück zum Rückblick“ und „Nächste offene: …“ weiter; die Zurück-Taste des Browsers geht einen Schritt zurück. Angezeigt werden die letzten 12 Monate, „Ältere anzeigen“ zeigt den Rest; die Überschrift zählt alle Wochen.
- **Insgesamt** (nur in der laufenden Woche): „Insgesamt gebucht 120:10 von 123:35 h (bis 20.12.)“ über alle abgeschlossenen Wochen ab dem Startdatum und die laufende, sobald sie eine Summe hat. Darunter die Wochen, in denen weniger gebucht als gearbeitet ist, je mit den offenen Stunden, danach die zu hoch gebuchten („1:11 h zu viel“); ein Tipp öffnet die Woche mit „Woche buchen“. Mehr als drei klappen hinter „alle anzeigen“ weg. Eine zu viel gebuchte Woche verdeckt keine offene.
- **Für \<Tag> eintragen:** Arbeit, Einsatz (endet die Zeit vor dem Beginn, zählt das Ende für den Folgetag), „Abwesenheit oder Bürotag“ (auch entfernen; gehört der Tag zu einem längeren Zeitraum, entfernt „Ganzen Zeitraum entfernen“ alle Tage gleicher Art und Notiz, über Wochenenden, Feiertage und Tage ohne Soll hinweg (ein Bürotag nicht: er verbindet sich nie über ein Wochenende), nach einer Rückfrage mit erstem und letztem Tag und der Zahl der Tage).
- **Überschneidung:** Wird von Hand ein Einsatz über erfasste Arbeit (oder Arbeit über einen Einsatz) eingetragen oder geändert, ein Einsatz bestätigt oder ein unbestätigter durch Stunden laut Arbeitgeber bestätigt, warnt das Panel: „Überschneidet sich mit Arbeit 08:00–11:00. Diese Zeit zählt doppelt. Trotzdem speichern?“ mit „Trotzdem speichern“ und „Abbrechen“. Überschneidungen unter einer Minute zählen nicht. Gekürzt wird nichts von Hand; wer die Zeit nur einmal zählen will, ändert die Arbeit selbst. Die Dienste warnen nicht.
- **Lange Zeiten:** Von Hand eingetragene Arbeit über 12 Stunden (auch der weit zurückgesetzte Beginn einer laufenden) fragt einmal nach. Liegt das Ende wieder nach dem Beginn, springt der Tag des Endes auf den Tag des Beginns zurück.
- **Stundenfelder** (gebuchte Stunden der Woche, Stunden laut Arbeitgeber) lesen `7,45` als 7:27; beim Tippen steht „= 7:27 h“ darunter.
- **Woche:** Ein Feiertag zeigt seinen Namen. Die Tageszeilen zeigen nur Stunden. „Gespeichert“ erscheint dort, wo du gerade etwas getan hast: im geöffneten Tag oder unter der Wochenleiste.
- **Geplant:** Unter der Woche stehen die kommenden Abwesenheiten, je Zeitraum eine Zeile wie „Urlaub 03.08.–14.08. · 10 Tage“ (Zahl der eingetragenen Tage), gleich ob im Panel, per Dienst oder per Urlaubsmail eingetragen. Ein begonnener Zeitraum bleibt stehen, solange Tage nach heute folgen. Ein Tipp öffnet Woche und Tag des Beginns.
- **⋯:** „CSV herunterladen“ (siehe [CSV-Export](#csv-export)).

### Start-Stopp-Leiste

Status, bei laufender Sitzung „seit 09:00 · 0:45 h“ (abgezogene Pausen zählen nicht; bei einem Beginn vor heute mit Wochentag) und ein Knopf: „Starten“ oder „Stoppen“, auch während du weg bist oder eine Frage offen ist. Während eines bestätigten Einsatzes gibt es keinen Knopf. Der Knopf macht dasselbe wie `arbeitszeit.start` und `arbeitszeit.stop`, aber nur, wenn der angezeigte Stand noch stimmt; sonst kommt „Der Stand hat sich inzwischen geändert.“ und die Leiste lädt neu. Nach einem Tipp nimmt er erst wieder etwas an, wenn der neue Stand da ist und dann eine Sekunde vergangen ist, sonst nach etwa zehn Sekunden; ebenso eine Sekunde lang nach jedem Wechsel zwischen „Starten“ und „Stoppen“. Läuft ein bestätigter Einsatz, startet und stoppt die Leiste nichts; ein unbestätigter Alarm ändert an der Arbeitssitzung und am Knopf nichts. Die Leiste steht in der Seitenleiste und in der Karte „Übersicht“.

Darunter steht, auch wenn eine andere Woche angezeigt wird, „Heute 5:20 h · noch 1:40 h“: gearbeitete Zeit samt Einsatz und was zum Soll fehlt, ab erreichtem Soll nur noch „Heute 7:12 h“. An einem Bürotag, Gleittag oder anderen Abwesenheitstag stehen nur die Stunden. Bei Soll 0 und nichts Angerechnetem fehlt die Zeile.

### Nachfragen am Handy

Eine erkannte Sitzung zählt sofort. Ein Tipp auf eine Benachrichtigung öffnet das Panel „Arbeitszeit“; Fragen bleiben dabei stehen.

- **Laufende Sitzung** (Tag `arbeitszeit_session`): Aktionen „Stoppen“ und „Sitzung verwerfen“. Der Text lautet „Arbeitszeit läuft seit 13:05“; unter Android bleibt die Meldung stehen und die Stoppuhr zeigt die Zeit des Tages (sie springt, wenn sich die Summe anders als durch Zeitablauf ändert, etwa nach einer Rückkehr oder einer Korrektur im Panel). Nach „Sitzung verwerfen“ meldet das Handy „Verworfen: 07:55–14:00“ mit „Rückgängig“: Innerhalb von fünf Minuten läuft die Sitzung mit Beginn, Pausen und Notiz weiter, solange seither keine andere Sitzung und kein bestätigter Einsatz begonnen hat; sonst wird sie zum Zeitpunkt des Verwerfens beendet wiederhergestellt. Das geht 24 Stunden lang, auch nach einem Neustart, nur für die zuletzt verworfene Sitzung. Würde sie sich mit etwas überschneiden, ändert sich nichts und die Meldung sagt warum.
- **Weg vom Schreibtisch** oder Laptop nicht mehr in Benutzung (Tag `arbeitszeit_frage`): nach der Wartezeit „Als ich gegangen bin (10:05)“, „Jetzt“ oder „Weiterarbeiten“. Ohne Antwort endet die Sitzung zum Zeitpunkt des Weggehens. Nach „Weiterarbeiten“ wird erst wieder gefragt, wenn der Anlass einmal vorbei war: zwei Minuten ununterbrochen zurück am Schreibtisch (kurz vorbeigehen zählt nicht) oder, bei unbenutztem Laptop, der Laptop wieder in Benutzung und du am Schreibtisch.
- **Fragen im Panel:** Die Frage „Weg seit 12:05. Arbeitszeit beenden?“ und die Zwei-Stunden-Frage stehen auch unter „Offene Fragen“ mit denselben Antworten wie am Handy. Eine Antwort an einer Stelle beantwortet die andere mit. Die Statusleiste (Panel und Karte) zeigt „Weg seit 12:05“, auch vor der Frage; „Stoppen“ beendet die Sitzung sofort. Blockiert nur die Regel „erst nach kurzem Verlassen des Schreibtischs“ den automatischen Start, steht dort „Inaktiv · startet erst wieder automatisch, wenn du den Schreibtisch kurz verlässt“, und „Start erlaubt“ auf der Karte „Erkennung“ zeigt „Pausiert“. „Starten“ geht weiterhin.
- **Zurück während der Frage:** Die Pausenfrage „Pause 10:05–10:45 (40 min) abziehen?“ mit „Ja, abziehen“ und „Nein, war Arbeit“ ersetzt sie. Unbeantwortet zählt die Pause als Arbeit. Beantwortbar bleibt sie, bis die nächste Pause erkannt wird.
- **Nicht gezählte Zeit:** Endete eine Sitzung, weil „Arbeitszeit beenden?“ unbeantwortet blieb, und beginnt am selben Tag wieder Arbeit (erkannt oder von Hand), fragt das Handy einmal „12:03–13:32 nicht gezählt. War das Arbeit?“ (Tag `arbeitszeit_luecke_…`) mit „War Arbeit“ und „War Pause“; die Frage steht auch unter „Offene Fragen“. „War Arbeit“ zieht den Beginn der neuen Sitzung auf das Ende der alten zurück, auch wenn die neue schon beendet ist. Trägst du in der Lücke Arbeit oder einen Einsatz ein, verschwindet die Frage. Verwirfst du einen Fehlstart, fragt das Handy beim nächsten Start am selben Tag nach der ganzen Lücke. Mit „Rückgängig“ gehört die Frage wieder zur wiederhergestellten Sitzung. Unbeantwortet oder bei „War Pause“ zählt die Zeit nicht. Die Frage gilt bis Mitternacht und verfällt, wenn eine der beiden Sitzungen an dieser Stelle geändert oder gelöscht wird. Nach „Als ich gegangen bin“, „Jetzt“, „Stoppen“, PC, Einsatz oder der Zwei-Stunden-Frage kommt sie nicht.
- **Weg vom Schreibtisch und Rückkehr:** „nicht am Schreibtisch“ zählt erst, wenn der Sensor eine Minute lang ohne Unterbrechung nichts sieht; dann gilt es ab dem ersten Moment, die Fünf-Minuten-Frist läuft also vom Weggehen. Kürzere Aussetzer (der Radarsensor verliert still Sitzende oft für ein paar Sekunden) gelten als Anwesenheit. Die Rückkehr zählt nach zwei Minuten am Schreibtisch, Aussetzer eingerechnet; die Pause endet beim ersten Signal der Rückkehr. Mehrere kurze Besuche mit Lücken unter einer Minute zählen zusammen, ein einzelner kurzer Besuch nicht: Läuft die Frist für Start oder Rückkehr gerade ab, während der Sensor schon wieder nichts sieht, wartet sie, bis das entschieden ist. Bei einem Start von Hand (oder einer übernommenen Sitzung) bei leerem Schreibtisch gibt es keine Nachfrage nach fünf Minuten: Zwei Stunden nach dem Start fragt das Handy „Arbeitszeit läuft seit 18:00. Noch dabei?“ mit „Weiterarbeiten“ und „Jetzt beenden“, nach „Weiterarbeiten“ zwei Stunden später wieder. Ohne Antwort innerhalb einer Stunde endet die Sitzung zum Zeitpunkt der Frage. Saßt du zwischendurch am Schreibtisch, gelten die normalen Regeln; PC-Nutzung und ein bestätigter Einsatz beenden sie wie sonst. Ist der Schreibtisch beim Start unbekannt, ändert sich nichts. Laptop, PC, Einsatz und Bürozone werden nicht verzögert.
- Erledigte Fragen verschwinden vom Handy. Jeder Knopf gilt nur für die Sitzung, den Einsatz und die Frage, zu der seine Meldung gehört: „Stoppen“, „Sitzung verwerfen“, „Rückgängig“, die Antworten auf „Arbeitszeit beenden?“ und „Beendet (jetzt)“ ändern nichts, wenn diese Sitzung nicht mehr läuft, ein anderer Einsatz läuft oder die Frage von einer früheren Abwesenheit stammt. Dasselbe gilt für Meldungen, die eine ältere Version geschickt hat. Eine zu späte Antwort meldet „Nicht übernommen: …“.

Außerdem kommen Meldungen zur Erkennung (z. B. „Grundlast geändert“), zu Bürotagen, die Rückfrage „Einsatz läuft noch?“ nach einem Neustart, Urlaubsmails und die Berichte.

### Offene Einsätze

Unter den Fragen steht eine Zeile wie „2 Formulare offen · 1 Gutschrift offen“. Antippen zeigt die Einsätze, zuerst die mit offenem Formular, dann nach Datum; ein Tipp auf eine Zeile zeigt „Abgegeben“, die Stunden laut Arbeitgeber (höchstens 24:00 je Einsatz), „Nicht angerechnet“ und die Schätzung. Nach „Abgegeben“ heißt sie „Gutschrift offen seit 16.12.“; Stunden und „Nicht angerechnet“ gehen in beiden Schritten, „Doch nicht abgegeben“ nimmt die Abgabe zurück. Nach jeder Antwort bleibt die Zeile an ihrem Platz mit „Rückgängig“, bis die Liste zugeklappt oder die Seite verlassen wird; ein direkt folgender Tipp wird kurz ignoriert. Hat inzwischen jemand anderes den Einsatz geändert, wird weder gespeichert noch zurückgenommen. Ein unbestätigter, beendeter Einsatz steht bei den offenen Fragen mit „Bestätigen“ und „Löschen“; die Entfernung 24 Stunden nach dem Ende bleibt. Am Eintrag steht, wie ein Einsatz erledigt wurde: „angerechnet 3:00 h“, „angerechnet 0:43 von 1:28“ oder „nicht angerechnet“.

### Einsätze und Bürotage

- **Einsatz:** Der Alarm legt eine unbestätigte Einsatz-Sitzung an, sie endet mit dem Alarm. War die Person beim Alarm zu Hause und verlässt innerhalb von 10 Minuten, während der Alarm noch läuft, das Haus, wird der Einsatz bestätigt (nach einem Neustart auch, wenn der Alarm schon als `off` bekannt ist; ist er noch unbekannt, wartet die Bestätigung auf den ersten bekannten Wert: bei `on` zählt ein Verlassen innerhalb der zehn Minuten, auch wenn sie inzwischen abgelaufen sind, aber nur, wenn die Person bei diesem Wert noch weg ist; bei `off` kommt die Rückfrage, und ein Verlassen danach, noch innerhalb der zehn Minuten nach dem Alarm, bestätigt weiter, außer die Person war schon während des unbekannten Werts weg); eine laufende Arbeitssitzung endet dann zum Alarmzeitpunkt (oder früher, wenn du schon vorher weg warst). Hast du die Arbeit nach dem Alarm schon gestoppt, endet auch diese Sitzung zum Alarmzeitpunkt; eine, die erst danach begann, entfällt, und Pausen darin werden gekürzt oder entfernt, auch in einer noch offenen Sitzung, die der Einsatz beendet; eine Pausenfrage zeigt danach die gekürzten Zeiten, bei entfernter Pause verschwindet sie. Hast du den Beginn des noch unbestätigten Einsatzes geändert, endet die Arbeit zu diesem Beginn; Arbeit, die vor dem Alarm beendet war, wird dadurch nie gekürzt oder gelöscht, und eine laufende Sitzung, die nach dem neuen Beginn begann, endet zum Alarm. `arbeitszeit.confirm_einsatz` sucht weiter nach dem Alarmzeitpunkt. Die Arbeitssitzung bleibt bei der nachträglichen Bestätigung durch `arbeitszeit.confirm_einsatz` unverändert. Unbestätigte Einsätze werden 24 Stunden nach ihrem Ende verworfen (bei einem später eingetragenen Ende ab dem Zeitpunkt des Eintrags). Solange der Alarm nach dem Start noch unbekannt oder nicht verfügbar ist, entscheidet nichts: Ist der erste bekannte Wert `on`, läuft derselbe Einsatz ohne Meldung weiter, bestätigt oder nicht, auch nach mehreren Neustarts hintereinander und nach dem Neuladen. Ist er `off` oder bleibt er fünf Minuten unbekannt, kommt die Rückfrage; wird er danach `on`, ohne je als `off` bekannt gewesen zu sein, läuft der Einsatz weiter und die Rückfrage verschwindet. War der Alarm bekannt `off` und wird wieder `on`, ist es ein neuer Einsatz. Ist der Alarm nach einem Neustart nicht `on`, kommt die Rückfrage „Einsatz läuft noch?“ (Tag `arbeitszeit_einsatz`, Knopf „Beendet (jetzt)“ beendet ihn zum Zeitpunkt des Tipps), auch an freien Tagen. Sie verschwindet, sobald sie erledigt ist: Knopf, Sensor „Einsatzende“ `on`, Ende im Panel oder mit `arbeitszeit.edit_session`, Löschen oder ein neuer Alarm. Entfällt der Einsatz dabei, weil die Tage frei sind, antwortet `edit_session` ohne Fehler mit der Bezeichnung (Beginn bis eingetragenes Ende). „Einsatz erkannt“ und „Einsatz beendet“ gibt es nicht; die Ereignisse `arbeitszeit_einsatz_started`, `_ended` und `_check` bleiben.
- **Einsatz an freien Tagen:** Endet ein erkannter Einsatz, wird seine Sitzung entfernt, wenn alle betroffenen Tage frei sind: der Tag des Alarms, der Tag danach und der Einsatztag (22:00 bis 22:00), in dem er endet. Frei ist ein Tag mit Soll 0, der kein Bürotag ist: Wochenende, Feiertag, Urlaub, Krank und Sonstiges. Ein Bürotag oder Gleittag macht den Tag nie frei, auch bei Soll 0. Bis dahin ist der Einsatz sichtbar, sperrt die Erkennung und beendet oder kürzt laufende Arbeit wie sonst. Behalten wird ein Einsatz mit Notiz oder Stunden laut Arbeitgeber, ein bearbeiteter und ein von Hand eingetragener. Ein späteres `arbeitszeit.confirm_einsatz` für den Alarm läuft ohne Fehler durch und bringt nichts zurück; ebenso spätere Änderungen an Abwesenheiten. Bereits gespeicherte Sitzungen bleiben unberührt.
- **Gutschrift:** Der Arbeitgeber schreibt die Stunden eines Einsatzes selbst gut, meist eine Woche oder später. Jeder beendete, bestätigte Einsatz ab dem Startdatum bleibt deshalb offen, auch am Bürotag, bis seine Stunden laut Arbeitgeber gespeichert sind (auch 0) oder er auf „Nicht angerechnet“ steht. Beides ist am Eintrag änderbar. Gespeicherte Stunden heben „Nicht angerechnet“ auf und bestätigen einen unbestätigten Einsatz; mehr als 24:00 je Einsatz werden abgelehnt. Gebucht wird dafür nichts.
- **Schätzung, solange offen:** An einem Tag mit Soll füllt der Einsatz den Tag höchstens bis zum Soll auf (abzüglich dessen, was für den Tag [einzutragen](#einzutragen) ist, und der Gutschriften anderer Einsätze), am Bürotag zählt seine volle Dauer, an einem Gleittag bis zum normalen Tagessoll, an anderen Tagen ohne Soll 0. Ein Einsatztag reicht von 22:00 des Vortags bis 22:00, weil alles ab 22:00 nach deutschem Recht für den Folgetag zählt: Ein Einsatz über 22:00 wird dort geteilt, jeder Teil nach der Regel seines Einsatztags geschätzt.
- **Gutschrift gespeichert:** Es zählt genau dieser Wert, als Ganzes am Einsatztag, in dem der Einsatz endet, und ersetzt die Schätzung.
- **Bürotag:** Ist die Person an einem Tag zusammen eine Stunde in der Büro-Zone, wird ein Bürotag eingetragen und gemeldet, mit „Rückgängig“. Ein Bürotag hat kein Soll; Homeoffice-Arbeit daran zählt wie an jedem Tag. Dafür muss außer Person und Büro-Zone mindestens ein Erkennungs- oder Einsatz-Sensor gewählt sein. Die Zone überschreibt keine vorhandene Abwesenheit; eintragen und entfernen lässt er sich in der Seitenleiste unter „Abwesenheit oder Bürotag“ (oder mit `arbeitszeit.add_absence` / `arbeitszeit.delete_absence`).
- **Abwesenheiten:** Urlaub, Krank, Sonstiges, Gleittag und Bürotag setzen das Soll auf 0. Ein Gleittag ist für Einsätze nie frei.

### Berichte und Buchungserinnerung

Alle Zahlen stammen aus der Abrechnung. Zu jedem Bericht gibt es ein [Ereignis](#ereignisse); ohne Skript oder bei ausgeschalteten Benachrichtigungen gibt es nur das Ereignis. Die Texte sind fest eingebaut.

- **Tagesbericht** zur eingestellten Zeit oder 30 Minuten nach dem letzten Stopp, falls später: „Heute 7:12 h · Woche 28:15 von 35:00 h“. Eine laufende Arbeitssitzung oder ein bestätigter Einsatz verschiebt ihn; ein laufender unbestätigter Einsatz hält nur den Bericht seines Starttags an. Nach Mitternacht gehört er noch zum Tag der Sitzung. Kein Bericht an einem Tag mit Soll 0 und ohne Arbeit oder an einem Gleittag ohne Arbeit; Einsatzzeit zählt hier mit.
- **Buchungserinnerung** am [Ausgleichstag](#einzutragen), also Freitag (auch als Bürotag) oder dem letzten Tag davor, der nicht abwesend oder Feiertag ist (wird er erst nachträglich frei, trotzdem am Freitag), einmal je Woche. Ist die ganze Woche abwesend, kommt keine. Sie darf liegen bleiben, bis du Feierabend machst: „Diese Woche zu buchen: 28:15 h (Stand 10:00)“, darunter die [Einträge](#einzutragen), „1 Einsatz-Formular offen (Mi 16.12.)“, „1 Gutschrift offen (Fr 18.12.)“ und gegebenenfalls „Vorwoche: noch 3:25 h“. „Woche gebucht“ speichert für die genannten Wochen die Stunden zum Zeitpunkt des Tipps (beide in einem Schritt). Wurde eine Buchung inzwischen eingetragen oder geändert, wird nichts überschrieben und eine Meldung nennt den gespeicherten Wert. Ein Tipp auf die Nachricht oder auf „Öffnen“ zeigt das Formular „Woche buchen“. Ist nichts zu buchen, aber ein Formular oder eine Gutschrift offen, kommt sie ohne „Woche gebucht“; ist auch nichts offen, kommt sie erst, sobald es an diesem Tag etwas zu melden gibt, bei offenen Stunden ab 5 Minuten, damit sie gleich die Einträge nennt. Einmal gesendet, wird sie nicht erneut gesendet oder nachgeführt. „Woche gebucht“ aus einer älteren Erinnerung lässt eine neuere stehen. Einen Wochenbericht gibt es nicht.
- **Wochenbuchung:** Gebucht wird eine Summe je Woche (Montag bis Sonntag, höchstens 168:00). Zu buchen sind die gearbeiteten Stunden der Woche, ohne Einsätze. Die Woche in der Seitenleiste zeigt „30:10 h gearbeitet · gebucht 28:15 · noch 1:55 h zu buchen“. Weicht eine gebuchte Woche höchstens 15 Minuten ab, gilt sie überall als vollständig gebucht (Wochenzeile, offene und zu viel gebuchte Wochen, „Vorwoche“, Monatsbericht, Erinnerung); ohne Buchung bleibt sie offen, und „x von y“ zeigt weiter die genauen Werte. „Woche buchen“ öffnet ein Feld für die Woche und eines für die Vorwoche, solange dort Stunden offen sind. Ein Feld zeigt die gespeicherte Summe oder ist leer; „30:10 übernehmen“ daneben trägt die gearbeiteten Stunden ein. „Speichern“ speichert nur die geänderten Felder, beides oder nichts, und fragt nach, wenn sich ein Wert inzwischen geändert hat; ein geleertes Feld entfernt die Buchung samt den Notizen älterer Buchungen. Ältere Buchungen je Tag werden beim Laden je Woche addiert, ihre Notizen bleiben gespeichert.

#### Einzutragen

Ab dem Ausgleichstag der laufenden Woche und für vergangene Wochen nennt die Woche (auch im Formular „Woche buchen“), solange sie nicht als vollständig gebucht gilt (also auch bei mehr als 15 Minuten zu viel), die Einträge für das Firmensystem:

> - Mo–Di: Ganztägige Mobilarbeit (14:00 h)
> - Mi: Anteilige Mobilarbeit 2:30 h (bis zum Einsatz)
> - Fr: Anteilige Mobilarbeit 8:35 h (Rest der Woche)

- **Ausgleichstag** ist Freitag, auch als Bürotag. Ist er sonst abwesend oder Feiertag, der letzte Tag davor, für den das nicht gilt.
- **Einsatztag** (bestätigter, angerechneter Einsatz; ein Einsatz ab 22:00 gehört zum Folgetag, sein Beginntag ist ein normaler Tag):
  - Mit Arbeit vor dem ersten Alarm des Tages wird genau diese eingetragen („bis zum Einsatz“); der Rest geht in den Ausgleich, sonst würde die Gutschrift kleiner. Liegt sie höchstens 15 Minuten neben dem Tagessoll, ist der Tag ganztägig. Zählt für den Tag auch ein Einsatz, der am Vorabend begann, wird höchstens das Tagessoll abzüglich seiner Dauer eingetragen, auch wenn das knapp unter einem ganzen Tag liegt; dauerte er mehr als 5:00 h, wird nichts eingetragen.
  - Mit Arbeit nur danach (Einsatz in der Nacht) wird das Tagessoll abzüglich der Dauer der Einsätze des Tages eingetragen, höchstens die Arbeit des Tages („nach dem Einsatz“). Dauern sie zusammen mehr als 5:00 h, wird nichts eingetragen. Beispiel: 23:33–00:05 und am Folgetag 7:10 gearbeitet ergibt 6:28.
- **Jeder andere Arbeitstag zu Hause** mit Arbeit: ganztägig mit dem Tagessoll. Sind das zusammen mehr als 15 Minuten über der Woche, entfallen die Tage mit der wenigsten Arbeit.
- **Ausgleich:** die Stunden der Woche abzüglich der übrigen Einträge; bis 15 Minuten um das Tagessoll ganztägig, sonst anteilig und auf die Minute.
- Arbeit am Bürotag, Wochenende, Feiertag oder bei Abwesenheit zählt nur im Ausgleich.
- Unter 5 Minuten wird kein Eintrag vorgeschlagen, auch kein ganzer Tag bei einem so kleinen Tagessoll.
- **Monatsbericht** am 1. um 10:00 (fest) für den Vormonat: gearbeitete Stunden, getrennt davon die Einsatzstunden (der geschätzte Teil ist genannt), Abwesenheiten, die abgeschlossenen, nicht vollständig gebuchten Wochen ab dem Startdatum, die den Monat berühren („Noch zu buchen: ab 07.12. 12:00 h“), und die offenen Einsätze des Monats, getrennt nach „Formular noch abzugeben: …“ und „Gutschrift offen: Di 24.11. 21:30–23:20“. Er schreibt auch die [CSV-Datei](#csv-export) des Vormonats; die Aktion „CSV im Panel“ öffnet die Seitenleiste mit dem Export des berichteten Monats.
- **Neustart:** Jeder Bericht kommt höchstens einmal. War Home Assistant zur Fälligkeit aus, wird er nur am selben Kalendertag nachgeholt.

Sitzungen ändern, löschen und Einsätze bearbeiten gehen im Panel: Tag antippen, Sitzung antippen, ändern und „Speichern“, oder „Löschen“. Hat jemand denselben Wert inzwischen anders gespeichert, speichert das Panel nichts und fragt mit beiden Werten, welcher gelten soll (etwa „Das Ende wurde inzwischen auf 15:00 geändert.“ mit „Meinen Wert speichern (14:50)“ und „15:00 übernehmen“). Das Ende eines seit Tagen offenen Einsatzes lässt sich auf jeden Tag bis heute setzen. Automatisierungen rufen die Dienste `edit_session`, `delete_session` und `edit_einsatz` auf; sie prüfen nicht auf inzwischen geänderte Werte.

Beim Update: die Skripte aus den entfernten Blueprints „Abwesenheit eintragen“, „Sitzung nachtragen“, „Saldo-Korrektur“, „Gebuchte Stunden“, „Sitzung korrigieren“ und „Einsatz bearbeiten“ samt diesen Blueprints und eigene Dashboard-Karten dafür oder mit „Sitzung auswählen“ entfernen; Automatisierungen mit `set_booking`, `delete_booking` oder `receipt` anpassen. Nach dem Neustart eine noch offene Seite neu laden.

Update auf 1.3.0: Saldo, Bürozeit und die Frage nach dem Anrechnungstag entfallen. Gespeicherte Bürozeiten, Saldo-Korrekturen, ein Anfangssaldo, eine offene Bürozeit-Nachfrage und ein gewählter Anrechnungstag werden ignoriert und beim nächsten Speichern verworfen. Sitzungen, Pausen, Abwesenheiten, Wochenbuchungen, Stunden laut Arbeitgeber, „nicht angerechnet“ und das Startdatum bleiben unverändert; beendete Einsätze ohne Stunden laut Arbeitgeber erscheinen als offen. Bis 1.1.1 gebuchte Wochen wurden mit Arbeit plus Einsatz verglichen, jetzt nur noch mit der Arbeit: Eine ältere Woche kann deshalb „zu viel gebucht“ zeigen; die gespeicherte Summe bleibt unverändert. Eigene Dashboards und Automatisierungen anpassen, die Saldo-Sensoren, entfernte Attribute oder Ereignisfelder, `credit_next_day` oder die Büro-Dienste (`adjust_balance`, `delete_adjustment`, `set_office_hours`, `delete_office_hours`) verwenden.

## Karten

Die Karten kommen mit der Integration und brauchen keine eigene Ressource. Hinzufügen: Dashboard bearbeiten → Karte hinzufügen → nach „Arbeitszeit“ suchen. Im Editor lassen sich Titel und Schalter ändern.

Jede Karte hat diese Optionen:

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `type` | Text | – | Kartentyp |
| `title` | Text | je Karte | Überschrift; `""` blendet sie aus (nur in YAML) |

Die Karten laden bei Änderungen der Daten und alle 60 Sekunden neu. Ein Tipp auf „Übersicht“ oder „Woche“ (oder Enter auf ihrem Inhalt) öffnet die Seitenleiste.

### Arbeitszeit: Übersicht

Oben die [Start-Stopp-Leiste](#start-stopp-leiste) mit der Zeile zu heute, darunter die Woche („30:10 h gearbeitet“, „Mit Einsatz 31:40 von 35:00 h“). Standard-Titel „Arbeitszeit“.

```yaml
type: custom:arbeitszeit-summary
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_today` | Bool | `true` | Zeile „Heute …“ |
| `show_week` | Bool | `true` | Kachel „Woche“ |

### Arbeitszeit: Woche

Die laufende Woche als Balken je Tag mit Einsatz, darüber die gearbeiteten Stunden und gegebenenfalls „Mit Einsatz …“. Standard-Titel „Woche“.

```yaml
type: custom:arbeitszeit-week
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_einsatz` | Bool | `true` | Einsatz-Anrechnung als eigener Balkenteil; die Zahl je Tag ist immer die gearbeitete Zeit |

### Arbeitszeit: Sitzungen

Dieselbe Wochenansicht wie in der [Seitenleiste](#seitenleiste), ohne die offenen Fragen; passt auch in eine schmale Spalte. Standard-Titel „Sitzungen“.

```yaml
type: custom:arbeitszeit-sessions
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_breaks` | Bool | `true` | Pausen in Zeitleiste und Sitzungen anzeigen und umschalten |

### Arbeitszeit: Erkennung

Urteil, Gründe, Signale und Leistung der Erkennung. Braucht eine eingerichtete Erkennung. Standard-Titel „Erkennung“.

```yaml
type: custom:arbeitszeit-detection
```

| Option | Typ | Standard | Wirkung |
| --- | --- | --- | --- |
| `show_signals` | Bool | `true` | Signale und Leistung anzeigen |

## Urlaub per Mail

Eine ganztägige Einladung mit dem Titel „Urlaub“ an ein eigenes Postfach weiterleiten, das als IMAP-Eintrag eingerichtet ist. Den Blueprint [`urlaub_mail_importieren.yaml`](https://github.com/l0rdsami/ha-arbeitszeit/blob/main/blueprints/automation/urlaub_mail_importieren.yaml) importieren, eine Automatisierung anlegen und als „Urlaubs-Postfach“ diesen Eintrag wählen.

- Die Einladung (UID) bucht Urlaub für ihre Tage. Eine höhere Versionsnummer ersetzt ihn, eine Absage entfernt ihn.
- Tage ohne Sollzeit im Arbeitszeitmodell (z. B. ein freies Wochenende) und Feiertage werden übersprungen.
- Die Weiterleitung muss den Kalenderteil (`text/calendar`) enthalten; Mails ohne ihn werden ohne Meldung übergangen.
- Unklare Art (anderer Titel, Termin mit Uhrzeit), Kollision mit Abwesenheit oder Sitzung, oder unbrauchbare Mail: Die Mail bleibt ungelesen, nichts wird gespeichert, eine Benachrichtigung sagt, was zu tun ist (nur mit Skript und eingeschalteten Benachrichtigungen).
- Daten der Teilnehmer werden nie gespeichert.

## Kalender

Mit der Option „Kalenderansicht“ erscheinen die Sitzungen im Kalender der Integration. Er ist nur zum Ansehen; Sitzungen ändert man in der Seitenleiste.

Der Kalender-Trigger `end` erkennt das Ende der Arbeit nicht; baue darauf keine Automatisierungen. Nimm das Ereignis `arbeitszeit_stopped`. Ohne Erkennung löst ein Stopp kein Ereignis aus.

## CSV-Export

`arbeitszeit.export` und „CSV herunterladen“ in der Seitenleiste schreiben eine Zeile je Kalendertag. Der Zeitraum beginnt frühestens am Startdatum und endet spätestens heute; bleibt nichts übrig, kommt eine Fehlermeldung.

- **Ort:** `arbeitszeit/arbeitszeit_<von>_<bis>.csv` im lokalen Medienordner (unter Home Assistant OS `/media`). Derselbe Zeitraum überschreibt seine Datei.
- **Format:** Trennzeichen `;`, UTF-8 mit BOM, Datum `TT.MM.JJJJ`, Stunden dezimal mit Komma und zwei Stellen. Leere Zellen heißen „kein Wert“.
- **Spalten:** Datum, Wochentag, Art, Beginn, Ende, Pausen, Gearbeitet, Einsatz angerechnet, Ist (Summe), Einsatz geschätzt („ja“ oder leer). Notizen und Kennungen fehlen.
- **Inhalt:** Art ist „Feiertag“ oder die Abwesenheit. Beginn und Ende sind erster Start und letztes Ende der Arbeit an dem Tag (über Mitternacht: `24:00`); Ende ist leer, solange heute eine Sitzung läuft. Pausen sind die abgezogenen.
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
| Heute, Woche | `sensor` | Ist in Stunden (Arbeit und Einsatz); Attribute `worked`, `credit`, `estimated` (geschätzter Teil), `target` |
| Monat | `sensor` | gearbeitete Stunden ab dem Startdatum, wie im Monatsbericht; Attribute `worked`, `credit`, `estimated`, `abwesenheiten`, `offene_wochen` |
| Soll heute | `sensor` | Sollstunden heute |
| Einsatz heute | `sensor` | Einsatzstunden heute |
| Einsatz angerechnet heute | `sensor` | angerechnete oder geschätzte Stunden; Attribut `gutschrift_offen` (`id`, `start`, `end`) |
| Wochenübersicht | `sensor` | Ist der Woche; Attribut `tage` mit `datum`, `gearbeitet_h`, `einsatz_angerechnet_h`, `soll_h` |
| Abweichung Woche | `sensor` | gebucht minus gearbeitet der laufenden Woche; unbekannt ohne Wochenbuchung |
| Abweichung gesamt | `sensor` | gebucht minus gearbeitet aller abgeschlossenen Wochen seit dem Startdatum (eine Woche ohne Summe zählt voll), die laufende erst mit Summe; Attribut `offene_wochen` |
| Tracking | `switch` | an, solange eine Arbeitssitzung läuft; schaltet Start und Stopp |
| Jetzt stoppen | `button` | beendet die laufende Arbeitssitzung |
| Arbeitszeit | `calendar` | nur mit [Kalenderansicht](#kalender) |
| Erkennung | `sensor` (Diagnose) | Arbeit, PC aktiv, Unbekannt, Keine Arbeit; Attribute `gruende`, `signale`, `leistung_w`, `grundlast_w` |
| Grundlast, Schlaf-Last des PCs | `sensor` (Diagnose) | gelernte oder fixierte Werte in Watt |
| Laptop-Arbeit erkannt, Startbedingung erfüllt | `binary_sensor` (Diagnose) | Signale der Erkennung; „Startbedingung erfüllt“ kann schon während der Wartezeit oder bei gesperrtem Start an sein |

Die Diagnose-Entitäten gibt es nur mit Erkennung.

### Dienste

Alle heißen `arbeitszeit.<name>`. **Fett** ist Pflicht. `start_time`, `end_time`, `alarm_time` sowie `start` und `end` bei `edit_session` brauchen Datum und Uhrzeit; `start` und `end` bei `add_session` nur eine Uhrzeit. Zeiten ohne Zeitzone sind Ortszeit. `session_id` ist bei `edit_session`, `delete_session` und `edit_einsatz` Pflicht.

| Dienst | Felder | Antwort |
| --- | --- | --- |
| `start` | `start_time` (jetzt) | `session_id` |
| `stop` | `end_time` (jetzt) | – |
| `discard_current` | – | – |
| `add_session` | **`date`**, **`start`**, **`end`**, `end_date` (= `date`; über Mitternacht nötig), `kind` (`work`, `einsatz`; Standard `work`), `note` | `session_id` |
| `edit_session` | **`session_id`**, `start`, `end`, `note`; mindestens eines von `start`, `end`, `note` | `session` |
| `delete_session` | **`session_id`** | `session` |
| `add_absence` | **`start_date`**, **`end_date`**, **`kind`** (`urlaub`, `krank`, `gleittag`, `sonstiges`, `buerotag`), `note`, `force` (`false`) | `created`, `skipped`, `holidays` |
| `delete_absence` | **`date`**, `whole_range` (`false`: ganzer Zeitraum gleicher Art und Notiz) | – |
| `book_week` | **`date`** (ein Tag der Woche), **`hours`** (höchstens 168:00) | |
| `delete_week_booking` | **`date`** | |
| `edit_einsatz` | **`session_id`**, `no_credit`, `employer_credit_hours`, `clear_employer_credit` (`false`), `form_handed_in` (Datum), `clear_form_handed_in` (`false`); mindestens eine Änderung | `session` |
| `confirm_einsatz` | **`alarm_time`** (±2 Minuten; braucht Erkennung) | – |
| `import_absence_mail` | **`calendar`**, `content_transfer_encoding` | `result` (`imported`, `removed`, `ignored`, `asked`, `conflict`, `invalid`), `created`, `removed` |
| `export` | **`period`** (`this_week`, `last_week`, `this_month`, `last_month`, `this_year`, `last_year`, `custom`), `from`, `to` (bei `custom` Pflicht) | `path` |

Sitzungen derselben Art dürfen sich nicht überschneiden und nicht in der Zukunft enden. `force` ersetzt vorhandene Abwesenheiten und trägt auch an Tagen mit Sitzungen ein, die unverändert bleiben; Feiertage und Tage ohne Sollzeit im Arbeitszeitmodell werden weiter übersprungen (außer bei `buerotag`).

Bei `edit_einsatz` rechnet `no_credit: true` den Einsatz nicht an. Ohne `employer_credit_hours` bleibt der Wert, ein leerer Wert entfernt ihn (im Formular: „Anrechnung des Arbeitgebers entfernen“).

Beispiel für `add_session`:

```yaml
action: arbeitszeit.add_session
data:
  date: "2026-01-05"
  start: "08:00"
  end: "12:30"
```

### Ereignisse

Die Sitzungs-, Einsatz- und Bürotag-Ereignisse gibt es nur mit Erkennung. Zeitpunkte sind ISO-8601 in UTC; `date`, `day` und `datum` haben die Form `JJJJ-MM-TT`, `month` `JJJJ-MM`, `week` `JJJJ-Www`. `null` sein können `booked_h` und `before`.

| Ereignis | Daten |
| --- | --- |
| `arbeitszeit_started` | `session_id`, `start` |
| `arbeitszeit_left_desk` | `since`, `cause` (`desk`, `idle`), `session_id`, `asked_at` |
| `arbeitszeit_resumed` | – |
| `arbeitszeit_break_question` | `break_id`, `start`, `end` |
| `arbeitszeit_break_answered` | `break_id`, `status` (`deducted`, `kept`; `kept` auch, wenn eine neue Frage die alte ersetzt) |
| `arbeitszeit_stopped` | `session_id`, `end`, `reason` (`left`, `now`, `auto`, `pc`, `manual`, `einsatz`) |
| `arbeitszeit_discarded` | `session_id` |
| `arbeitszeit_einsatz_started` | `session_id`, `alarm_at` (bei Bestätigung durch Verlassen) |
| `arbeitszeit_einsatz_ended` | `session_id`, `end` |
| `arbeitszeit_einsatz_check` | `alarm_at`, `session_id` |
| `arbeitszeit_buerotag_detected` | `day` |
| `arbeitszeit_report` (`type: daily`) | `type`, `date`, `tracked_h`, `target_h`, `week_h`, `week_target_h` |
| `arbeitszeit_report` (`type: monthly`) | `type`, `month`, `worked_h`, `einsatz_h`, `einsatz_estimated_h`, `absences`, `open_weeks` (`week_start`, `open_h`), `open_calls` (`date`, `start`, `end`), `csv_path` (falls geschrieben) |
| `arbeitszeit_booking_reminder` | `week`, `week_start`, `recorded_h` (zu buchen), `booked_h`, `open_h` (nach der 15-Minuten-Regel), `entries` (Einträge als Text), `before` (Vorwoche, wenn dort Stunden offen sind: dieselben Felder), `forms`, `credits` (Tage der offenen Einsätze), `stand` (Uhrzeit), `days` (`datum`, `erfasst_h`, `buerotag`, `laeuft`), `week_h`, `week_target_h` |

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
