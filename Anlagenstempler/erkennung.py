"""Erkennt anhand von Text und Dateiname, um was für ein Dokument es sich handelt.

Arbeitet ausschließlich lokal: Textebene des PDF, sonst Texterkennung (OCR) mit
der mitgelieferten deutschen Sprachdatei. Es werden keine Daten übertragen.
"""
import os
import re
import unicodedata

import pymupdf

import kern

TESSDATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tessdata")
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]
_MON = "|".join(MONATE)

# (Bezeichnung, Überschrift am Zeilenanfang, Zusatzangabe). Speziellere Einträge
# stehen vor allgemeineren. Zum Ergänzen einfach eine Zeile hinzufügen.
UEBERSCHRIFTEN = [
    ("Insolvenzantrag", r"(insolvenzantrag|(eigen|fremd|gläubiger)?antrag auf (die )?eröffnung (des|eines) (\w+)?insolvenzverfahrens|antrag auf insolvenzeröffnung)", "datum"),
    ("Eröffnungsbeschluss", r"(insolvenz)?eröffnungsbeschluss", "gericht"),
    ("Pfändungs_und_Überweisungsbeschluss", r"pfändungs-?\s*und\s+überweisungsbeschluss", "datum"),
    ("Pfändungs_und_Einziehungsverfügung", r"pfändungs-?\s*und\s+einziehungsverfügung", "datum"),
    ("Vollstreckungsbescheid", r"vollstreckungsbescheid", "datum"),
    ("Vollstreckungsankündigung", r"(ankündigung der (zwangs)?vollstreckung|vollstreckungsankündigung)", "datum"),
    ("Mahnbescheid", r"mahnbescheid", "datum"),
    ("Insolvenztabelle", r"(insolvenztabelle|auszug aus der insolvenztabelle|tabelle nach § ?175)", "datum"),
    ("Forderungsanmeldung", r"(forderungsanmeldung|anmeldung (von|einer) forderung(en)?)", "datum"),
    ("Insolvenzanfechtung", r"(insolvenzanfechtung|anfechtung (nach|gemäß|gem\.) §+ ?1[2-4]\d|rückgewähranspruch)", "datum"),
    ("Kontoauszug", r"(konto-?\s?auszug|kontoauszüge|finanzstatus)", "konto"),
    ("Umsatzübersicht", r"(umsatzübersicht|umsatzliste|kontoumsätze|umsatzanzeige|umsätze (vom|girokonto|konto))", "konto"),
    ("Buchungsvermerk", r"buchungsvermerk", "datum"),
    ("Überweisungsbeleg", r"(überweisungsbeleg|überweisungsauftrag|sepa-überweisung|zahlungsbeleg|zahlungsbestätigung)", "datum"),
    ("Gehaltsabrechnung", r"((gehalts|lohn|entgelt|verdienst|bezüge)-?\s?(und \w+)?abrechnung|abrechnung der brutto[-/ ]*netto-?bezüge|lohn-?\s*(und|/)\s*gehaltsabrechnung|verdienstbescheinigung)", "monat"),
    ("Lohnsteuerbescheinigung", r"(ausdruck der elektronischen )?lohnsteuerbescheinigung", "jahr"),
    ("Betriebswirtschaftliche_Auswertung", r"(betriebswirtschaftliche auswertung|kurzfristige erfolgsrechnung)", "monat"),
    ("Summen_und_Saldenliste", r"summen-?\s*und\s+saldenliste", "monat"),
    ("Jahresabschluss", r"jahresabschluss", "jahr"),
    ("Bilanz", r"bilanz (zum|per)\b", "jahr"),
    ("Mahnung", r"((erste|zweite|dritte|letzte|\d\.) )?(mahnung|zahlungserinnerung)", "datum"),
    ("Zahlungsaufforderung", r"zahlungsaufforderung", "datum"),
    ("Rechnung", r"(rechnung|schlussrechnung|abschlagsrechnung|teilrechnung|kostenrechnung|vergütungsrechnung|invoice)", "rechnung"),
    ("Lieferschein", r"lieferschein", "datum"),
    ("Auftragsbestätigung", r"auftragsbestätigung", "datum"),
    ("Angebot", r"(angebot|kostenvoranschlag)", "datum"),
    ("Handelsregisterauszug", r"(handelsregister (b|a)\b|(chronologischer|aktueller|historischer)? ?(abdruck|ausdruck|auszug).{0,20}handelsregister|handelsregisterauszug)", ""),
    ("Grundbuchauszug", r"(grundbuch(auszug)?\b|grundbuch von)", ""),
    ("Gewerbeanmeldung", r"gewerbe-?anmeldung", "datum"),
    ("Meldebescheinigung", r"(erweiterte )?meldebescheinigung", "datum"),
    ("Arbeitsunfähigkeitsbescheinigung", r"arbeitsunfähigkeits-?\s?bescheinigung", "datum"),
    ("Arbeitszeugnis", r"(arbeitszeugnis|zwischenzeugnis|zeugnis\b)", "datum"),
    ("Allgemeine_Geschäftsbedingungen", r"allgemeine geschäftsbedingungen", ""),
    ("Vollmacht", r"(prozess|vorsorge|general|außergerichtliche )?vollmacht\b", ""),
    ("Eidesstattliche_Versicherung", r"(eidesstattliche versicherung|versicherung an eides statt)", "datum"),
    ("Erklärung_persönliche_und_wirtschaftliche_Verhältnisse", r"erklärung über die persönlichen und wirtschaftlichen verhältnisse", "datum"),
    ("Aufhebungsvertrag", r"(aufhebungs|auflösungs)(vertrag|vereinbarung)", "datum"),
    ("Klageerwiderung", r"klageerwiderung", "datum"),
    ("Klage", r"(klageschrift|klage)\b", "datum"),
    ("Ladung", r"ladung\b", "datum"),
    ("Sitzungsprotokoll", r"(sitzungsprotokoll|protokoll|niederschrift|öffentliche sitzung)\b", "datum"),
    ("Kostenfestsetzungsbeschluss", r"kostenfestsetzungsbeschluss", "gericht"),
    ("Urteil", r"((versäumnis|anerkenntnis|schluss|teil|end)?-?urteil\b|im namen des volkes)", "gericht"),
    ("Beschluss", r"beschlu(ss|ß)\b", "gericht"),
    ("Strafbefehl", r"strafbefehl", "gericht"),
    ("Steuerbescheid", r"(bescheid (für|über).{0,60}steuer|(einkommen|umsatz|körperschaft|gewerbe|grund)steuerbescheid)", "datum"),
    ("Haftungsbescheid", r"haftungsbescheid", "datum"),
    ("Widerspruchsbescheid", r"widerspruchsbescheid", "datum"),
    ("Bewilligungsbescheid", r"(bewilligungsbescheid|bewilligung von)", "datum"),
    ("Aufhebungs_und_Erstattungsbescheid", r"(aufhebungs-?\s*und\s+erstattungsbescheid|rücknahme)", "datum"),
    ("Beitragsbescheid", r"beitragsbescheid", "datum"),
    ("Bescheid", r"bescheid\b", "datum"),
    ("Widerspruch", r"widerspruch\b", "datum"),
    ("Kündigung", r"((außer)?ordentliche |fristlose |betriebsbedingte |verhaltensbedingte )*kündigung\b", "datum"),
    ("Abmahnung", r"abmahnung\b", "datum"),
    ("Mandatsanzeige", r"(mandatsanzeige|anzeige der (rechtlichen )?(interessen)?vertretung|vertretungsanzeige)", "datum"),
    ("Vergleich", r"(vergleich|vergleichsvereinbarung|ratenzahlungsvereinbarung)\b", "datum"),
    ("Gutachten", r"((sachverständigen)?gutachten)\b", "datum"),
    ("Mietvertrag", r"(\w+)?mietvertrag", "datum"),
    ("Arbeitsvertrag", r"(\w+)?arbeitsvertrag", "datum"),
    ("Darlehensvertrag", r"(\w+)?(darlehens|kredit)vertrag", "datum"),
    ("Kaufvertrag", r"(\w+)?kaufvertrag", "datum"),
    ("Gesellschaftsvertrag", r"(gesellschaftsvertrag|satzung)\b", "datum"),
]
_UEB = [(n, re.compile(r"[\W\d_]*" + p, re.I), z) for n, p, z in UEBERSCHRIFTEN]

# Erkennung über mehrere Merkmale im Fließtext (alle müssen vorkommen).
MERKMALE = [
    ("Eröffnungsbeschluss",
     [r"insolvenzverfahren\b.{0,400}\beröffnet", r"insolvenzverwalter(in)?\s+(wird|bestellt|ernannt)|zum (vorläufigen )?insolvenzverwalter", r"\bbeschlu(ss|ß)\b", r"amtsgericht"], "gericht"),
    ("E_Mail", [r"^(von|from):", r"^(an|to):", r"^(betreff|subject):"], "datum"),
    ("Gehaltsabrechnung", [r"\bsteuerklasse|\bst\.?-?kl", r"brutto", r"auszahlungsbetrag|\bnetto", r"personal-?\s?(nr|nummer)|\bsv-?(nr|nummer)|krankenkasse"], "monat"),
    ("Kontoauszug", [r"\biban\b", r"(alter|neuer|anfangs|end|schluss)-?\s?(konto)?(saldo|stand)", r"buchungstag|wertstellung|\bvaluta\b|\bwert\b"], "konto"),
]
_MERK = [(n, [re.compile(p, re.I | re.S | re.M) for p in ps], z) for n, ps, z in MERKMALE]

# Nur für Briefe: typische Formulierungen im Text.
BRIEFE = [
    ("Mandatsanzeige", r"zeig(e|en)\s+(ich|wir)\s+(ihnen\s+)?(hiermit\s+)?(an|die)\b.{0,140}?(interessen|vertretung)|vertretung\b.{0,80}\bzeig(e|en) (ich|wir)"),
    ("Kündigung", r"kündig(e|en)\s+(ich|wir)\b|(ich|wir)\s+kündig(e|en)\b"),
    ("Anfechtungsschreiben", r"(insolvenzrechtlich\w*\s+)?anfechtung\b.{0,200}§+\s*1(29|3\d|43)\b"),
]
_BRIEF = [(n, re.compile(p, re.I | re.S)) for n, p in BRIEFE]

_BANK = re.compile(
    r"\b(Deutsche Kreditbank|DKB|Deutsche Bank|Commerzbank|Postbank|ING-DiBa|ING\b|N26|comdirect|HypoVereinsbank"
    r"|Santander|TARGOBANK|Berliner Volksbank|Berliner Sparkasse|Consorsbank|norisbank|Revolut|Qonto|Kontist|FYRST"
    r"|GLS Bank|Bundesbank|Sparda-Bank(?: [A-ZÄÖÜ][\w-]+)?|(?:Kreis|Stadt)sparkasse(?: [A-ZÄÖÜ][\w-]+)?"
    r"|Sparkasse(?: [A-ZÄÖÜ][\w-]+)?|Volksbank(?: [A-ZÄÖÜ][\w-]+)?)", re.I)
_GERICHT = re.compile(
    r"\b(Amtsgericht|Landgericht|Oberlandesgericht|Kammergericht|Bundesgerichtshof|Arbeitsgericht|Landesarbeitsgericht"
    r"|Sozialgericht|Landessozialgericht|Verwaltungsgericht|Finanzgericht)(?:s)?(?:[ \t]+([A-ZÄÖÜ][a-zäöüß]+(?:-[A-ZÄÖÜ][a-zäöüß]+)?))?")
_GKURZ = {"Amtsgericht": "AG", "Landgericht": "LG", "Oberlandesgericht": "OLG", "Kammergericht": "KG",
          "Bundesgerichtshof": "BGH", "Arbeitsgericht": "ArbG", "Landesarbeitsgericht": "LAG", "Sozialgericht": "SG",
          "Landessozialgericht": "LSG", "Verwaltungsgericht": "VG", "Finanzgericht": "FG"}
_DATUM = re.compile(r"(?<![\d.])(\d{1,2})\.\s?(?:(\d{1,2})\.\s?|(" + _MON + r")\s+)((?:19|20)\d{2}|\d{2})(?!\d)", re.I)
_ANREDE = re.compile(r"^\s*(sehr geehrte|guten tag|liebe[rs]?\s|hallo\s)", re.I | re.M)
_STEMPEL = re.compile(r"^\s*Anlage\s+[A-Z]{0,5}\s*\d{1,3}\s?[a-z]?\s*$", re.I | re.M)


def _datum_str(m):
    tag = int(m.group(1))
    if m.group(2):
        monat = int(m.group(2))
    else:
        monat = [x.lower() for x in MONATE].index(m.group(3).lower()) + 1
    jahr = m.group(4)
    if len(jahr) == 2:
        jahr = "20" + jahr
    if not (1 <= tag <= 31 and 1 <= monat <= 12):
        return ""
    return f"{tag:02d}{monat:02d}{jahr}"


def finde_datum(text):
    """Wahrscheinliches Dokumentdatum als TTMMJJJJ, sonst ''."""
    anrede = _ANREDE.search(text)
    kopf = text[:anrede.start()] if anrede else text
    for bereich in (kopf, text):
        # ausdrücklich bezeichnetes Datum geht vor
        m = re.search(r"(?:\bdatum\b|,\s*(?:den|am)?\s*|verkündet am|\bden)\s*:?\s*" + _DATUM.pattern, bereich, re.I)
        if m and not re.search(r"geb\w*\.?\W*$|geburts\w*$", bereich[max(0, m.start() - 20):m.start()], re.I):
            m2 = _DATUM.search(m.group(0))
            if m2 and _datum_str(m2):
                return _datum_str(m2)
        for m in _DATUM.finditer(bereich):
            davor = bereich[max(0, m.start() - 25):m.start()]
            if re.search(r"geb(\.|oren)|geburts|schreiben vom|zeichen", davor, re.I):
                continue
            if _datum_str(m):
                return _datum_str(m)
    return ""


def finde_absender(text):
    """Absender aus der Rücksendezeile über dem Anschriftenfeld (Name, Straße, PLZ Ort)."""
    for zeile in text.splitlines()[:60]:
        if _ANREDE.match(zeile):
            break
        m = re.match(r"\s*([^,·•|*]{4,60}?)\s*[,·•|*]\s*.*\d.*[,·•|*]?\s*\b\d{5}\s+[A-ZÄÖÜ]", zeile)
        if m and re.search(r"[A-Za-zÄÖÜäöü]{3}", m.group(1)) and not re.match(r"\s*(tel|fax|iban|post(fach|anschrift)|\d)", m.group(1), re.I):
            return m.group(1).strip()
    return ""


def _zusatz(art, text):
    if art == "datum":
        return finde_datum(text)
    if art == "gericht":
        teile = []
        g = _GERICHT.search(text)
        if g:
            teile.append(_GKURZ[g.group(1)] + (" " + g.group(2) if g.group(2) else ""))
        return " ".join(teile + [finde_datum(text)])
    if art == "konto":
        teile = []
        b = _BANK.search(text)
        if b:
            teile.append(b.group(1))
        z = re.search(_DATUM.pattern + r"\s*(?:bis|-|–)\s*(?:zum\s*)?" + _DATUM.pattern, text, re.I)
        nr = re.search(r"auszug(?:s)?\s*-?(?:nr\.?|nummer)?\s*:?\s*(\d{1,3})\s*/\s*((?:20)?\d{2})\b", text, re.I)
        if z:
            a, e = list(_DATUM.finditer(z.group(0)))[:2]
            teile.append(f"{_datum_str(a)} bis {_datum_str(e)}")
        elif nr:
            teile.append(f"Nr {nr.group(1)} {nr.group(2)}")
        else:
            teile.append(finde_datum(text))
        return " ".join(teile)
    if art == "monat":
        m = re.search(r"\b(" + _MON + r")\s+((?:19|20)\d{2})\b", text, re.I)
        # Datumsangaben wie "3. März 2024" sind kein Abrechnungsmonat
        while m and re.search(r"\d\.\s*$", text[max(0, m.start() - 4):m.start()]):
            m = re.compile(r"\b(" + _MON + r")\s+((?:19|20)\d{2})\b", re.I).search(text, m.end())
        if m:
            return f"{m.group(1).capitalize()} {m.group(2)}"
        m = re.search(r"(?<![\d./])(0?[1-9]|1[0-2])[/.]((?:20)\d{2})\b", text)
        if m:
            return f"{MONATE[int(m.group(1)) - 1]} {m.group(2)}"
        return finde_datum(text)
    if art == "jahr":
        m = re.search(r"\b(20\d{2}|199\d)\b", text)
        return m.group(1) if m else ""
    if art == "rechnung":
        m = re.search(r"rechnungs?\s?-?\s?(?:nummer|nr\.?)\s*:?\s*([A-Z0-9][\w/.-]*\d[\w/-]*)", text, re.I)
        nr = m.group(1) if m and not _DATUM.match(m.group(1)) else ""
        return " ".join(x for x in ("Nr " + nr if nr else "", finde_datum(text)) if x)
    return ""


def _normalisieren(text):
    text = unicodedata.normalize("NFC", text).replace("\u00ad", "").replace("\u00a0", " ")
    zeilen = []
    for z in text.splitlines():
        z = re.sub(r"[ \t]+", " ", z).strip()
        if re.fullmatch(r"(?:\S ){3,}\S", z):       # gesperrt: "B E S C H L U S S"
            z = z.replace(" ", "")
        if z:
            zeilen.append(z)
    return "\n".join(zeilen)


def bezeichnung_aus_text(text):
    """Liefert (Bezeichnung, sicher?) oder ('', False)."""
    text = _STEMPEL.sub("", _normalisieren(text))
    if len(text) < 15:
        return "", False
    anrede = _ANREDE.search(text)

    def fertig(name, art):
        return kern.saeubern(f"{name} {_zusatz(art, text)}")

    for name, muster, art in _MERK:
        if anrede and name in ("Kontoauszug", "Gehaltsabrechnung"):
            continue        # Brief, der solche Unterlagen nur erwähnt
        if all(m.search(text) for m in muster):
            return fertig(name, art), True

    kopf = text[:anrede.start()] if anrede else text
    for zeile in kopf.splitlines()[:70]:
        if len(zeile) > 90:
            continue
        for name, muster, art in _UEB:
            if muster.match(zeile):
                return fertig(name, art), True

    if anrede:
        for name, muster in _BRIEF:
            if muster.search(text):
                return fertig(name, "datum"), True
        return kern.saeubern(f"Schreiben {finde_absender(text)} {finde_datum(text)}"), False

    # sonstige Verträge u. ä.: "Dienstleistungsvertrag", "Nutzungsvereinbarung"
    for zeile in text.splitlines()[:25]:
        m = re.match(r"\W*([A-ZÄÖÜ]\w*(?:vertrag|vereinbarung|bescheinigung|protokoll|verfügung|bestätigung))\b", zeile, re.I)
        if m and len(zeile) < 80:
            return fertig(m.group(1).capitalize(), "datum"), True
    return "", False


_LEER = re.compile(r"^(scan\w*|img|image|bild|foto|photo|dsc\w*|dokument\w*|document\w*|doc|datei|file|unbenannt|untitled|"
                   r"neu\w*|kopie|copy|whatsapp|screenshot|bildschirmfoto|anlage\w*|pdf|adobe|druck\w*|ohne|titel|seite\w*|page\w*|at|um|\w)$", re.I)


def bezeichnung_aus_dateiname(pfad):
    """Liefert (Bezeichnung, war bereits als Anlage benannt?)."""
    name = unicodedata.normalize("NFC", os.path.splitext(os.path.basename(pfad))[0])
    m = re.search(r"Anlage[\s_-]*[A-Z]{0,5}[\s_-]*\d{1,3}[a-z]?(?=[\s_.-]|$)", name, re.I)
    war_anlage = bool(m)
    if m:
        name = name[m.end():]
    name = kern.saeubern(re.sub(r"^\d{1,4}[\s_-]+", "", name))
    worte = [w for w in re.split(r"[_\d]+", name) if w]
    if not any(len(w) >= 2 and not _LEER.match(w) and not re.fullmatch(r"[a-f]+", w) for w in worte):
        return "", False
    return name, war_anlage


def bezeichnung_aus_betreff(text):
    text = _normalisieren(text)
    m = re.search(r"^(?:betreff|betr\.|subject)\s*:?\s*(.{5,90})$", text, re.I | re.M)
    if m:
        return kern.saeubern(m.group(1))
    anrede = _ANREDE.search(text)
    if anrede:
        zeilen = text[:anrede.start()].splitlines()
        if zeilen and 5 < len(zeilen[-1]) < 90 and not _DATUM.fullmatch(zeilen[-1]):
            return kern.saeubern(zeilen[-1])
    return ""


def lies_text(doc, seiten=2):
    """Text der ersten Seiten; bei Scans per lokaler OCR. Rückgabe (text, ocr?)."""
    texte, ocr = [], False
    for i in range(min(seiten, doc.page_count)):
        seite = doc[i]
        t = seite.get_text(sort=True)
        if len(re.findall(r"\w", t)) < 40 and (seite.get_images() or seite.get_drawings()):
            try:
                tp = seite.get_textpage_ocr(dpi=250, full=True, language="deu", tessdata=TESSDATA)
                t = seite.get_text(textpage=tp, sort=True)
                ocr = True
            except Exception:
                pass
        texte.append(t)
    return "\n".join(texte), ocr


def analysiere(pfad):
    """Wird in einem eigenen Prozess ausgeführt. Gibt ein einfaches dict zurück."""
    erg = {"vorschlaege": [], "hinweise": [], "seiten": 0, "fehler": ""}
    try:
        doc = kern.oeffnen(pfad)
    except Exception as e:
        erg["fehler"] = str(e)
        return erg
    with doc:
        erg["seiten"] = doc.page_count
        if doc.get_sigflags() == 3:
            erg["hinweise"].append("Digital signiert: Der Stempel macht die Signatur ungültig")
        try:
            text, _ocr = lies_text(doc)
        except Exception:
            text = ""
        alt = kern.alte_stempel(doc[0])
        if alt:
            erg["hinweise"].append("Trägt bereits den Stempel " + ", ".join(f"„{t}“" for t in alt))
    aus_text, sicher = bezeichnung_aus_text(text)
    aus_name, war_anlage = bezeichnung_aus_dateiname(pfad)
    aus_betreff = bezeichnung_aus_betreff(text)
    if aus_name and (war_anlage or not sicher):
        reihe = [aus_name, aus_text, aus_betreff]
    else:
        reihe = [aus_text, aus_name, aus_betreff]
    if re.search(r"geschw(ä|ae)rzt", aus_name, re.I) and "geschw" not in reihe[0].lower():
        reihe[0] += "_geschwärzt"
    erg["vorschlaege"] = list(dict.fromkeys(x for x in reihe if x))
    if not erg["vorschlaege"]:
        erg["vorschlaege"] = ["Dokument"]
        erg["hinweise"].append("Dokumentart nicht erkannt, bitte Bezeichnung eintragen")
    return erg
