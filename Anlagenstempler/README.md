# Anlagenstempler

Nummeriert, benennt und stempelt Anlagen zu Schriftsätzen, z. B.
`0001_Anlage_K1_Kontoauszug_Berliner_Sparkasse_Nr_12_2022_21_O_123_25.pdf`
mit dem Stempel „Anlage K 1“ auf der ersten Seite.

Alles läuft auf dem eigenen Rechner. Es werden keine Dokumente übertragen;
Internet ist nur beim ersten Start für die Installation nötig.

## Start (Windows)

1. Einmalig [Python](https://www.python.org) ab Version 3.10 installieren und dabei „Add python.exe to PATH“ ankreuzen.
2. Den ganzen Ordner `Anlagenstempler` auf den Rechner kopieren.
3. Doppelklick auf `Start-Anlagenstempler.bat`. Beim ersten Mal werden die Pakete installiert.

Der Ordner darf in OneDrive liegen und auf mehreren Computern benutzt werden. Jeder Computer richtet sich beim
ersten Start selbst ein; die Pakete liegen dann unter `C:\Users\<Name>\.anlagenstempler`.

## Bedienung

1. **Art wählen:** K, B, AST, AG, PKH, nur Nummer oder eine freie Bezeichnung.
2. **Dateien in die Liste ziehen** (PDF, JPG, PNG, TIFF, BMP oder ganze Ordner). Mehrere zugleich abgelegte Dateien
   werden nach Namen sortiert. Reihenfolge durch Ziehen oder mit ▲ ▼ ändern.
3. **Bezeichnung prüfen.** Doppelklick öffnet weitere Vorschläge und erlaubt eigenen Text.
4. **Stempelstelle prüfen.** Ein Klick in die Vorschau versetzt den Stempel.
5. **„Anlagen erstellen“** und Zielordner wählen. Die Originale bleiben unverändert.

| Einstellung | Wirkung |
|---|---|
| Beginnt bei Nr. | Für Nachreichungen, z. B. ab K 12 |
| Laufende Nr. beginnt bei | Z. B. 3, wenn Klage und Vollmacht schon 0001 und 0002 sind |
| Spalte „Nr.“ | Doppelklick setzt eine eigene Nummer (`7`, `3a`), danach wird weitergezählt. Leeren = wieder automatisch |
| Aktenzeichen | Wird hinten angehängt: `21 O 123/25` → `21_O_123_25` |
| Alten Stempel entfernen | Löscht in der Kopie vorhandene Stempel wie „Anlage K 11“ (nicht in eingescannten Bildern) |

Dateinamen enthalten nur Buchstaben, Ziffern und Unterstriche und sind höchstens 90 Zeichen lang.

## Hinweise

- **Digital signierte PDF:** Der Stempel macht die Signatur in der Kopie ungültig. Das Programm weist darauf hin.
- **Word-Dateien** bitte vorher als PDF speichern.
- **Kennwortgeschützte PDF** müssen vorher ohne Kennwort gespeichert werden.

## Dokumentarten ergänzen

Die Erkennung arbeitet mit festen Regeln. Neue Arten sind je eine Zeile in der Liste `UEBERSCHRIFTEN` in `erkennung.py`.

## Tests

```bash
python -m pytest
```

Die Sprachdatei `tessdata/deu.traineddata` stammt aus dem Projekt Tesseract (`tessdata_fast`, Apache-Lizenz 2.0).
