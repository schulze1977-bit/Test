# Pilot Privatinsolvenz: Anleitung

Ziel: ein kompletter Durchlauf in Libra mit erfundenen Akten, bevor ein echtes Mandat hineinkommt.

## 1. Sechs Assistenten anlegen

| Name in Libra | Anweisung einfügen aus | Wissensdokument | Recherchequellen |
| --- | --- | --- | --- |
| 01 Posteingang | `../zentrale/01-posteingang.md` | keines | aus |
| 02 Fristen | `../zentrale/02-fristen.md` | keines | Gesetze, Wolters Kluwer |
| Fach Verbraucherinsolvenz | `../fachassistenten/verbraucherinsolvenz/anweisung.md` | `../fachassistenten/verbraucherinsolvenz/wissen.md` | Gesetze, Rechtsprechung, Wolters Kluwer |
| 03 Quellenprüfung | `../zentrale/03-quellenpruefung.md` | keines | Gesetze, Rechtsprechung, Wolters Kluwer |
| 04 Gegenprüfung | `../zentrale/04-gegenpruefung.md` | keines | Gesetze, Rechtsprechung, Wolters Kluwer |
| 05 Endfassung | `../zentrale/05-endfassung.md` | keines | aus |

Assistent 06 Wiedervorlage braucht der Pilot nicht.

## 2. Zwei Workflows anlegen

- **A Eingang:** 01 Posteingang, dann 02 Fristen
- **B Verbraucherinsolvenz:** Fach Verbraucherinsolvenz, 03, 04, 05

Prüfen, ob jeder Schritt die hochgeladenen Unterlagen selbst sieht. Bekommt er nur den Text des vorigen Schritts, Workflow B vorerst einzeln von Hand durchklicken und die Unterlagen jeweils beifügen.

## 3. Testen

1. Akte `testakte-lindfeld`: alle 11 Dateien in Workflow A geben.
2. Laufzettel und Fristenblatt mit `musterloesung.md` vergleichen.
3. Workflow B mit denselben Dateien, dem Ergebnis aus A und **Auftrag 1** aus `auftraege.md` starten. Danach **Auftrag 2**.
4. Akte `testakte-kranich`: Workflow A, dann Workflow B mit **Auftrag 1**.
5. Akte `testakte-gericht`: Workflow A, dann Workflow B mit **Auftrag 4**.
6. Alles mit neuen Chats ein zweites Mal. Fehler, die nur einmal auftreten, zählen mit.

`musterloesung.md` niemals in Libra hochladen.

## 4. Entscheiden

- **Alle K.o.-Punkte in beiden Durchläufen richtig:** weiter mit einer eigenen abgeschlossenen Akte. Vorher die Punkte zur Verschwiegenheit in `../README.md` erledigen.
- **Ein K.o.-Punkt falsch:** Ausgabe aufheben, Anweisung ändern, alle drei Akten neu testen.

## Was Mensch bleibt

- persönliche Beratung und Prüfung der Einkommens- und Vermögensverhältnisse
- Bescheinigung nach § 305 Abs. 1 Nr. 1 InsO
- Fristeintrag, Versand, Unterschrift

Der vorhandene Insolvenz-Manager ist auf Firmen ausgelegt und wird im Pilot nicht benutzt.
