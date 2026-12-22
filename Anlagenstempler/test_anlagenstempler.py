"""Tests: python -m pytest"""
import pymupdf
import pytest
from PIL import Image

import erkennung
import kern
from kern import Einstellungen as E


def pdf(pfad, text="", rot=0, groesse=(595, 842)):
    d = pymupdf.open()
    s = d.new_page(width=groesse[0], height=groesse[1])
    if text:
        s.insert_text((60, 90), text.splitlines(), fontsize=10)
    s.set_rotation(rot)
    d.save(pfad)
    d.close()
    return str(pfad)


# ---------------------------------------------------------------- Dateinamen

@pytest.mark.parametrize("e, lfd, nr, bez, soll", [
    (E(), 1, "1", "Kontoauszug XY Bank", "0001_Anlage_K1_Kontoauszug_XY_Bank.pdf"),
    (E(lfd_stellen=3), 5, "3", "Umsatzübersicht-geschwärzt", "005_Anlage_K3_Umsatzübersicht_geschwärzt.pdf"),
    (E(praefix="Anlage"), 2, "2", "Schreiben 17.06.2025", "0002_Anlage_2_Schreiben_17062025.pdf"),
    (E(praefix="Anlage PKH", aktenzeichen="21 O 123/25"), 1, "1", "X", "0001_Anlage_PKH1_X_21_O_123_25.pdf"),
    (E(praefix="Beweisstück", umlaute_ersetzen=True), 1, "4", "Bürgschaft & Co.", "0001_Beweisstueck_4_Buergschaft_und_Co.pdf"),
    (E(lfd_stellen=0), 1, "3a", "Geha\u0308lter / März", "Anlage_K3a_Gehälter_März.pdf"),     # Umlaut zerlegt (macOS)
])
def test_dateiname(e, lfd, nr, bez, soll):
    assert kern.dateiname(e, lfd, nr, bez) == soll


def test_dateiname_hoechstlaenge():
    n = kern.dateiname(E(aktenzeichen="36 IN 1234/25"), 1, "1", "Sehr_langes_Wort_" * 20)
    assert len(n) <= 90 and n.endswith("_36_IN_1234_25.pdf") and "__" not in n


def test_nummern():
    assert kern.nummern(["", "", "2", "", "7a", ""], 1) == ["1", "2", "2", "3", "7a", "8"]


def test_stempeltext():
    assert kern.stempeltext(E(), "11") == "Anlage K 11"
    assert kern.stempeltext(E(leerzeichen=False), "11") == "Anlage K11"
    assert kern.stempeltext(E(praefix="Anlage", leerzeichen=False), "2") == "Anlage 2"


# ---------------------------------------------------------------- Stempel

@pytest.mark.parametrize("rot", [0, 90, 180, 270])
@pytest.mark.parametrize("pos", ["auto", "ol", "ur"])
def test_stempel_auch_auf_gedrehten_seiten(tmp_path, rot, pos):
    q, z = pdf(tmp_path / "q.pdf", "Text", rot), str(tmp_path / "z.pdf")
    assert kern.verarbeite(q, z, "Anlage K 1", E(position=pos))
    s = pymupdf.open(z)[0]
    r = s.search_for("Anlage K 1")[0] * s.rotation_matrix
    r.normalize()
    B, H = s.rect.width, s.rect.height
    assert s.rect.contains(r) and r.width > r.height        # aufrecht lesbar
    assert (r.x0 > B / 2) == (pos != "ol")
    assert (r.y0 > H / 2) == (pos == "ur")
    fett = [f for f in s.get_fonts(full=True) if f[4] == "AnlStpl"]
    assert fett and fett[0][1] != "n/a"                     # Schrift eingebettet


def test_stempel_weicht_text_aus(tmp_path):
    zeilen = "\n".join(["Briefkopf " * 9] * 6)
    d = pymupdf.open()
    s = d.new_page()
    s.insert_text((60, 30), zeilen.splitlines(), fontsize=11)
    d.save(tmp_path / "q.pdf")
    z = str(tmp_path / "z.pdf")
    assert kern.verarbeite(str(tmp_path / "q.pdf"), z, "Anlage B 2", E())
    s = pymupdf.open(z)[0]
    st = s.search_for("Anlage B 2")[0]
    assert not any(st.intersects(w[:4]) for w in s.get_text("words") if w[4] == "Briefkopf")


def test_volle_seite_wird_gemeldet(tmp_path):
    pix = pymupdf.Pixmap(pymupdf.csRGB, 300, 420, bytes((i * 7919) % 256 for i in range(300 * 420 * 3)), False)
    d = pymupdf.open()
    s = d.new_page()
    s.insert_image(s.rect, pixmap=pix, keep_proportion=False)
    d.save(tmp_path / "q.pdf")
    assert not kern.verarbeite(str(tmp_path / "q.pdf"), str(tmp_path / "z.pdf"), "Anlage 1", E())


def test_alter_acrobat_stempel_wird_ersetzt(tmp_path):
    d = pymupdf.open()
    s = d.new_page()
    s.add_freetext_annot((389, 60, 503, 84), "Anlage K 11\r", fontsize=11)
    s.add_freetext_annot((100, 300, 300, 330), "Anmerkung", fontsize=11)
    d.save(tmp_path / "q.pdf")
    kern.verarbeite(str(tmp_path / "q.pdf"), str(tmp_path / "z.pdf"), "Anlage B 3", E(alte_entfernen=True))
    s = pymupdf.open(tmp_path / "z.pdf")[0]
    assert [a.info["content"] for a in s.annots()] == ["Anmerkung"]
    assert s.search_for("Anlage B 3") and not s.search_for("Anlage K 11")


@pytest.mark.parametrize("rot", [0, 90])
def test_alter_fester_stempel_wird_ersetzt(tmp_path, rot):
    q, z1, z2, z3 = pdf(tmp_path / "q.pdf", "Anlage 1\nBriefkopf", rot), *(str(tmp_path / f"z{i}.pdf") for i in "123")
    kern.verarbeite(q, z1, "Anlage K 11", E())
    assert "Anlage K 11" in erkennung.analysiere(z1)["hinweise"][0]
    kern.verarbeite(z1, z2, "Anlage B 3", E(alte_entfernen=True))
    t = pymupdf.open(z2)[0].get_text()
    assert "Anlage B 3" in t and "K 11" not in t and "Briefkopf" in t and "Anlage 1\n" in t
    kern.verarbeite(z1, z3, "Anlage B 3", E())      # ohne Häkchen bleibt alles erhalten
    assert "K 11" in pymupdf.open(z3)[0].get_text()


def test_kuerzen_ohne_halbes_datum():
    n = kern.dateiname(E(), 1, "1", "Wort_" * 12 + "Charlottenburg_05022025")
    assert len(n) <= 90 and "0502" not in n


def test_alle_seiten_und_manuelle_position(tmp_path):
    d = pymupdf.open()
    for _ in range(3):
        d.new_page()
    d.save(tmp_path / "q.pdf")
    kern.verarbeite(str(tmp_path / "q.pdf"), str(tmp_path / "z.pdf"), "Anlage 1", E(alle_seiten=True), (0.5, 0.5))
    for s in pymupdf.open(tmp_path / "z.pdf"):
        r = s.search_for("Anlage 1")[0]
        assert abs((r.x0 + r.x1) / 2 - s.rect.width / 2) < 3 and abs((r.y0 + r.y1) / 2 - s.rect.height / 2) < 4


def test_original_bleibt_unveraendert(tmp_path):
    q = pdf(tmp_path / "q.pdf", "x")
    vorher = open(q, "rb").read()
    kern.verarbeite(q, str(tmp_path / "z.pdf"), "Anlage 1", E())
    assert open(q, "rb").read() == vorher
    with pytest.raises(ValueError):
        kern.verarbeite(q, q, "Anlage 1", E())


def test_bild_wird_zu_pdf(tmp_path):
    pix = pymupdf.Pixmap(pymupdf.csRGB, 400, 300, bytes(400 * 300 * 3), False)
    pix.save(tmp_path / "foto.png")
    assert kern.verarbeite(str(tmp_path / "foto.png"), str(tmp_path / "z.pdf"), "Anlage 1", E())
    s = pymupdf.open(tmp_path / "z.pdf")[0]
    assert s.rect.width > s.rect.height and s.search_for("Anlage 1")


@pytest.mark.parametrize("lage, drehen", [(1, 0), (3, 180), (6, 90), (8, 270)])
def test_handyfoto_steht_aufrecht(tmp_path, lage, drehen):
    bild = Image.new("RGB", (400, 300), "red")
    bild.paste("blue", (0, 0, 400, 60))             # oben blau
    bild = bild.rotate(drehen, expand=True)
    exif = Image.Exif()
    exif[0x0112] = lage
    bild.save(tmp_path / "foto.jpg", exif=exif)
    s = kern.oeffnen(str(tmp_path / "foto.jpg"))[0]
    assert s.rect.width > s.rect.height
    r = pymupdf.Rect(s.get_image_info()[0]["bbox"])
    p = s.get_pixmap().pixel(int(r.x0 + r.width / 2), int(r.y0 + r.height * 0.08))
    assert p[2] > 200 and p[0] < 60


def test_kennwort(tmp_path):
    d = pymupdf.open()
    d.new_page()
    d.save(tmp_path / "q.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="b")
    assert "Kennwort" in erkennung.analysiere(str(tmp_path / "q.pdf"))["fehler"]


# ---------------------------------------------------------------- Erkennung

BRIEFKOPF = "Muster GmbH, Hauptstr. 1, 10115 Berlin\nHerrn\nMax Beispiel\nWeg 2\n10117 Berlin\nBerlin, den 3. März 2024\n"


@pytest.mark.parametrize("text, soll", [
    ("Berliner Sparkasse\nKontoauszug 3/2024\nIBAN DE00\nBuchungstag Wert Betrag\n", "Kontoauszug_Berliner_Sparkasse_Nr_3_2024"),
    ("Commerzbank\nUmsatzübersicht\nZeitraum 01.12.2022 bis 31.12.2022\n", "Umsatzübersicht_Commerzbank_01122022_bis_31122022"),
    ("Firma ABC\nAbrechnung der Brutto/Netto-Bezüge\nfür März 2024\nEintritt 01.02.2020\n", "Gehaltsabrechnung_März_2024"),
    ("Muster AG\nPers.-Nr. 12 Steuerklasse 1\n04/2023\nGesamtbrutto 3.000\nKrankenkasse AOK\nAuszahlungsbetrag 2.000", "Gehaltsabrechnung_April_2023"),
    ("Amtsgericht Charlottenburg\n36 IN 1234/25\nB E S C H L U S S\nIn dem Verfahren wird am 05.02.2025 das\nInsolvenzverfahren über das Vermögen der X GmbH wegen Zahlungsunfähigkeit eröffnet.\nZum Insolvenzverwalter wird bestellt: Y", "Eröffnungsbeschluss_AG_Charlottenburg_05022025"),
    ("Landgericht Berlin\nIm Namen des Volkes\nUrteil\nverkündet am 12.03.2024\n", "Urteil_LG_Berlin_12032024"),
    (BRIEFKOPF + "Rechnung Nr. 2024/017\nSehr geehrter Herr Beispiel,\nwir berechnen", "Rechnung_Nr_2024_017_03032024"),
    (BRIEFKOPF + "Kündigung Ihres Arbeitsverhältnisses\nSehr geehrter Herr Beispiel,\n", "Kündigung_03032024"),
    (BRIEFKOPF + "Ihr Mietverhältnis\nSehr geehrter Herr Beispiel,\nhiermit kündigen wir den Vertrag.", "Kündigung_03032024"),
    (BRIEFKOPF + "Ihre Anfrage\nSehr geehrter Herr Beispiel,\nanbei Kontoauszug, IBAN, Buchungstag, alter Saldo.\nKontoauszug", "Schreiben_Muster_GmbH_03032024"),
    ("Dienstleistungsvertrag\nzwischen A und B\n01.01.2023", "Dienstleistungsvertrag_01012023"),
    ("Von: A <a@example.org>\nGesendet: Montag, 4. März 2024 10:00\nAn: B\nBetreff: Frage\nHallo B,", "E_Mail_04032024"),
])
def test_erkennung(text, soll):
    assert erkennung.bezeichnung_aus_text(text)[0] == soll


@pytest.mark.parametrize("name, soll", [
    ("Anlage K 2_Insolvenzantrag.pdf", ("Insolvenzantrag", True)),
    ("007_Anlage_K5_Schreiben_BA_mit Konto.pdf", ("Schreiben_BA_mit_Konto", True)),
    ("Anlage_K_1_ EÖB.pdf", ("EÖB", True)),
    ("Anlage K 10  Schreiben_Bekl_03092025.pdf", ("Schreiben_Bekl_03092025", True)),
    ("Anlage K 7 Schreiben Beklagte 17.06.pdf", ("Schreiben_Beklagte_17_06", True)),
    ("Scan_20240301.pdf", ("", False)),
    ("IMG_1234.jpg", ("", False)),
    ("Mietvertrag Müller.pdf", ("Mietvertrag_Müller", False)),
])
def test_dateiname_als_quelle(name, soll):
    assert erkennung.bezeichnung_aus_dateiname(name) == soll


def test_scan_mit_ocr(tmp_path):
    d = pymupdf.open()
    s = d.new_page()
    s.insert_text((60, 90), ["Postbank", "Kontoauszug", "Zeitraum 01.12.2022 bis 31.12.2022", "Neuer Saldo 100,00 EUR"], fontsize=14)
    pix = s.get_pixmap(dpi=200)
    n = pymupdf.open()
    n.new_page().insert_image(pymupdf.Rect(0, 0, 595, 842), pixmap=pix)
    n.save(tmp_path / "Scan0001.pdf")
    erg = erkennung.analysiere(str(tmp_path / "Scan0001.pdf"))
    assert erg["vorschlaege"][0] == "Kontoauszug_Postbank_01122022_bis_31122022"
