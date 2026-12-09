import zipfile
from io import BytesIO

from openpyxl import load_workbook

from core.beispiel import beispiel_projekt
from core.calc import berechne
from core.excel import export_excel
from core.models import Projekt
from core.pdf import alle_pdfs_zip, mieter_pdf


def test_pdf_und_zip():
    erg = berechne(beispiel_projekt())
    pdf = mieter_pdf(erg, erg.mieter[0])
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000
    z = zipfile.ZipFile(BytesIO(alle_pdfs_zip(erg)))
    assert len(z.namelist()) == 4


def test_excel_export():
    wb = load_workbook(BytesIO(export_excel(berechne(beispiel_projekt()))))
    assert wb.sheetnames == ["Übersicht", "Verteilung", "Nachweis"]


def test_json_roundtrip():
    p = beispiel_projekt()
    p2 = Projekt.from_dict(p.to_dict())
    assert p2.to_dict() == p.to_dict()
