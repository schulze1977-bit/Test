# Kanzlei-Agenten für Libra

Baukasten für eine KI-gestützte Kanzlei: 6 Zentral-Assistenten steuern den Ablauf, 25 Fachassistenten entwerfen. Ein Mensch entscheidet an zwei Stellen. Stand: 23.12.2026.

**Hier anfangen:** [Pilot Privatinsolvenz](pilot-privatinsolvenz/ANLEITUNG.md)

## Ablauf

```text
Schreiben kommt rein
   |
Workflow A "Eingang":  01 Posteingang -> 02 Fristen
   |
MENSCH 1: Kollision und Mandat prüfen, Frist eintragen, Fachgebiet bestätigen
   |
Workflow B je Fachgebiet:  Fachassistent -> 03 Quellen -> 04 Gegenprüfung -> 05 Endfassung
   |
MENSCH 2: lesen, entscheiden, unterschreiben, versenden
   |
06 Wiedervorlage
```

Libra beschreibt Workflows als Kette von Assistenten, bei der jeder Schritt sein Ergebnis weitergibt. Eine Verzweigung nach Fachgebiet und ein Start durch eingehende Post sind in den öffentlich auffindbaren Unterlagen nicht beschrieben. Deshalb gibt es einen Eingangs-Workflow und je Fachgebiet einen eigenen. Den passenden startet der Mensch bei Stopp 1.

## Einrichten

1. In Libra die sechs Assistenten aus `zentrale/` anlegen. Den Dateiinhalt als Anweisung einfügen.
2. Je Fachgebiet einen Assistenten anlegen: `anweisung.md` (rund 5.000 bis 8.700 Zeichen) als Anweisung, `wissen.md` als Wissensdokument.
3. Bei den Fachassistenten und bei 02, 03 und 04 die Wolters-Kluwer-Inhalte als Recherchequelle einschalten.
4. Workflow A und für jedes genutzte Fachgebiet einen Workflow B anlegen. Darauf achten, dass Originalschreiben und Unterlagen in jedem Schritt verfügbar sind, nicht nur das Ergebnis des vorherigen.
5. Mit `testeingaenge.md` prüfen.

Ob Libra ein Zeichenlimit für Anweisungen hat, ist nicht bekannt. Falls ja: die Kanzleiregeln in der Anweisung lassen und die Fachregeln ins Wissensdokument verschieben.

## Reihenfolge

| Schritt | Inhalt | Weiter, wenn |
| --- | --- | --- |
| 1 | Zentrale und Verbraucherinsolvenz, nur mit erfundenen Fällen | alle Testeingänge bestanden |
| 2 | Insolvenz- und Sanierungsrecht, abgeschlossene eigene Akten | die Entwürfe halten dem Vergleich mit dem tatsächlich Versandten stand |
| 3 | Arbeits-, Miet-, Steuer-, Sozial-, Familien-, Verkehrs- und Handelsrecht einzeln | je Gebiet dasselbe |
| 4 | Übrige Gebiete nach Bedarf | je Gebiet dasselbe |

## Vor dem ersten echten Mandat

- **Verschwiegenheit:** Vertrag mit dem Anbieter nach § 43e BRAO und § 203 StGB sowie Auftragsverarbeitung nach DSGVO prüfen und ablegen. Dazu die aktualisierten BRAK-Hinweise zum KI-Einsatz lesen.
- **Haftung:** Die Berufshaftpflicht fragen, ob KI-gestützte Bearbeitung und neue Rechtsgebiete gedeckt sind.
- **Mandatsannahme:** Nur Gebiete annehmen, in denen ein Mensch den Entwurf fachlich beurteilen kann. Sonst Kooperation oder Verweisung.
- **Werbung:** „Kleinste Großkanzlei der Welt“ und die Zahl der Rechtsgebiete vorher berufs- und wettbewerbsrechtlich prüfen. Die Assistenten heißen absichtlich nicht „Fachanwalt“.
- **Quellen:** Ob Verlagsinhalte aus Libra in andere KI-Systeme übertragen werden dürfen, regelt der Lizenzvertrag.

## Grenzen

- In Libra ist noch nichts davon getestet.
- Der Autor der Vorlage weist im Qualitätsverzeichnis für alle 312 dort gelisteten Pakete die Modellbewertung als „Nicht ausgeführt“ aus. Die Rechtsaussagen wurden auch hier nicht nachgeprüft.
- Die Vorlagen veralten. Rechtsprechung darin ist Suchhinweis, kein Beleg.

## Herkunft

Fachregeln und Wissensdokumente stammen aus [Klotzkette/claude-fuer-deutsches-recht](https://github.com/Klotzkette/claude-fuer-deutsches-recht), Commit `c318cf0` vom 22.12.2026, Apache-2.0 oder MIT, siehe `lizenz/`. Bearbeitet: Kanzleiregeln vorangestellt, Übungsfälle (Familienrecht) und Oberflächenhinweise entfernt, Verweise auf nicht mitgelieferte Dateien in Text umgewandelt. Zentral-Assistenten und Testeingänge sind neu.
