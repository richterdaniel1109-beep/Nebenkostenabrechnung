# Nebenkostenabrechnung (Python + Streamlit)

Geführte Betriebskostenabrechnung für Vermieter, angelehnt an den Ablauf von nahaus.de:

1. **Stammdaten** – Immobilie, Zeitraum, Gesamtfläche, Einheiten, Vermieter
2. **Mieter** – tagesgenau (Ein-/Auszug), Personen, Vorauszahlungen, Verbrauch
3. **Kosten** – Posten mit Verteilerschlüssel (Wohnfläche, Wohneinheiten, Personen, Verbrauch 1–3), § 35a-Arbeitskosten
4. **Ergebnis** – Guthaben/Nachzahlung, Verteilung, Schlüssel-Anteile, Nachweis, Kontrollen und Frist
5. **Einzelabrechnung** – Vorschau, Anschreiben, PDF je Mieter
6. **Export** – ZIP mit allen PDFs, Excel-Nachweis, Projekt als JSON sichern/laden

Leerstand und nicht verteilte Anteile trägt der Vermieter. Beträge werden je Posten und Mieter auf Cent gerundet.

## Lokal starten

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Tests: `pip install pytest` und `python -m pytest`

## Online stellen (Streamlit Community Cloud)

1. Ordner in ein **privates** GitHub-Repository hochladen (`.gitignore` verhindert, dass JSON/PDF/Excel mit Mieterdaten eingecheckt werden).
2. Auf share.streamlit.io anmelden → **Create app** → Repository wählen, Hauptdatei `app.py`.
3. Unter **Share** die App auf nicht öffentlich stellen (nur eingeladene E-Mail-Adressen).

Die App speichert nichts auf dem Server. Projekt über *Export → Projekt als JSON speichern* sichern und später über die Seitenleiste laden.

## Datenschutz

Mieterdaten sind personenbezogene Daten (DSGVO). Am sichersten ist der lokale Betrieb. Bei Online-Betrieb die App nicht öffentlich schalten.

## Grenzen

Heizkosten werden nicht nach Heizkostenverordnung gerechnet (Abrechnung des Messdienstes beilegen oder Verbrauchsschlüssel nutzen). Keine CO₂-Kostenaufteilung. Frist = 12 Monate nach Ende des Zeitraums. Keine Rechtsberatung.

## Aufbau

```
app.py            Streamlit-Oberfläche
core/models.py    Datenmodell (JSON-fähig)
core/calc.py      Rechenkern
core/pdf.py       PDF je Mieter / ZIP
core/excel.py     Excel-Export
core/texte.py     Anschreiben-Text
tests/            pytest-Tests (Rechenkern, Export, App-Start)
```
