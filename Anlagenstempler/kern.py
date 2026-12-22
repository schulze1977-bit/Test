"""Nummerierung, Dateinamen und Stempel – ohne Oberfläche."""
import os
import re
import tempfile
import unicodedata
from dataclasses import dataclass

import pymupdf
from PIL import Image

pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)

BILDER = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")
ENDUNGEN = (".pdf",) + BILDER
MAX_DATEINAME = 90      # Höchstlänge im elektronischen Rechtsverkehr, inkl. ".pdf"
A4 = (595.28, 841.89)

POSITIONEN = {
    "auto": "Automatisch (freie Stelle oben rechts)",
    "or": "Fest oben rechts",
    "om": "Fest oben Mitte",
    "ol": "Fest oben links",
    "ur": "Fest unten rechts",
}
FARBEN = {"Schwarz": (0, 0, 0), "Blau": (0.05, 0.2, 0.6), "Rot": (0.8, 0, 0)}


@dataclass
class Einstellungen:
    praefix: str = "Anlage K"       # Text vor der Nummer
    leerzeichen: bool = True        # Stempel "Anlage K 1" statt "Anlage K1"
    start_nr: int = 1
    lfd_start: int = 1
    lfd_stellen: int = 4            # 0 = ohne laufende Nummer
    aktenzeichen: str = ""
    umlaute_ersetzen: bool = False
    schriftgroesse: float = 11
    farbe: str = "Schwarz"
    rahmen: bool = False
    alle_seiten: bool = False
    position: str = "auto"
    alte_entfernen: bool = False    # vorhandene Stempel wie "Anlage K 11" löschen


# ---------------------------------------------------------------- Dateinamen

def saeubern(text, umlaute_ersetzen=False):
    """Nur Buchstaben, Ziffern und Unterstriche; Datum 17.04.2026 -> 17042026."""
    text = unicodedata.normalize("NFC", text or "")
    text = re.sub(r"\b(\d{1,2})\.\s?(\d{1,2})\.(\d{4})\b",
                  lambda m: f"{int(m[1]):02d}{int(m[2]):02d}{m[3]}", text)
    text = text.replace("&", " und ").replace("+", " und ").replace("€", " EUR ")
    if umlaute_ersetzen:
        for a, b in zip("äöüÄÖÜß", ("ae", "oe", "ue", "Ae", "Oe", "Ue", "ss")):
            text = text.replace(a, b)
    aus = []
    for z in text:
        if z in "äöüÄÖÜß" or (z.isascii() and z.isalnum()):
            aus.append(z)
        else:                       # é -> e, alles Übrige -> _
            basis = unicodedata.normalize("NFKD", z)[:1]
            aus.append(basis if basis.isascii() and basis.isalnum() else "_")
    return re.sub(r"_+", "_", "".join(aus)).strip("_")


def _kuerzel_am_ende(praefix):
    """'Anlage K' -> True: Nummer wird direkt angehängt (K1). 'Anlage' -> False."""
    worte = praefix.split()
    return len(worte) > 1 and len(worte[-1]) <= 5 and worte[-1].upper() == worte[-1]


def stempeltext(e, nr):
    praefix = " ".join(e.praefix.split())
    eng = not e.leerzeichen and _kuerzel_am_ende(praefix)
    return f"{praefix}{'' if eng else ' '}{nr}".strip()


def dateiname(e, lfd, nr, bezeichnung):
    um = e.umlaute_ersetzen
    praefix = saeubern(e.praefix, um)
    anlage = f"{praefix}{'' if _kuerzel_am_ende(e.praefix) else '_'}{nr}".strip("_")
    vorne = f"{lfd:0{e.lfd_stellen}d}_{anlage}" if e.lfd_stellen else anlage
    az = saeubern(e.aktenzeichen, um)
    hinten = (f"_{az}" if az else "") + ".pdf"
    platz = MAX_DATEINAME - len(vorne) - len(hinten) - 1
    bez = saeubern(bezeichnung, um)
    if len(bez) > platz:            # nur ganze Bestandteile weglassen, kein halbes Datum
        kurz = bez[:max(platz, 0) + 1].rpartition("_")[0]
        bez = kurz or bez[:max(platz, 0)]
    return vorne + (f"_{bez}" if bez else "") + hinten


def nummern(vorgaben, start=1):
    """Fortlaufende Nummern; eine Vorgabe (z. B. '7' oder '3a') setzt die Zählung neu."""
    aus, naechste = [], start
    for v in vorgaben:
        nr = v or str(naechste)
        aus.append(nr)
        naechste = int(re.match(r"\d+", nr).group()) + 1
    return aus


def gueltige_nummer(text):
    t = text.strip().replace(" ", "").lower()
    return t if re.fullmatch(r"[1-9]\d{0,3}[a-z]?", t) else None


# ---------------------------------------------------------------- PDF öffnen

def oeffnen(pfad):
    """Öffnet PDF oder Bild; Bilder werden auf A4 gesetzt (oben Platz für den Stempel)."""
    if not pfad.lower().endswith(BILDER):
        doc = pymupdf.open(pfad)
        if not doc.is_pdf:
            doc.close()
            raise ValueError("Dateityp wird nicht unterstützt")
        if doc.needs_pass:
            doc.close()
            raise ValueError("Mit Kennwort geschützt, bitte zuerst ohne Kennwort speichern")
        if not doc.page_count:
            doc.close()
            raise ValueError("PDF enthält keine Seiten")
        return doc
    ziel = pymupdf.open()
    with Image.open(pfad) as bild:
        lage = bild.getexif().get(0x0112, 1)
    drehung = {3: 180, 6: 270, 8: 90}.get(lage, 0)     # Handyfotos: EXIF-Ausrichtung
    with pymupdf.open(pfad) as bild:
        for s in bild:
            quer = s.rect.width > s.rect.height     # berücksichtigt die Drehung bereits
            b, h = (A4[1], A4[0]) if quer else A4
            seite = ziel.new_page(width=b, height=h)
            feld = pymupdf.Rect(28, 62, b - 28, h - 28)
            if bild.page_count == 1:
                seite.insert_image(feld, filename=pfad, rotate=drehung)
            else:
                seite.insert_image(feld, pixmap=s.get_pixmap(dpi=200))
    return ziel


# ---------------------------------------------------------------- Stempel

_ALT_FELD = re.compile(r"^\s*Anlage\s*[A-Z]{0,5}\s*\d{1,3}\s?[a-z]?\s*$", re.I)
# Fester Text nur mit Buchstabenkürzel: "Anlage 1" kann eine echte Überschrift sein.
_ALT_TEXT = re.compile(r"^\s*Anlage\s+[A-Z]{1,5}\s*\d{1,3}\s?[a-z]?\s*$")
_FONT = pymupdf.Font("hebo")        # Helvetica fett, wird eingebettet


def _alte_felder(seite):
    return [a for a in seite.annots(types=[pymupdf.PDF_ANNOT_FREE_TEXT])
            if _ALT_FELD.match(a.info.get("content", ""))]


def _alte_texte(seite):
    """[(Text, Rect)] fest eingefügter Stempel am oberen oder unteren Seitenrand."""
    treffer = []
    for block in seite.get_text("dict")["blocks"]:
        for zeile in block.get("lines", []):
            text = "".join(s["text"] for s in zeile["spans"])
            if _ALT_TEXT.match(text):
                r = pymupdf.Rect(zeile["bbox"])
                y = (r * seite.rotation_matrix).normalize().y0 / seite.rect.height
                if y < 0.3 or y > 0.85:
                    treffer.append((text.strip(), r))
    return treffer


def alte_stempel(seite):
    """Texte der bereits vorhandenen Anlagenstempel einer Seite."""
    texte = [a.info["content"].strip() for a in _alte_felder(seite)] + [t for t, _ in _alte_texte(seite)]
    return list(dict.fromkeys(texte))


def _alte_stempel_entfernen(seite):
    while felder := _alte_felder(seite):
        seite.delete_annot(felder[0])
    texte = _alte_texte(seite)
    for _, r in texte:
        # schmaler Streifen in Zeilenmitte, damit Nachbarzeilen unberührt bleiben
        d = (min(r.width, r.height)) * 0.3
        seite.add_redact_annot(r + (d, d, -d, -d), fill=False, cross_out=False)
    if texte:
        seite.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)


def _freie_stelle(seite, b, h):
    """Sucht im oberen Seitenbereich, möglichst weit oben rechts, eine unbedruckte Stelle.

    Rückgabe: Rect in Anzeigekoordinaten oder None.
    """
    B, H = seite.rect.width, seite.rect.height
    band = min(H * 0.28, 260)
    # clip bezieht sich auf die ungedrehte Seite, daher ganze Seite rendern
    f = min(1.0, 900 / max(B, H))
    pix = seite.get_pixmap(matrix=pymupdf.Matrix(f, f), colorspace=pymupdf.csGRAY, alpha=False)
    pb, ph = pix.width, min(pix.height, int(band * f))
    daten, zeile = pix.samples, pix.stride
    haeufig = [0] * 256
    for v in daten[:zeile * ph]:
        haeufig[v] += 1
    grund = max(range(256), key=haeufig.__getitem__)
    # Summentabelle der bedruckten Bildpunkte
    summe = [[0] * (pb + 1)]
    for y in range(ph):
        lauf, alt, neu = 0, summe[-1], [0]
        for x, v in enumerate(daten[y * zeile:y * zeile + pb]):
            lauf += abs(v - grund) > 45
            neu.append(alt[x + 1] + lauf)
        summe.append(neu)
    rand = 5
    bw, bh = int((b + 2 * rand) * f) + 1, int((h + 2 * rand) * f) + 1
    zx, zy = (B - 57 - b - rand) * f, 30 * f      # Wunschstelle oben rechts
    bestes = None
    for y in range(int(14 * f), ph - bh, 2):
        o, u = summe[y], summe[y + bh]
        for x in range(int(20 * f), pb - bw - int(20 * f), 2):
            if u[x + bw] - o[x + bw] - u[x] + o[x] == 0:
                kosten = abs(x - zx) + 1.5 * abs(y - zy)
                if bestes is None or kosten < bestes[0]:
                    bestes = (kosten, x, y)
    if bestes is None:
        return None
    x, y = bestes[1] / f + rand, bestes[2] / f + rand
    return pymupdf.Rect(x, y, x + b, y + h)


def stempeln(doc, text, e, manuell=None, seiten=None):
    """Bringt den Stempel fest im Seiteninhalt an.

    manuell: (x, y) als Anteil der Seitenbreite/-höhe für die Stempelmitte.
    seiten:  nur diese Seiten bearbeiten (Vorschau).
    Rückgabe: True, wenn überall eine freie Stelle gefunden bzw. vorgegeben war.
    """
    gr = e.schriftgroesse
    farbe = FARBEN[e.farbe]
    polster = 4 if e.rahmen else 1
    b = _FONT.text_length(text, gr) + 2 * polster
    h = gr * 1.2 + 2 * polster
    alles_frei = True
    ziel = range(doc.page_count) if e.alle_seiten else [0]
    for i in ziel:
        if seiten is not None and i not in seiten:
            continue
        seite = doc[i]
        if e.alte_entfernen:
            _alte_stempel_entfernen(seite)
        B, H = seite.rect.width, seite.rect.height
        hinterlegt = False
        if manuell:
            x = min(max(manuell[0] * B - b / 2, 2), max(B - b - 2, 2))
            y = min(max(manuell[1] * H - h / 2, 2), max(H - h - 2, 2))
            feld = pymupdf.Rect(x, y, x + b, y + h)
        else:
            feld = _freie_stelle(seite, b, h) if e.position == "auto" else None
            if feld is None:
                x = {"om": (B - b) / 2, "ol": 57}.get(e.position, B - 57 - b)
                y = H - 30 - h if e.position == "ur" else 30
                feld = pymupdf.Rect(x, y, x + b, y + h)
                if e.position == "auto":
                    alles_frei, hinterlegt = False, True
        if not seite.is_wrapped:
            seite.wrap_contents()
        m = seite.derotation_matrix
        if e.rahmen or hinterlegt:
            seite.draw_rect((feld * m).normalize(), color=farbe if e.rahmen else None,
                            fill=(1, 1, 1) if hinterlegt else None, width=1)
        seite.insert_font(fontname="AnlStpl", fontbuffer=_FONT.buffer)
        punkt = pymupdf.Point(feld.x0 + polster, feld.y0 + polster + gr * 0.95) * m
        seite.insert_text(punkt, text, fontname="AnlStpl", fontsize=gr, color=farbe, rotate=seite.rotation)
    return alles_frei


def verarbeite(quelle, ziel, text, e, manuell=None):
    """Erzeugt die gestempelte Kopie. Das Original wird nie verändert."""
    if os.path.exists(ziel) and os.path.samefile(quelle, ziel):
        raise ValueError("Zieldatei wäre das Original, bitte anderen Ordner wählen")
    with oeffnen(quelle) as doc:
        frei = stempeln(doc, text, e, manuell)
        fd, tmp = tempfile.mkstemp(suffix=".tmp", dir=os.path.dirname(ziel))
        os.close(fd)
        try:
            doc.save(tmp, garbage=1, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)
            os.replace(tmp, ziel)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    return frei
