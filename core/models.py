"""Datenmodell der Nebenkostenabrechnung (reine Python-Dataclasses, JSON-fähig)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

SCHLUESSEL = ["Wohnfläche", "Wohneinheiten", "Personen", "Verbrauch 1", "Verbrauch 2", "Verbrauch 3"]
FORMAT_VERSION = 1


def _iso(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d else None


def _parse(s: Optional[str]) -> Optional[date]:
    return date.fromisoformat(s) if s else None


@dataclass
class Einstellungen:
    immobilie: str = ""
    anschrift: str = ""
    von: date = field(default_factory=lambda: date(date.today().year - 1, 1, 1))
    bis: date = field(default_factory=lambda: date(date.today().year - 1, 12, 31))
    gesamtflaeche: float = 0.0          # m² aller Einheiten (auch bei Leerstand)
    einheiten: int = 0                  # Anzahl Wohneinheiten im Haus
    vermieter: str = ""
    vermieter_anschrift: str = ""
    abrechnungsdatum: date = field(default_factory=date.today)
    zahlungsinfo: str = ""
    zaehler_namen: list[str] = field(default_factory=lambda: ["Kaltwasser (m³)", "Zähler 2", "Zähler 3"])
    gesamtverbrauch: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])  # 0 = Summe der Mieter

    def to_dict(self) -> dict:
        return {
            "immobilie": self.immobilie, "anschrift": self.anschrift,
            "von": _iso(self.von), "bis": _iso(self.bis),
            "gesamtflaeche": self.gesamtflaeche, "einheiten": self.einheiten,
            "vermieter": self.vermieter, "vermieter_anschrift": self.vermieter_anschrift,
            "abrechnungsdatum": _iso(self.abrechnungsdatum), "zahlungsinfo": self.zahlungsinfo,
            "zaehler_namen": list(self.zaehler_namen), "gesamtverbrauch": list(self.gesamtverbrauch),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Einstellungen":
        base = cls()
        return cls(
            immobilie=d.get("immobilie", ""), anschrift=d.get("anschrift", ""),
            von=_parse(d.get("von")) or base.von, bis=_parse(d.get("bis")) or base.bis,
            gesamtflaeche=float(d.get("gesamtflaeche", 0) or 0), einheiten=int(d.get("einheiten", 0) or 0),
            vermieter=d.get("vermieter", ""), vermieter_anschrift=d.get("vermieter_anschrift", ""),
            abrechnungsdatum=_parse(d.get("abrechnungsdatum")) or date.today(),
            zahlungsinfo=d.get("zahlungsinfo", ""),
            zaehler_namen=(list(d.get("zaehler_namen") or base.zaehler_namen) + ["", "", ""])[:3],
            gesamtverbrauch=([float(x or 0) for x in d.get("gesamtverbrauch", [])] + [0.0, 0.0, 0.0])[:3],
        )


@dataclass
class Mieter:
    name: str
    einheit: str = ""
    flaeche: float = 0.0
    einzug: Optional[date] = None        # None = schon vor Beginn des Zeitraums
    auszug: Optional[date] = None        # None = bis Ende des Zeitraums
    personen: int = 0
    vz_monat: float = 0.0                # monatliche Nebenkosten-Vorauszahlung
    vz_ist: Optional[float] = None       # tatsächlich gezahlte Summe (überschreibt vz_monat × Monate)
    verbrauch: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])

    def to_dict(self) -> dict:
        return {
            "name": self.name, "einheit": self.einheit, "flaeche": self.flaeche,
            "einzug": _iso(self.einzug), "auszug": _iso(self.auszug), "personen": self.personen,
            "vz_monat": self.vz_monat, "vz_ist": self.vz_ist, "verbrauch": list(self.verbrauch),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Mieter":
        return cls(
            name=d.get("name", ""), einheit=d.get("einheit", ""), flaeche=float(d.get("flaeche", 0) or 0),
            einzug=_parse(d.get("einzug")), auszug=_parse(d.get("auszug")),
            personen=int(d.get("personen", 0) or 0), vz_monat=float(d.get("vz_monat", 0) or 0),
            vz_ist=None if d.get("vz_ist") is None else float(d["vz_ist"]),
            verbrauch=([float(x or 0) for x in d.get("verbrauch", [])] + [0.0, 0.0, 0.0])[:3],
        )


@dataclass
class Kostenposten:
    bezeichnung: str
    betrag: float = 0.0
    schluessel: str = ""
    umlagefaehig: bool = True
    arbeitskosten: float = 0.0           # davon Arbeitskosten nach § 35a EStG

    def to_dict(self) -> dict:
        return {"bezeichnung": self.bezeichnung, "betrag": self.betrag, "schluessel": self.schluessel,
                "umlagefaehig": self.umlagefaehig, "arbeitskosten": self.arbeitskosten}

    @classmethod
    def from_dict(cls, d: dict) -> "Kostenposten":
        return cls(d.get("bezeichnung", ""), float(d.get("betrag", 0) or 0), d.get("schluessel", "") or "",
                   bool(d.get("umlagefaehig", True)), float(d.get("arbeitskosten", 0) or 0))


@dataclass
class Projekt:
    einstellungen: Einstellungen = field(default_factory=Einstellungen)
    mieter: list[Mieter] = field(default_factory=list)
    kosten: list[Kostenposten] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"version": FORMAT_VERSION, "einstellungen": self.einstellungen.to_dict(),
                "mieter": [m.to_dict() for m in self.mieter], "kosten": [k.to_dict() for k in self.kosten]}

    @classmethod
    def from_dict(cls, d: dict) -> "Projekt":
        return cls(Einstellungen.from_dict(d.get("einstellungen", {})),
                   [Mieter.from_dict(x) for x in d.get("mieter", [])],
                   [Kostenposten.from_dict(x) for x in d.get("kosten", [])])
