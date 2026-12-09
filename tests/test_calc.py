from datetime import date

import pytest

from core.beispiel import beispiel_projekt
from core.calc import add_months, berechne
from core.models import Kostenposten, Mieter, Projekt


def by_name(erg, name):
    return next(m for m in erg.mieter if m.mieter.name == name)


def test_beispiel_entspricht_excel():
    erg = berechne(beispiel_projekt(), heute=date(2026, 12, 9))
    erwartet = {"Familie Beispiel": 2556.50, "Herr Muster": 1018.74, "Frau Test": 1247.21, "Herr Probe": 1541.71}
    for name, soll in erwartet.items():
        assert by_name(erg, name).kostenanteil == pytest.approx(soll, abs=0.03)
    assert by_name(erg, "Familie Beispiel").saldo == pytest.approx(756.50, abs=0.03)
    assert by_name(erg, "Familie Beispiel").arbeitskosten == pytest.approx(420.0, abs=0.01)
    assert erg.umlage_gesamt == 6500.0            # Reparatur (nicht umlagefähig) ausgeschlossen
    assert erg.vermieteranteil == pytest.approx(135.84, abs=0.03)
    assert erg.verteilt + erg.vermieteranteil == pytest.approx(erg.umlage_gesamt, abs=0.005)
    assert erg.frist == date(2026, 12, 31) and erg.tage_bis_frist == 22
    assert erg.warnungen == []


def test_tagesgenau_und_monate():
    erg = berechne(beispiel_projekt())
    herr_muster = by_name(erg, "Herr Muster")
    assert herr_muster.tage == 151 and herr_muster.monate == 5
    assert herr_muster.vorauszahlung == 850.0
    assert by_name(erg, "Frau Test").tage == 184


def test_vz_ist_ueberschreibt():
    p = beispiel_projekt(); p.mieter[0].vz_ist = 1000
    assert by_name(berechne(p), "Familie Beispiel").vorauszahlung == 1000


def test_gesamtverbrauch_haus_differenz_traegt_vermieter():
    p = beispiel_projekt(); p.einstellungen.gesamtverbrauch[0] = 200  # Summe Mieter = 140
    erg = berechne(p)
    assert erg.quotensumme["Verbrauch 1"] == pytest.approx(0.7)


def test_ueberschneidung_gleiche_einheit_wird_gemeldet():
    p = beispiel_projekt(); p.mieter[2].einzug = date(2025, 5, 1)   # Frau Test zieht schon im Mai in WE 2 ein
    assert any("überschneiden" in w for w in berechne(p).warnungen)


def test_fehlender_schluessel_und_nenner_null():
    p = Projekt(mieter=[Mieter("A", "WE1", 50, None, None, 1, 100)],
                kosten=[Kostenposten("Strom", 100, ""), Kostenposten("Wasser", 100, "Verbrauch 1")])
    erg = berechne(p)
    assert any("Verteilerschlüssel fehlt" in w for w in erg.warnungen)
    assert any("Kein Verbrauch" in w for w in erg.warnungen)
    assert erg.mieter[0].kostenanteil == 0.0     # keine Division durch 0


def test_auszug_vor_einzug_und_mieter_ausserhalb():
    p = beispiel_projekt()
    p.mieter[0].einzug, p.mieter[0].auszug = date(2025, 6, 1), date(2025, 3, 1)
    me = by_name(berechne(p), "Familie Beispiel")
    assert me.tage == 0 and "Auszug liegt vor Einzug." in me.hinweise


def test_add_months_monatsende():
    assert add_months(date(2025, 12, 31), 12) == date(2026, 12, 31)
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)
