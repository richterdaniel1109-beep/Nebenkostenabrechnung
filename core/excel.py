"""Excel-Export (Momentaufnahme mit Werten): Übersicht, Verteilung und Nachweis je Mieter."""
from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

from .calc import Ergebnis
from .models import SCHLUESSEL

F = "Arial"
HEAD = PatternFill("solid", fgColor="1F3864")
SUM = PatternFill("solid", fgColor="D9E1F2")
EUR = '#,##0.00 "€";-#,##0.00 "€";"-"'
DATE = "DD.MM.YYYY"


def _head(ws, row, labels):
    for i, t in enumerate(labels, 1):
        c = ws.cell(row, i, t)
        c.font = Font(name=F, bold=True, color="FFFFFF"); c.fill = HEAD
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def export_excel(erg: Ergebnis) -> bytes:
    wb = Workbook()
    s = erg.einstellungen

    ws = wb.active; ws.title = "Übersicht"
    ws["A1"] = f"Nebenkostenabrechnung {s.immobilie}"; ws["A1"].font = Font(name=F, size=14, bold=True)
    ws["A2"] = f"Zeitraum {s.von:%d.%m.%Y} – {s.bis:%d.%m.%Y}"; ws["A2"].font = Font(name=F)
    _head(ws, 4, ["Mieter", "Einheit", "Von", "Bis", "Tage", "Kostenanteil (€)", "Vorauszahlungen (€)", "Ergebnis (€)", "Art"])
    r = 5
    for me in erg.mieter:
        vals = [me.mieter.name, me.mieter.einheit, me.von, me.bis, me.tage, me.kostenanteil, me.vorauszahlung, me.saldo, me.art]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(r, c, v); cell.font = Font(name=F)
            if c in (3, 4): cell.number_format = DATE
            if c in (6, 7, 8): cell.number_format = EUR
        r += 1
    ws.cell(r, 1, "Summe").font = Font(name=F, bold=True)
    for c in (6, 7, 8):
        cell = ws.cell(r, c, f"=SUM({L(c)}5:{L(c)}{r - 1})"); cell.font = Font(name=F, bold=True); cell.number_format = EUR
    for c in range(1, 10): ws.cell(r, c).fill = SUM
    ws.cell(r + 2, 1, "Anteil Vermieter (Leerstand/nicht verteilt)").font = Font(name=F)
    c = ws.cell(r + 2, 6, erg.vermieteranteil); c.number_format = EUR; c.font = Font(name=F)
    for col, w in zip("ABCDEFGHI", [26, 10, 12, 12, 7, 18, 19, 16, 14]): ws.column_dimensions[col].width = w

    wv = wb.create_sheet("Verteilung")
    namen = [me.mieter.name for me in erg.mieter]
    _head(wv, 1, ["Kostenposten", "Schlüssel", "Betrag (€)"] + namen + ["Vermieter"])
    for i, p in enumerate(erg.posten):
        row = [p.bezeichnung, p.schluessel, p.betrag] + [me.posten[i].anteil for me in erg.mieter] + [p.vermieteranteil]
        for c, v in enumerate(row, 1):
            cell = wv.cell(i + 2, c, v); cell.font = Font(name=F)
            if c >= 3: cell.number_format = EUR
    last = len(erg.posten) + 2
    wv.cell(last, 1, "Summe").font = Font(name=F, bold=True)
    for c in range(3, 4 + len(namen) + 1):
        cell = wv.cell(last, c, f"=SUM({L(c)}2:{L(c)}{last - 1})"); cell.font = Font(name=F, bold=True); cell.number_format = EUR
    for c in range(1, 5 + len(namen)): wv.cell(last, c).fill = SUM
    wv.column_dimensions["A"].width = 34; wv.column_dimensions["B"].width = 15
    for c in range(3, 5 + len(namen)): wv.column_dimensions[L(c)].width = 16

    wn = wb.create_sheet("Nachweis")
    _head(wn, 1, ["Mieter", "Einheit", "Von", "Bis", "Tage", "Fläche (m²)", "Flächentage", "Personen", "Personentage", "Monate"])
    for i, me in enumerate(erg.mieter, 2):
        vals = [me.mieter.name, me.mieter.einheit, me.von, me.bis, me.tage, me.mieter.flaeche, me.flaechentage,
                me.mieter.personen, me.personentage, me.monate]
        for c, v in enumerate(vals, 1):
            cell = wn.cell(i, c, v); cell.font = Font(name=F)
            if c in (3, 4): cell.number_format = DATE
            if c in (6, 7): cell.number_format = "#,##0.00"
    for col, w in zip("ABCDEFGHIJ", [26, 10, 12, 12, 7, 12, 14, 10, 14, 9]): wn.column_dimensions[col].width = w
    row = len(erg.mieter) + 4
    wn.cell(row, 1, "Nenner der Verteilerschlüssel").font = Font(name=F, bold=True)
    for j, k in enumerate(SCHLUESSEL, 1):
        wn.cell(row + j, 1, k).font = Font(name=F)
        c = wn.cell(row + j, 2, erg.nenner[k]); c.font = Font(name=F); c.number_format = "#,##0.00"

    buf = BytesIO(); wb.save(buf)
    return buf.getvalue()
