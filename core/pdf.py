"""PDF-Erzeugung (ReportLab): Anschreiben + Abrechnung je Mieter, optional alle als ZIP."""
from __future__ import annotations

import re
import zipfile
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .calc import Ergebnis, MieterErgebnis
from .fmt import datum, eur, prozent, zahl
from .models import SCHLUESSEL
from .texte import anschreiben

_base = getSampleStyleSheet()
NORMAL = ParagraphStyle("n", parent=_base["Normal"], fontName="Helvetica", fontSize=10, leading=14)
SMALL = ParagraphStyle("s", parent=NORMAL, fontSize=8, leading=10, textColor=colors.HexColor("#555555"))
BOLD = ParagraphStyle("b", parent=NORMAL, fontName="Helvetica-Bold")
H1 = ParagraphStyle("h1", parent=NORMAL, fontName="Helvetica-Bold", fontSize=15, leading=19, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=NORMAL, fontName="Helvetica-Bold", fontSize=11, leading=14, spaceBefore=10, spaceAfter=4)
RIGHT = ParagraphStyle("r", parent=NORMAL, alignment=2)
NAVY = colors.HexColor("#1F3864")
LIGHT = colors.HexColor("#D9E1F2")


def _p(text: str, style=NORMAL) -> Paragraph:
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _footer(erg: Ergebnis):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(22 * mm, 10 * mm, f"Betriebskostenabrechnung {erg.einstellungen.immobilie}")
        canvas.drawRightString(190 * mm, 10 * mm, f"Seite {doc.page}")
        canvas.restoreState()
    return draw


def _schluessel_label(erg: Ergebnis, key: str) -> tuple[str, int]:
    s = erg.einstellungen
    return {
        "Wohnfläche": ("Wohnfläche (m² × Tage)", 0), "Wohneinheiten": ("Wohneinheiten (Tage)", 0),
        "Personen": ("Personen (Personen × Tage)", 0),
        "Verbrauch 1": (s.zaehler_namen[0] or "Verbrauch 1", 2),
        "Verbrauch 2": (s.zaehler_namen[1] or "Verbrauch 2", 2),
        "Verbrauch 3": (s.zaehler_namen[2] or "Verbrauch 3", 2),
    }[key]


def mieter_pdf(erg: Ergebnis, me: MieterErgebnis) -> bytes:
    s = erg.einstellungen
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=22 * mm, rightMargin=20 * mm,
                            topMargin=20 * mm, bottomMargin=18 * mm,
                            title=f"Betriebskostenabrechnung {me.mieter.name}", author=s.vermieter)
    st = []

    # ---------------- Seite 1: Anschreiben ----------------
    absender = f"{s.vermieter} · {s.vermieter_anschrift}".strip(" ·")
    st += [_p(absender, SMALL), Spacer(1, 10 * mm)]
    st += [_p(me.mieter.name, BOLD), _p(f"{s.anschrift}" + (f" · {me.mieter.einheit}" if me.mieter.einheit else "")),
           Spacer(1, 12 * mm)]
    st += [Paragraph(escape(datum(s.abrechnungsdatum)), RIGHT), Spacer(1, 6 * mm)]
    st += [_p(f"Betriebskostenabrechnung {datum(me.von)} – {datum(me.bis)}", H1)]
    for i, para in enumerate(anschreiben(erg, me)):
        st += [_p(para), Spacer(1, 4 * mm if i < 3 else 2 * mm)]
        if i == 4:
            st.append(Spacer(1, 8 * mm))
    st.append(PageBreak())

    # ---------------- Seite 2: Abrechnung ----------------
    st += [_p("Abrechnung der Betriebskosten", H1)]
    info = [
        ["Objekt", s.immobilie, "Zeitraum", f"{datum(me.von)} – {datum(me.bis)}"],
        ["Mieter", me.mieter.name, "Tage", str(me.tage)],
        ["Einheit", me.mieter.einheit, "Wohnfläche", f"{zahl(me.mieter.flaeche)} m²"],
        ["Vermieter", s.vermieter, "Personen", str(me.mieter.personen)],
    ]
    t = Table([[_p(c, SMALL if j % 2 == 0 else NORMAL) for j, c in enumerate(r)] for r in info],
              colWidths=[22 * mm, 66 * mm, 24 * mm, 56 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                           ("TOPPADDING", (0, 0), (-1, -1), 2)]))
    st += [t, Spacer(1, 4 * mm)]

    head = [_p("Kostenart", ParagraphStyle("th", parent=BOLD, textColor=colors.white)),
            _p("Gesamtkosten Haus", ParagraphStyle("thr", parent=BOLD, textColor=colors.white, alignment=2)),
            _p("Schlüssel", ParagraphStyle("th2", parent=BOLD, textColor=colors.white)),
            _p("Ihr Anteil", ParagraphStyle("thr2", parent=BOLD, textColor=colors.white, alignment=2))]
    rows = [head] + [[_p(a.bezeichnung), Paragraph(eur(a.betrag), RIGHT), _p(a.schluessel or "–"),
                      Paragraph(eur(a.anteil), RIGHT)] for a in me.posten]
    rows.append([_p("Summe Ihrer Kostenanteile", BOLD), "", "", Paragraph(f"<b>{eur(me.kostenanteil)}</b>", RIGHT)])
    rows.append([_p(f"abzüglich Vorauszahlungen ({me.monate} Monate)"), "", "", Paragraph(eur(me.vorauszahlung), RIGHT)])
    titel = "Nachzahlung" if me.saldo > 0.004 else "Guthaben" if me.saldo < -0.004 else "Ergebnis"
    rows.append([_p(titel, BOLD), "", "", Paragraph(f"<b>{eur(abs(me.saldo))}</b>", RIGHT)])
    n = len(rows)
    tbl = Table(rows, colWidths=[68 * mm, 34 * mm, 32 * mm, 34 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, n - 4), 0.3, colors.HexColor("#BFBFBF")),
        ("LINEABOVE", (0, n - 3), (-1, n - 3), 0.8, colors.black),
        ("BACKGROUND", (0, n - 1), (-1, n - 1), LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    st.append(tbl)

    if me.arbeitskosten > 0:
        st += [Spacer(1, 4 * mm),
               _p(f"Darin enthaltene Arbeitskosten (§ 35a EStG, Handwerkerleistungen/haushaltsnahe Dienstleistungen): "
                  f"{eur(me.arbeitskosten)}.", SMALL)]

    # Berechnungsgrundlagen
    verwendet = [k for k in SCHLUESSEL if any(a.schluessel == k for a in me.posten)]
    if verwendet:
        st.append(_p("Berechnungsgrundlagen der Verteilerschlüssel", H2))
        g = [[_p("Schlüssel", SMALL), _p("Ihr Wert", SMALL), _p("Gesamt", SMALL), _p("Ihr Anteil", SMALL)]]
        for k in verwendet:
            q = me.quoten[k]
            label, dec = _schluessel_label(erg, k)
            g.append([_p(label), Paragraph(zahl(q.wert, dec), RIGHT), Paragraph(zahl(q.gesamt, dec), RIGHT),
                      Paragraph(prozent(q.quote), RIGHT)])
        gt = Table(g, colWidths=[68 * mm, 32 * mm, 34 * mm, 34 * mm])
        gt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.grey),
                                ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        st.append(gt)
    st += [Spacer(1, 3 * mm),
           _p("Nicht umlagefähige Kosten sowie auf Leerstand entfallende Anteile trägt der Vermieter.", SMALL)]

    doc.build(st, onFirstPage=_footer(erg), onLaterPages=_footer(erg))
    return buf.getvalue()


def dateiname(me: MieterErgebnis, erg: Ergebnis) -> str:
    teile = f"Abrechnung_{erg.einstellungen.bis.year}_{me.mieter.einheit}_{me.mieter.name}"
    return re.sub(r"[^A-Za-z0-9ÄÖÜäöüß_-]+", "_", teile).strip("_") + ".pdf"


def alle_pdfs_zip(erg: Ergebnis) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for me in erg.mieter:
            if me.tage > 0:
                z.writestr(dateiname(me, erg), mieter_pdf(erg, me))
    return buf.getvalue()
