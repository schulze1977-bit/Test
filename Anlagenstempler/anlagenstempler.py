"""Anlagenstempler: Anlagen nummerieren, benennen und stempeln (Oberfläche)."""
import multiprocessing
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import pymupdf
from PySide6.QtCore import QSettings, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressDialog, QPushButton, QSpinBox, QSplitter,
    QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import erkennung
import kern

FREI = "Freie Bezeichnung …"
ARTEN = [
    ("K – Kläger (Anlage K 1)", "Anlage K"),
    ("B – Beklagter (Anlage B 1)", "Anlage B"),
    ("AST – Antragsteller (Anlage AST 1)", "Anlage AST"),
    ("AG – Antragsgegner (Anlage AG 1)", "Anlage AG"),
    ("PKH – Prozesskostenhilfe (Anlage PKH 1)", "Anlage PKH"),
    ("Nur Nummer (Anlage 1)", "Anlage"),
    (FREI, None),
]
S_LFD, S_NR, S_BEZ, S_NEU, S_HINWEIS, S_ALT = range(6)
SPALTEN = ["Lfd.", "Nr.", "Bezeichnung (Doppelklick)", "Neuer Dateiname", "Hinweis", "Originaldatei"]


class Eintrag:
    def __init__(self, pfad):
        self.pfad = pfad
        self.bezeichnung = ""
        self.vorschlaege = []
        self.nr_vorgabe = ""        # vom Benutzer gesetzte Nummer
        self.position = None        # vom Benutzer gesetzte Stempelstelle
        self.hinweise = []
        self.fehler = ""
        self.auftrag = None         # laufende Analyse


class BezeichnungDelegate(QStyledItemDelegate):
    """Bezeichnung frei eintippen oder aus den Vorschlägen wählen."""

    def __init__(self, fenster):
        super().__init__(fenster)
        self.fenster = fenster

    def createEditor(self, parent, option, index):
        box = QComboBox(parent)
        box.setEditable(True)
        box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        box.addItems(self.fenster.eintraege[index.row()].vorschlaege)
        return box

    def setEditorData(self, box, index):
        box.setEditText(index.data() or "")
        box.lineEdit().selectAll()

    def setModelData(self, box, model, index):
        model.setData(index, box.currentText())


class Tabelle(QTableWidget):
    dateien = Signal(list)
    verschoben = Signal(list, int)

    def __init__(self):
        super().__init__(0, len(SPALTEN))
        self.setHorizontalHeaderLabels(SPALTEN)
        self.verticalHeader().hide()
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDropIndicatorShown(True)
        self.setDragDropOverwriteMode(False)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)

    def zeilen(self):
        return sorted({i.row() for i in self.selectionModel().selectedRows()})

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls() or ev.source() is self:
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev):
        super().dragMoveEvent(ev)       # zeichnet die Einfügemarke
        if ev.mimeData().hasUrls() or ev.source() is self:
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()
            self.dateien.emit([u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()])
        elif ev.source() is self:
            pos = ev.position().toPoint()
            ziel = self.rowAt(pos.y())
            if ziel < 0:
                ziel = self.rowCount()
            elif pos.y() > self.visualRect(self.model().index(ziel, 0)).center().y():
                ziel += 1
            ev.setDropAction(Qt.DropAction.IgnoreAction)    # Qt soll keine Zeilen löschen
            ev.accept()
            self.verschoben.emit(self.zeilen(), ziel)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if not self.rowCount():
            p = QPainter(self.viewport())
            p.setPen(QColor("#777"))
            p.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter,
                       "PDF-Dateien, Bilder oder Ordner hierher ziehen\noder oben auf „Dateien öffnen“ klicken")


class Vorschau(QLabel):
    geklickt = Signal(float, float)

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(280, 380)
        self.setStyleSheet("background:#6b6f76; color:white;")
        self.bild = None

    def zeige(self, bild, text=""):
        self.bild = bild
        if bild is None:
            self.setPixmap(QPixmap())
            self.setText(text)
            return
        dpr = self.devicePixelRatioF()
        pm = QPixmap.fromImage(bild).scaled(self.size() * dpr, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
        self.setPixmap(pm)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.bild is not None:
            self.zeige(self.bild)

    def mousePressEvent(self, ev):
        if self.bild is None:
            return
        g = self.pixmap().deviceIndependentSize()
        x = (ev.position().x() - (self.width() - g.width()) / 2) / g.width()
        y = (ev.position().y() - (self.height() - g.height()) / 2) / g.height()
        if 0 <= x <= 1 and 0 <= y <= 1:
            self.geklickt.emit(x, y)


def natuerlich(pfad):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", os.path.basename(pfad))]


class Fenster(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Anlagenstempler")
        self.resize(1320, 800)
        self.setAcceptDrops(True)
        self.eintraege = []
        self.seite = 0
        self._fuellt = False
        self.pool = None
        self.speicher = QSettings("Anlagenstempler", "Anlagenstempler")
        self._aufbau()
        self._laden()

        self.vorschau_timer = QTimer(self, singleShot=True, interval=120)
        self.vorschau_timer.timeout.connect(self._vorschau)
        self.analyse_timer = QTimer(self, interval=150)
        self.analyse_timer.timeout.connect(self._analyse_abholen)
        self.aktualisieren()

    # ------------------------------------------------------------ Aufbau
    def _aufbau(self):
        self.art = QComboBox()
        for name, wert in ARTEN:
            self.art.addItem(name, wert)
        self.frei = QLineEdit(placeholderText="z. B. Anlage BK oder Beweisstück")
        self.start_nr = QSpinBox(minimum=1, maximum=9999)
        self.lfd_start = QSpinBox(minimum=1, maximum=9999)
        self.lfd_start.setToolTip("Höher beginnen, wenn z. B. Klage und Vollmacht schon 0001 und 0002 sind")
        self.stellen = QComboBox()
        for name, n in (("0001", 4), ("001", 3), ("01", 2), ("ohne", 0)):
            self.stellen.addItem(name, n)
        self.az = QLineEdit(placeholderText="optional, z. B. 21 O 123/25")
        self.umlaute = QCheckBox("Umlaute im Dateinamen ersetzen (ä → ae)")

        self.position = QComboBox()
        for k, name in kern.POSITIONEN.items():
            self.position.addItem(name, k)
        self.groesse = QSpinBox(minimum=8, maximum=28, value=11, suffix=" pt")
        self.farbe = QComboBox()
        self.farbe.addItems(kern.FARBEN)
        self.leerzeichen = QCheckBox("Leerzeichen vor der Nummer (Anlage K 1)")
        self.rahmen = QCheckBox("Rahmen")
        self.alle = QCheckBox("Auf allen Seiten stempeln")
        self.alte = QCheckBox("Alten Stempel entfernen (z. B. Anlage K 11)")
        self.alte.setToolTip("Löscht in den Kopien vorhandene Anlagenstempel, damit nicht zwei Nummern auf der Seite stehen")

        g1 = QGroupBox("Anlagenbezeichnung")
        f = QFormLayout(g1)
        f.addRow("Art", self.art)
        f.addRow("Frei", self.frei)
        self.frei_label = f.labelForField(self.frei)
        f.addRow("Beginnt bei Nr.", self.start_nr)
        g2 = QGroupBox("Dateiname")
        f = QFormLayout(g2)
        z = QHBoxLayout()
        z.addWidget(self.stellen)
        z.addWidget(QLabel("beginnt bei"))
        z.addWidget(self.lfd_start)
        f.addRow("Laufende Nr.", z)
        f.addRow("Aktenzeichen", self.az)
        f.addRow(self.umlaute)
        g3 = QGroupBox("Stempel")
        f = QFormLayout(g3)
        f.addRow("Position", self.position)
        z = QHBoxLayout()
        z.addWidget(self.groesse)
        z.addWidget(self.farbe)
        z.addWidget(self.rahmen)
        f.addRow("Schrift", z)
        z = QHBoxLayout()
        z.addWidget(self.leerzeichen)
        z.addWidget(self.alle)
        f.addRow(z)
        f.addRow(self.alte)
        oben = QHBoxLayout()
        for g in (g1, g2, g3):
            oben.addWidget(g, 1)

        self.tabelle = Tabelle()
        self.tabelle.setItemDelegateForColumn(S_BEZ, BezeichnungDelegate(self))
        kopf = self.tabelle.horizontalHeader()
        for s, b in zip(range(6), (48, 40, 230, 270, 170, 120)):
            self.tabelle.setColumnWidth(s, b)
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        kopf.setStretchLastSection(True)
        self.tabelle.dateien.connect(self.hinzufuegen)
        self.tabelle.verschoben.connect(self.verschieben)
        self.tabelle.itemChanged.connect(self._bearbeitet)
        self.tabelle.itemSelectionChanged.connect(self._auswahl)

        def knopf(text, fn, tip=""):
            k = QPushButton(text)
            k.clicked.connect(lambda: fn())
            k.setToolTip(tip)
            return k

        leiste = QHBoxLayout()
        leiste.addWidget(knopf("Dateien öffnen …", self.oeffnen_dialog))
        leiste.addWidget(knopf("▲ Nach oben", lambda: self.ruecken(-1)))
        leiste.addWidget(knopf("▼ Nach unten", lambda: self.ruecken(1)))
        leiste.addWidget(knopf("Entfernen", self.entfernen, "Nur aus der Liste, die Datei bleibt erhalten"))
        leiste.addWidget(knopf("Liste leeren", self.leeren))
        leiste.addStretch()
        links = QWidget()
        l = QVBoxLayout(links)
        l.setContentsMargins(0, 0, 0, 0)
        l.addLayout(leiste)
        l.addWidget(self.tabelle)

        self.bild = Vorschau()
        self.bild.geklickt.connect(self._stempel_setzen)
        self.seiten_label = QLabel()
        self.hinweis = QLabel(wordWrap=True)
        self.hinweis.setStyleSheet("color:#b03a00;")
        self.auto_knopf = knopf("Stempelstelle zurücksetzen", self._stempel_auto)
        blaettern = QHBoxLayout()
        blaettern.addWidget(knopf("◀", lambda: self._blaettern(-1)))
        blaettern.addWidget(self.seiten_label)
        blaettern.addWidget(knopf("▶", lambda: self._blaettern(1)))
        blaettern.addStretch()
        blaettern.addWidget(self.auto_knopf)
        rechts = QWidget()
        r = QVBoxLayout(rechts)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(QLabel("Vorschau – in das Bild klicken, um den Stempel dorthin zu setzen"))
        r.addWidget(self.bild, 1)
        r.addLayout(blaettern)
        r.addWidget(self.hinweis)

        teiler = QSplitter()
        teiler.addWidget(links)
        teiler.addWidget(rechts)
        teiler.setStretchFactor(0, 3)
        teiler.setStretchFactor(1, 1)
        teiler.setSizes([880, 420])

        self.status = QLabel()
        self.los = knopf("Anlagen erstellen …", self.erstellen)
        self.los.setStyleSheet("font-weight:bold; padding:8px 22px;")
        unten = QHBoxLayout()
        unten.addWidget(self.status, 1)
        unten.addWidget(self.los)

        mitte = QWidget()
        m = QVBoxLayout(mitte)
        m.addLayout(oben)
        m.addWidget(teiler, 1)
        m.addLayout(unten)
        self.setCentralWidget(mitte)
        QShortcut(QKeySequence.StandardKey.Open, self, self.oeffnen_dialog)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.tabelle, self.entfernen,
                  context=Qt.ShortcutContext.WidgetShortcut)

    def _laden(self):
        s = self.speicher

        def wahl(box, key, standard):
            i = box.findData(s.value(key, standard, type(standard)))
            box.setCurrentIndex(max(i, 0))

        self.art.setCurrentIndex(min(max(s.value("art", 0, int), 0), len(ARTEN) - 1))
        self.frei.setText(s.value("frei", "", str))
        wahl(self.stellen, "stellen", 4)
        wahl(self.position, "position", "auto")
        self.groesse.setValue(s.value("groesse", 11, int))
        self.farbe.setCurrentText(s.value("farbe", "Schwarz", str))
        self.umlaute.setChecked(s.value("umlaute", False, bool))
        self.leerzeichen.setChecked(s.value("leerzeichen", True, bool))
        self.rahmen.setChecked(s.value("rahmen", False, bool))
        self.alle.setChecked(s.value("alle", False, bool))
        for w, sig in ((self.art, "currentIndexChanged"), (self.stellen, "currentIndexChanged"),
                       (self.position, "currentIndexChanged"), (self.farbe, "currentIndexChanged"),
                       (self.start_nr, "valueChanged"), (self.lfd_start, "valueChanged"),
                       (self.groesse, "valueChanged"), (self.frei, "textChanged"), (self.az, "textChanged"),
                       (self.umlaute, "toggled"), (self.leerzeichen, "toggled"), (self.rahmen, "toggled"),
                       (self.alle, "toggled"), (self.alte, "toggled")):
            getattr(w, sig).connect(lambda *_: self.aktualisieren())

    def closeEvent(self, ev):
        s = self.speicher
        for k, v in (("art", self.art.currentIndex()), ("frei", self.frei.text()),
                     ("stellen", self.stellen.currentData()), ("position", self.position.currentData()),
                     ("groesse", self.groesse.value()), ("farbe", self.farbe.currentText()),
                     ("umlaute", self.umlaute.isChecked()), ("leerzeichen", self.leerzeichen.isChecked()),
                     ("rahmen", self.rahmen.isChecked()), ("alle", self.alle.isChecked())):
            s.setValue(k, v)
        if self.pool:
            self.pool.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(ev)

    def einstellungen(self):
        praefix = self.art.currentData()
        if praefix is None:
            praefix = self.frei.text().strip() or "Anlage"
        return kern.Einstellungen(
            praefix=praefix, leerzeichen=self.leerzeichen.isChecked(), start_nr=self.start_nr.value(),
            lfd_start=self.lfd_start.value(), lfd_stellen=self.stellen.currentData(), aktenzeichen=self.az.text(),
            umlaute_ersetzen=self.umlaute.isChecked(), schriftgroesse=self.groesse.value(),
            farbe=self.farbe.currentText(), rahmen=self.rahmen.isChecked(), alle_seiten=self.alle.isChecked(),
            position=self.position.currentData(), alte_entfernen=self.alte.isChecked())

    # ------------------------------------------------------------ Liste
    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        self.hinzufuegen([u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()])

    def oeffnen_dialog(self):
        muster = " ".join("*" + e for e in kern.ENDUNGEN)
        pfade, _ = QFileDialog.getOpenFileNames(self, "Anlagen auswählen", self.speicher.value("quelle", "", str),
                                                f"PDF und Bilder ({muster})")
        self.hinzufuegen(pfade)

    def hinzufuegen(self, pfade):
        dateien, falsch = [], []
        for p in sorted(pfade, key=natuerlich):
            if os.path.isdir(p):
                dateien += sorted((os.path.join(p, n) for n in os.listdir(p) if n.lower().endswith(kern.ENDUNGEN)),
                                  key=natuerlich)
            elif p.lower().endswith(kern.ENDUNGEN):
                dateien.append(p)
            else:
                falsch.append(os.path.basename(p))
        if dateien:
            self.speicher.setValue("quelle", os.path.dirname(dateien[0]))
        erste = len(self.eintraege)
        for p in dateien:
            e = Eintrag(os.path.abspath(p))
            self._analyse_starten(e)
            self.eintraege.append(e)
        self.aktualisieren()
        if dateien and not self.tabelle.zeilen():
            self.tabelle.selectRow(erste)
        if falsch:
            QMessageBox.information(self, "Nicht übernommen",
                                    "Diese Dateien sind weder PDF noch Bild. Word-Dateien bitte zuerst als PDF "
                                    "speichern:\n\n" + "\n".join(falsch))

    def _analyse_starten(self, e):
        # Eigener Prozess, damit die Oberfläche während der Texterkennung bedienbar bleibt.
        try:
            if self.pool is None:
                self.pool = ProcessPoolExecutor(max_workers=2, mp_context=multiprocessing.get_context("spawn"))
            e.auftrag = self.pool.submit(erkennung.analysiere, e.pfad)
        except Exception:
            self.pool = None
            self._ohne_analyse(e)
        self.analyse_timer.start()

    def _ohne_analyse(self, e):
        e.auftrag = None
        name = erkennung.bezeichnung_aus_dateiname(e.pfad)[0] or "Dokument"
        e.vorschlaege = [name]
        e.bezeichnung = e.bezeichnung or name
        e.hinweise = ["Inhalt konnte nicht ausgewertet werden"]

    def _analyse_abholen(self):
        neu = False
        for e in self.eintraege:
            if e.auftrag is None or not e.auftrag.done():
                continue
            auftrag, e.auftrag, neu = e.auftrag, None, True
            try:
                erg = auftrag.result()
            except Exception:       # Analyseprozess abgestürzt
                self.pool = None
                self._ohne_analyse(e)
                continue
            e.vorschlaege, e.hinweise, e.fehler = erg["vorschlaege"], erg["hinweise"], erg["fehler"]
            if not e.bezeichnung and e.vorschlaege:
                e.bezeichnung = e.vorschlaege[0]
        if not any(e.auftrag for e in self.eintraege):
            self.analyse_timer.stop()
        if neu:
            self.aktualisieren()

    def verschieben(self, zeilen, ziel):
        if not zeilen:
            return
        bewegt = [self.eintraege[z] for z in zeilen]
        vorher = sum(1 for z in zeilen if z < ziel)
        rest = [e for i, e in enumerate(self.eintraege) if i not in zeilen]
        ziel -= vorher
        self.eintraege = rest[:ziel] + bewegt + rest[ziel:]
        self.aktualisieren()
        self._markieren(range(ziel, ziel + len(bewegt)))

    def ruecken(self, richtung):
        z = self.tabelle.zeilen()
        if not z:
            return
        if richtung < 0 and z[0] > 0:
            self.verschieben(z, z[0] - 1)
        elif richtung > 0 and z[-1] < len(self.eintraege) - 1:
            self.verschieben(z, z[-1] + 2)

    def _markieren(self, zeilen):
        self.tabelle.clearSelection()
        modell = self.tabelle.selectionModel()
        for z in zeilen:
            modell.select(self.tabelle.model().index(z, 0),
                          modell.SelectionFlag.Select | modell.SelectionFlag.Rows)

    def entfernen(self):
        weg = set(self.tabelle.zeilen())
        for z in weg:
            if self.eintraege[z].auftrag:
                self.eintraege[z].auftrag.cancel()
        self.eintraege = [e for i, e in enumerate(self.eintraege) if i not in weg]
        self.aktualisieren()
        self._auswahl()

    def leeren(self):
        self.tabelle.selectAll()
        self.entfernen()

    def plan(self):
        """[(Eintrag, laufende Nr., Anlagennummer, Dateiname)]"""
        e = self.einstellungen()
        nrn = kern.nummern([x.nr_vorgabe for x in self.eintraege], e.start_nr)
        return [(x, e.lfd_start + i, nr, kern.dateiname(e, e.lfd_start + i, nr, x.bezeichnung))
                for i, (x, nr) in enumerate(zip(self.eintraege, nrn))]

    def aktualisieren(self):
        frei = self.art.currentData() is None
        self.frei.setVisible(frei)
        self.frei_label.setVisible(frei)
        self.lfd_start.setEnabled(bool(self.stellen.currentData()))
        plan = self.plan()
        namen = [p[3].lower() for p in plan]
        self._fuellt = True
        t = self.tabelle
        t.setRowCount(len(plan))
        bearbeitbar = Qt.ItemFlag.ItemIsEditable
        for z, (x, lfd, nr, neu) in enumerate(plan):
            hinweise = list(x.hinweise)
            if x.fehler:
                hinweise.insert(0, "Fehler: " + x.fehler)
            if namen.count(neu.lower()) > 1:
                hinweise.insert(0, "Dateiname doppelt")
            if x.auftrag:
                hinweise = ["Wird gelesen …"]
            stellen = self.stellen.currentData()
            werte = [f"{lfd:0{stellen}d}" if stellen else "–", nr, x.bezeichnung, neu,
                     "; ".join(hinweise), os.path.basename(x.pfad)]
            for s, w in enumerate(werte):
                it = t.item(z, s)
                if it is None:
                    it = QTableWidgetItem()
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
                    if s not in (S_NR, S_BEZ):
                        it.setFlags(it.flags() & ~bearbeitbar)
                    t.setItem(z, s, it)
                if it.text() != w:
                    it.setText(w)
                it.setToolTip(x.pfad if s == S_ALT else w)
                rot = s == S_HINWEIS and w and not x.auftrag
                it.setForeground(QBrush(QColor("#b03a00")) if rot else QBrush())
                schrift = it.font()
                schrift.setBold(s == S_NR and bool(x.nr_vorgabe))
                it.setFont(schrift)
        self._fuellt = False
        offen = sum(1 for x in self.eintraege if x.auftrag)
        self.status.setText(f"{offen} von {len(plan)} Dokumenten werden noch gelesen …" if offen
                            else f"{len(plan)} Anlagen. Die Originaldateien werden nicht verändert.")
        self.los.setEnabled(bool(plan) and not offen)
        if hasattr(self, "vorschau_timer"):
            self.vorschau_timer.start()

    def _bearbeitet(self, it):
        if self._fuellt:
            return
        x = self.eintraege[it.row()]
        if it.column() == S_BEZ:
            x.bezeichnung = kern.saeubern(it.text())
        elif it.column() == S_NR:
            text = it.text().strip()
            nr = kern.gueltige_nummer(text)
            if not text:
                x.nr_vorgabe = ""       # wieder automatisch zählen
            elif nr:
                x.nr_vorgabe = nr
            else:
                QMessageBox.information(self, "Nummer", "Bitte eine Zahl eingeben, wahlweise mit Buchstabe, z. B. 7 oder 3a.")
        # Erst nach Abschluss der Bearbeitung neu füllen
        QTimer.singleShot(0, self.aktualisieren)

    # ------------------------------------------------------------ Vorschau
    def _aktuell(self):
        z = self.tabelle.zeilen()
        return z[0] if z and z[0] < len(self.eintraege) else None

    def _auswahl(self):
        self.seite = 0
        self.vorschau_timer.start()

    def _vorschau(self):
        z = self._aktuell()
        self.auto_knopf.setEnabled(z is not None and self.eintraege[z].position is not None)
        self.seiten_label.setText("")
        self.hinweis.setText("; ".join(self.eintraege[z].hinweise) if z is not None else "")
        if z is None:
            self.bild.zeige(None, "Keine Anlage ausgewählt")
            return
        x, _, nr, _ = self.plan()[z]
        e = self.einstellungen()
        try:
            with kern.oeffnen(x.pfad) as doc:
                self.seite = min(max(self.seite, 0), doc.page_count - 1)
                kern.stempeln(doc, kern.stempeltext(e, nr), e, x.position, seiten=[self.seite])
                s = doc[self.seite]
                f = 1500 / max(s.rect.width, s.rect.height)
                p = s.get_pixmap(matrix=pymupdf.Matrix(f, f), alpha=False)
                bild = QImage(p.samples, p.width, p.height, p.stride, QImage.Format.Format_RGB888).copy()
                self.seiten_label.setText(f"Seite {self.seite + 1} von {doc.page_count}")
            self.bild.zeige(bild)
        except Exception as ex:
            self.bild.zeige(None, f"Vorschau nicht möglich:\n{ex}")

    def _blaettern(self, d):
        self.seite += d
        self._vorschau()

    def _stempel_setzen(self, x, y):
        z = self._aktuell()
        if z is not None and (self.seite == 0 or self.alle.isChecked()):
            self.eintraege[z].position = (x, y)
            self._vorschau()

    def _stempel_auto(self):
        z = self._aktuell()
        if z is not None:
            self.eintraege[z].position = None
            self._vorschau()

    # ------------------------------------------------------------ Ausgabe
    def erstellen(self):
        plan, e = self.plan(), self.einstellungen()
        namen = [p[3].lower() for p in plan]
        doppelt = sorted({p[3] for p in plan if namen.count(p[3].lower()) > 1})
        if doppelt:
            QMessageBox.warning(self, "Doppelte Dateinamen",
                                "Diese Namen kommen mehrfach vor. Bitte Nummer oder Bezeichnung ändern:\n\n" + "\n".join(doppelt))
            return
        defekt = [os.path.basename(p[0].pfad) for p in plan if p[0].fehler]
        if defekt:
            QMessageBox.warning(self, "Nicht lesbare Dateien",
                                "Bitte diese Dateien ersetzen oder aus der Liste entfernen:\n\n" + "\n".join(defekt))
            return
        ordner = QFileDialog.getExistingDirectory(self, "Ordner für die fertigen Anlagen wählen",
                                                  self.speicher.value("ziel", "", str) or os.path.dirname(plan[0][0].pfad))
        if not ordner:
            return
        ziele = [os.path.join(ordner, p[3]) for p in plan]
        quellen = {os.path.normcase(os.path.realpath(p[0].pfad)) for p in plan}
        if any(os.path.normcase(os.path.realpath(z)) in quellen for z in ziele):
            QMessageBox.warning(self, "Ordner", "In diesem Ordner würde eine Originaldatei überschrieben. "
                                                "Bitte einen anderen Ordner wählen.")
            return
        da = [os.path.basename(z) for z in ziele if os.path.exists(z)]
        if da and QMessageBox.question(self, "Dateien ersetzen?",
                                       "Diese Dateien gibt es dort schon. Ersetzen?\n\n" + "\n".join(da[:15])
                                       + ("\n…" if len(da) > 15 else "")) != QMessageBox.StandardButton.Yes:
            return
        self.speicher.setValue("ziel", ordner)

        balken = QProgressDialog("Anlagen werden erstellt …", "Abbrechen", 0, len(plan), self)
        balken.setWindowModality(Qt.WindowModality.WindowModal)
        balken.setMinimumDuration(0)
        fertig, fehler, pruefen = 0, [], []
        for i, ((x, _, nr, neu), ziel) in enumerate(zip(plan, ziele)):
            balken.setValue(i)
            QApplication.processEvents()
            if balken.wasCanceled():
                break
            try:
                if not kern.verarbeite(x.pfad, ziel, kern.stempeltext(e, nr), e, x.position):
                    pruefen.append(neu)
                fertig += 1
            except Exception as ex:
                fehler.append(f"{neu}: {ex}")
        balken.reset()

        text = f"{fertig} von {len(plan)} Anlagen erstellt in:\n{ordner}"
        if pruefen:
            text += ("\n\nKeine freie Stelle gefunden, der Stempel steht weiß hinterlegt auf dem Inhalt. "
                     "Bitte prüfen und bei Bedarf per Klick in die Vorschau versetzen:\n" + "\n".join(pruefen))
        if fehler:
            text += "\n\nNicht erstellt:\n" + "\n".join(fehler)
        box = QMessageBox(QMessageBox.Icon.Warning if fehler or pruefen else QMessageBox.Icon.Information,
                          "Fertig", text, parent=self)
        auf = box.addButton("Ordner öffnen", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Schließen", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is auf:
            QDesktopServices.openUrl(QUrl.fromLocalFile(ordner))


def main():
    app = QApplication(sys.argv)
    f = Fenster()
    f.show()
    if sys.argv[1:]:
        f.hinzufuegen(sys.argv[1:])
    sys.exit(app.exec())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
