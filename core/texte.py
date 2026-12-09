"""Textbausteine für das Anschreiben (wird in App und PDF verwendet)."""
from __future__ import annotations

from .calc import Ergebnis, MieterErgebnis
from .fmt import datum, eur


def anschreiben(erg: Ergebnis, me: MieterErgebnis) -> list[str]:
    s = erg.einstellungen
    if me.saldo > 0.004:
        ergebnis = f"Die Abrechnung ergibt eine Nachzahlung in Höhe von {eur(me.saldo)}."
    elif me.saldo < -0.004:
        ergebnis = f"Die Abrechnung ergibt ein Guthaben in Höhe von {eur(-me.saldo)} zu Ihren Gunsten."
    else:
        ergebnis = "Die Abrechnung ist ausgeglichen."
    return [
        f"Sehr geehrte/r {me.mieter.name},",
        f"anbei erhalten Sie die Betriebskostenabrechnung für {s.immobilie} "
        f"für den Zeitraum {datum(me.von)} bis {datum(me.bis)}.",
        (ergebnis + " " + s.zahlungsinfo).strip(),
        "Die zugrunde liegenden Belege können nach Terminabsprache eingesehen werden.",
        "Mit freundlichen Grüßen",
        s.vermieter,
    ]
