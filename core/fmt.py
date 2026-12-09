"""Deutsche Formatierung für Zahlen, Beträge und Daten."""
from __future__ import annotations

from datetime import date
from typing import Optional


def zahl(x: float, dec: int = 2) -> str:
    x = 0.0 if abs(x) < 0.5 * 10 ** (-dec) else x
    s = f"{x:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def eur(x: float) -> str:
    return f"{zahl(x, 2)} €"


def datum(d: Optional[date]) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


def prozent(q: float) -> str:
    return f"{zahl(q * 100, 2)} %"
