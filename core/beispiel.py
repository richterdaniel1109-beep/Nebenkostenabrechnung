"""Beispieldaten – identisch mit der Excel-Arbeitsmappe."""
from __future__ import annotations

from datetime import date

from .models import Einstellungen, Kostenposten, Mieter, Projekt


def beispiel_projekt() -> Projekt:
    s = Einstellungen(
        immobilie="Musterstraße 1 (Beispiel)", anschrift="Musterstraße 1, 12345 Musterstadt",
        von=date(2025, 1, 1), bis=date(2025, 12, 31), gesamtflaeche=200.0, einheiten=3,
        vermieter="Max Mustervermieter (Beispiel)", vermieter_anschrift="Vermieterweg 2, 12345 Musterstadt",
        abrechnungsdatum=date.today(),
        zahlungsinfo="Bitte überweisen Sie den Betrag auf das bekannte Mietkonto bzw. teilen Sie uns "
                     "Ihre Bankverbindung für das Guthaben mit.")
    mieter = [
        Mieter("Familie Beispiel", "WE 1", 70, None, None, 3, 150, None, [62, 0, 0]),
        Mieter("Herr Muster", "WE 2", 80, None, date(2025, 5, 31), 2, 170, None, [20, 0, 0]),
        Mieter("Frau Test", "WE 2", 80, date(2025, 7, 1), None, 1, 175, None, [30, 0, 0]),
        Mieter("Herr Probe", "WE 3", 50, None, None, 1, 100, None, [28, 0, 0]),
    ]
    kosten = [
        Kostenposten("Grundsteuer", 1260, "Wohnfläche"),
        Kostenposten("Gebäudeversicherung", 980, "Wohnfläche"),
        Kostenposten("Hausmeister", 1500, "Wohnfläche", True, 1200),
        Kostenposten("Allgemeinstrom", 260, "Wohneinheiten"),
        Kostenposten("Müllabfuhr", 640, "Personen"),
        Kostenposten("Wasser / Abwasser", 1650, "Verbrauch 1"),
        Kostenposten("Straßenreinigung", 120, "Wohneinheiten"),
        Kostenposten("Schornsteinfeger", 90, "Wohneinheiten"),
        Kostenposten("Reparatur Dach (nicht umlagefähig)", 400, "Wohnfläche", False),
    ]
    return Projekt(s, mieter, kosten)


def leeres_projekt() -> Projekt:
    return Projekt(Einstellungen(), [], [])
