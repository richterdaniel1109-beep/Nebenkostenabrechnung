"""Rechenkern: tagesgenaue Verteilung der Betriebskosten auf die Mieter.

Regeln (identisch zur Excel-Arbeitsmappe):
  * Wohnfläche:    Fläche × Tage ÷ (Gesamtfläche Haus × Tage im Zeitraum)
  * Wohneinheiten: Tage ÷ (Anzahl Einheiten × Tage im Zeitraum)
  * Personen:      Personen × Tage ÷ Summe aller Personentage
  * Verbrauch 1–3: Verbrauch ÷ Gesamtverbrauch (Hauszähler, sonst Summe der Mieter)
Leerstand und nicht verteilte Anteile trägt der Vermieter. Beträge je Posten und Mieter
werden kaufmännisch auf Cent gerundet, damit die Summen auf der Abrechnung stimmen.
"""
from __future__ import annotations

import calendar
import math
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from .models import SCHLUESSEL, Mieter, Projekt, Einstellungen
from .fmt import datum


def r2(x: float) -> float:
    return float(Decimal(str(round(x, 10))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, mo = d.year + m // 12, m % 12 + 1
    return date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


@dataclass
class Quote:
    schluessel: str
    wert: float        # Wert des Mieters (Flächentage, Tage, Personentage, Verbrauch)
    gesamt: float      # Nenner
    quote: float       # Anteil 0..1


@dataclass
class PostenInfo:
    bezeichnung: str
    betrag: float
    schluessel: str
    arbeitskosten: float
    vermieteranteil: float = 0.0


@dataclass
class PostenAnteil:
    bezeichnung: str
    betrag: float
    schluessel: str
    anteil: float
    arbeitskosten: float


@dataclass
class MieterErgebnis:
    mieter: Mieter
    von: Optional[date]
    bis: Optional[date]
    tage: int
    flaechentage: float
    personentage: float
    monate: int
    vorauszahlung: float
    quoten: dict[str, Quote]
    posten: list[PostenAnteil]
    kostenanteil: float
    arbeitskosten: float
    saldo: float                      # > 0 Nachzahlung, < 0 Guthaben
    neue_vorauszahlung: float
    hinweise: list[str] = field(default_factory=list)

    @property
    def art(self) -> str:
        return "Nachzahlung" if self.saldo > 0.004 else "Guthaben" if self.saldo < -0.004 else "ausgeglichen"


@dataclass
class Ergebnis:
    einstellungen: Einstellungen
    zeitraum_tage: int
    mieter: list[MieterErgebnis]
    posten: list[PostenInfo]
    umlage_gesamt: float
    verteilt: float
    vermieteranteil: float
    nenner: dict[str, float]
    quotensumme: dict[str, float]
    warnungen: list[str]
    frist: date
    tage_bis_frist: int


def berechne(p: Projekt, heute: Optional[date] = None) -> Ergebnis:
    s = p.einstellungen
    heute = heute or date.today()
    warn: list[str] = []
    zeitraum = max(0, (s.bis - s.von).days + 1)
    if zeitraum == 0:
        warn.append("Abrechnungszeitraum: 'bis' liegt vor 'von'.")

    # --- Zeiträume je Mieter ---------------------------------------------------------
    zeiten = []
    for m in p.mieter:
        von = max(m.einzug or s.von, s.von)
        bis = min(m.auszug or s.bis, s.bis)
        tage = max(0, (bis - von).days + 1)
        zeiten.append((von, bis, tage))

    # --- Nenner -----------------------------------------------------------------------
    flaechentage = [m.flaeche * t for m, (_, _, t) in zip(p.mieter, zeiten)]
    personentage = [m.personen * t for m, (_, _, t) in zip(p.mieter, zeiten)]
    nenner = {
        "Wohnfläche": s.gesamtflaeche * zeitraum,
        "Wohneinheiten": s.einheiten * zeitraum,
        "Personen": float(sum(personentage)),
    }
    for i in range(3):
        summe = sum(m.verbrauch[i] for m in p.mieter)
        gv = s.gesamtverbrauch[i]
        nenner[f"Verbrauch {i + 1}"] = gv if gv > 0 else summe

    # --- aktive Kostenposten ----------------------------------------------------------
    aktiv = [k for k in p.kosten if k.bezeichnung.strip() and k.umlagefaehig and k.betrag != 0]
    verwendet = {k.schluessel for k in aktiv}
    for k in aktiv:
        if k.schluessel not in SCHLUESSEL:
            warn.append(f"Kostenposten '{k.bezeichnung}': Verteilerschlüssel fehlt.")
        if k.arbeitskosten > k.betrag:
            warn.append(f"Kostenposten '{k.bezeichnung}': Arbeitskosten sind höher als der Gesamtbetrag.")
    if "Wohnfläche" in verwendet and s.gesamtflaeche <= 0:
        warn.append("Gesamtwohnfläche des Hauses fehlt (nötig für den Schlüssel 'Wohnfläche').")
    if "Wohneinheiten" in verwendet and s.einheiten <= 0:
        warn.append("Anzahl Wohneinheiten des Hauses fehlt (nötig für den Schlüssel 'Wohneinheiten').")
    if "Personen" in verwendet and nenner["Personen"] <= 0:
        warn.append("Keine Personentage vorhanden (nötig für den Schlüssel 'Personen').")
    for i in range(3):
        key = f"Verbrauch {i + 1}"
        if key in verwendet and nenner[key] <= 0:
            warn.append(f"Kein Verbrauch erfasst für '{key}'.")

    # --- Überschneidungen in derselben Einheit --------------------------------------------
    for a in range(len(p.mieter)):
        for b in range(a + 1, len(p.mieter)):
            ma, mb = p.mieter[a], p.mieter[b]
            if ma.einheit.strip() and ma.einheit.strip() == mb.einheit.strip():
                (va, ba, ta), (vb, bb, tb) = zeiten[a], zeiten[b]
                if ta and tb and va <= bb and vb <= ba:
                    warn.append(f"Einheit '{ma.einheit}': Mietzeiten von {ma.name} und {mb.name} überschneiden sich.")

    # --- Mieterergebnisse ---------------------------------------------------------------
    ergebnisse: list[MieterErgebnis] = []
    for idx, (m, (von, bis, tage)) in enumerate(zip(p.mieter, zeiten)):
        hinweise: list[str] = []
        if m.einzug and m.auszug and m.auszug < m.einzug:
            hinweise.append("Auszug liegt vor Einzug.")
        elif tage == 0:
            hinweise.append("Keine Mietzeit im Abrechnungszeitraum.")
        if m.flaeche <= 0:
            hinweise.append("Fläche fehlt.")
        if m.personen <= 0:
            hinweise.append("Personenzahl fehlt.")

        werte = {
            "Wohnfläche": flaechentage[idx], "Wohneinheiten": float(tage), "Personen": personentage[idx],
            "Verbrauch 1": m.verbrauch[0], "Verbrauch 2": m.verbrauch[1], "Verbrauch 3": m.verbrauch[2],
        }
        quoten = {k: Quote(k, werte[k], nenner[k], (werte[k] / nenner[k]) if nenner[k] > 0 else 0.0)
                  for k in SCHLUESSEL}

        anteile: list[PostenAnteil] = []
        for k in aktiv:
            q = quoten[k.schluessel].quote if k.schluessel in quoten else 0.0
            anteil = r2(k.betrag * q)
            ak = r2(anteil * min(k.arbeitskosten, k.betrag) / k.betrag) if k.arbeitskosten > 0 else 0.0
            anteile.append(PostenAnteil(k.bezeichnung, k.betrag, k.schluessel, anteil, ak))
        kostenanteil = r2(sum(a.anteil for a in anteile))
        ak_summe = r2(sum(a.arbeitskosten for a in anteile))

        monate = ((bis.year - von.year) * 12 + bis.month - von.month + 1) if tage > 0 else 0
        vz = r2(m.vz_ist if m.vz_ist is not None else m.vz_monat * monate)
        saldo = r2(kostenanteil - vz)
        neue_vz = math.ceil(kostenanteil * zeitraum / tage / 12 - 1e-9) if tage > 0 and zeitraum > 0 else 0.0

        ergebnisse.append(MieterErgebnis(
            mieter=m, von=von if tage else None, bis=bis if tage else None, tage=tage,
            flaechentage=flaechentage[idx], personentage=personentage[idx], monate=monate,
            vorauszahlung=vz, quoten=quoten, posten=anteile, kostenanteil=kostenanteil,
            arbeitskosten=ak_summe, saldo=saldo, neue_vorauszahlung=float(neue_vz), hinweise=hinweise))

    # --- Gesamtsicht ------------------------------------------------------------------
    quotensumme = {k: sum(e.quoten[k].quote for e in ergebnisse) for k in SCHLUESSEL}
    for k, v in quotensumme.items():
        if v > 1.0001:
            warn.append(f"Schlüssel '{k}': Summe der Mieteranteile über 100 % ({v * 100:.2f} %).")

    infos = []
    for i, k in enumerate(aktiv):
        verteilt_k = r2(sum(e.posten[i].anteil for e in ergebnisse))
        infos.append(PostenInfo(k.bezeichnung, k.betrag, k.schluessel, k.arbeitskosten, r2(k.betrag - verteilt_k)))
    umlage = r2(sum(k.betrag for k in aktiv))
    verteilt = r2(sum(e.kostenanteil for e in ergebnisse))
    frist = add_months(s.bis, 12)

    return Ergebnis(
        einstellungen=s, zeitraum_tage=zeitraum, mieter=ergebnisse, posten=infos,
        umlage_gesamt=umlage, verteilt=verteilt, vermieteranteil=r2(umlage - verteilt), nenner=nenner,
        quotensumme=quotensumme, warnungen=warn, frist=frist, tage_bis_frist=(frist - heute).days)
