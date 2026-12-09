"""Nebenkostenabrechnung – Streamlit-App (Ablauf angelehnt an einen geführten Assistenten).

Start lokal:  streamlit run app.py
"""
from __future__ import annotations

import json
from datetime import date

import pandas as pd
import streamlit as st

from core.beispiel import beispiel_projekt, leeres_projekt
from core.calc import berechne
from core.excel import export_excel
from core.fmt import datum, eur, prozent, zahl
from core.models import SCHLUESSEL, Einstellungen, Kostenposten, Mieter, Projekt
from core.pdf import alle_pdfs_zip, dateiname, mieter_pdf
from core.texte import anschreiben

st.set_page_config(page_title="Nebenkostenabrechnung", page_icon="🏠", layout="wide")

MIETER_COLS = ["Mieter", "Einheit", "Fläche (m²)", "Einzug", "Auszug", "Personen",
               "Vorauszahlung / Monat (€)", "Vorauszahlungen Ist (€)", "Verbrauch 1", "Verbrauch 2", "Verbrauch 3"]
KOSTEN_COLS = ["Kostenposten", "Gesamtbetrag (€)", "Verteilerschlüssel", "Umlagefähig", "davon Arbeitskosten § 35a (€)"]


# ------------------------------------------------------------------ Zustand <-> Projekt
def _mieter_df(mieter: list[Mieter]) -> pd.DataFrame:
    rows = [[m.name, m.einheit, m.flaeche, pd.Timestamp(m.einzug) if m.einzug else pd.NaT,
             pd.Timestamp(m.auszug) if m.auszug else pd.NaT, m.personen, m.vz_monat,
             m.vz_ist if m.vz_ist is not None else float("nan"), *m.verbrauch] for m in mieter]
    df = pd.DataFrame(rows, columns=MIETER_COLS)
    df["Einzug"] = pd.to_datetime(df["Einzug"]); df["Auszug"] = pd.to_datetime(df["Auszug"])
    for c in ["Fläche (m²)", "Vorauszahlung / Monat (€)", "Vorauszahlungen Ist (€)", "Verbrauch 1", "Verbrauch 2", "Verbrauch 3"]:
        df[c] = df[c].astype("float64")
    df["Personen"] = df["Personen"].astype("int64")
    for c in ["Mieter", "Einheit"]:
        df[c] = df[c].astype("object")
    return df


def _kosten_df(kosten: list[Kostenposten]) -> pd.DataFrame:
    rows = [[k.bezeichnung, k.betrag, k.schluessel or None, k.umlagefaehig, k.arbeitskosten] for k in kosten]
    df = pd.DataFrame(rows, columns=KOSTEN_COLS)
    df["Gesamtbetrag (€)"] = df["Gesamtbetrag (€)"].astype("float64")
    df["davon Arbeitskosten § 35a (€)"] = df["davon Arbeitskosten § 35a (€)"].astype("float64")
    df["Umlagefähig"] = df["Umlagefähig"].astype("bool")
    for c in ["Kostenposten", "Verteilerschlüssel"]:
        df[c] = df[c].astype("object")
    return df


def set_project(p: Projekt, beispiel: bool = False) -> None:
    s = p.einstellungen
    st.session_state.update({
        "s_immobilie": s.immobilie, "s_anschrift": s.anschrift, "s_von": s.von, "s_bis": s.bis,
        "s_flaeche": float(s.gesamtflaeche), "s_einheiten": int(s.einheiten), "s_vermieter": s.vermieter,
        "s_vanschrift": s.vermieter_anschrift, "s_datum": s.abrechnungsdatum, "s_zahlung": s.zahlungsinfo,
        "s_zn0": s.zaehler_namen[0], "s_zn1": s.zaehler_namen[1], "s_zn2": s.zaehler_namen[2],
        "s_gv0": float(s.gesamtverbrauch[0]), "s_gv1": float(s.gesamtverbrauch[1]), "s_gv2": float(s.gesamtverbrauch[2]),
        "mieter_base": _mieter_df(p.mieter), "kosten_base": _kosten_df(p.kosten),
        "ver": st.session_state.get("ver", 0) + 1, "ist_beispiel": beispiel,
    })
    st.session_state.pop("zip_bytes", None); st.session_state.pop("xlsx_bytes", None)


def _cb_beispiel(): set_project(beispiel_projekt(), True)
def _cb_leer(): set_project(leeres_projekt())


def _cb_upload():
    f = st.session_state.get("upload")
    if f is None:
        return
    try:
        set_project(Projekt.from_dict(json.loads(f.getvalue().decode("utf-8"))))
        st.session_state["load_msg"] = ("success", "Projekt geladen.")
    except Exception as e:  # noqa: BLE001
        st.session_state["load_msg"] = ("error", f"Datei konnte nicht gelesen werden: {e}")


def _isnull(v) -> bool:
    return v is None or (not isinstance(v, str) and pd.isna(v))


def _num(v, default=0.0) -> float:
    return default if _isnull(v) else float(v)


def _date(v):
    return None if _isnull(v) else pd.Timestamp(v).date()


def projekt_aus_ui(mdf: pd.DataFrame, kdf: pd.DataFrame) -> Projekt:
    s = Einstellungen(
        immobilie=st.session_state.s_immobilie, anschrift=st.session_state.s_anschrift,
        von=st.session_state.s_von, bis=st.session_state.s_bis, gesamtflaeche=st.session_state.s_flaeche,
        einheiten=st.session_state.s_einheiten, vermieter=st.session_state.s_vermieter,
        vermieter_anschrift=st.session_state.s_vanschrift, abrechnungsdatum=st.session_state.s_datum,
        zahlungsinfo=st.session_state.s_zahlung,
        zaehler_namen=[st.session_state.s_zn0, st.session_state.s_zn1, st.session_state.s_zn2],
        gesamtverbrauch=[st.session_state.s_gv0, st.session_state.s_gv1, st.session_state.s_gv2])
    mieter = []
    for _, r in mdf.iterrows():
        name = "" if _isnull(r["Mieter"]) else str(r["Mieter"]).strip()
        if not name:
            continue
        vz_ist = None if _isnull(r["Vorauszahlungen Ist (€)"]) else float(r["Vorauszahlungen Ist (€)"])
        mieter.append(Mieter(
            name=name, einheit="" if _isnull(r["Einheit"]) else str(r["Einheit"]).strip(),
            flaeche=_num(r["Fläche (m²)"]), einzug=_date(r["Einzug"]), auszug=_date(r["Auszug"]),
            personen=int(_num(r["Personen"])), vz_monat=_num(r["Vorauszahlung / Monat (€)"]), vz_ist=vz_ist,
            verbrauch=[_num(r["Verbrauch 1"]), _num(r["Verbrauch 2"]), _num(r["Verbrauch 3"])]))
    kosten = []
    for _, r in kdf.iterrows():
        name = "" if _isnull(r["Kostenposten"]) else str(r["Kostenposten"]).strip()
        if not name:
            continue
        kosten.append(Kostenposten(
            bezeichnung=name, betrag=_num(r["Gesamtbetrag (€)"]),
            schluessel="" if _isnull(r["Verteilerschlüssel"]) else str(r["Verteilerschlüssel"]),
            umlagefaehig=bool(r["Umlagefähig"]) if not _isnull(r["Umlagefähig"]) else True,
            arbeitskosten=_num(r["davon Arbeitskosten § 35a (€)"])))
    return Projekt(s, mieter, kosten)


if "ver" not in st.session_state:
    set_project(beispiel_projekt(), True)
ver = st.session_state["ver"]

# ------------------------------------------------------------------ Kopf
st.title("🏠 Nebenkostenabrechnung")
if st.session_state.get("ist_beispiel"):
    st.info("Es sind **Beispieldaten** geladen. Überschreibe sie oder starte in der Seitenleiste ein leeres Projekt.")
if (msg := st.session_state.pop("load_msg", None)):
    (st.success if msg[0] == "success" else st.error)(msg[1])

tabs = st.tabs(["1 · Stammdaten", "2 · Mieter", "3 · Kosten", "4 · Ergebnis", "5 · Einzelabrechnung", "6 · Export"])

# ------------------------------------------------------------------ 1 Stammdaten
with tabs[0]:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Immobilie & Zeitraum")
        st.text_input("Immobilie (Bezeichnung)", key="s_immobilie")
        st.text_input("Anschrift der Immobilie", key="s_anschrift")
        d1, d2 = st.columns(2)
        d1.date_input("Abrechnungszeitraum von", key="s_von", format="DD.MM.YYYY")
        d2.date_input("Abrechnungszeitraum bis", key="s_bis", format="DD.MM.YYYY")
        n1, n2 = st.columns(2)
        n1.number_input("Gesamtwohnfläche Haus (m²)", min_value=0.0, step=1.0, format="%.2f", key="s_flaeche",
                        help="Alle Einheiten, auch bei Leerstand.")
        n2.number_input("Anzahl Wohneinheiten Haus", min_value=0, step=1, key="s_einheiten")
    with c2:
        st.subheader("Vermieter & Brief")
        st.text_input("Vermieter (Name)", key="s_vermieter")
        st.text_input("Anschrift Vermieter", key="s_vanschrift")
        st.date_input("Datum der Abrechnung", key="s_datum", format="DD.MM.YYYY")
        st.text_area("Zahlungsinformationen (Text im Brief)", key="s_zahlung", height=100)
    st.subheader("Zähler (für die Schlüssel „Verbrauch 1–3“)")
    z = st.columns(3)
    for i in range(3):
        z[i].text_input(f"Bezeichnung Verbrauch {i + 1}", key=f"s_zn{i}")
        z[i].number_input(f"Gesamtverbrauch Haus {i + 1} (Hauszähler, 0 = Summe der Mieter)", min_value=0.0,
                          step=1.0, format="%.2f", key=f"s_gv{i}")

# ------------------------------------------------------------------ 2 Mieter
with tabs[1]:
    st.caption("Eine Zeile je Vermietung. Einzug/Auszug leer = ganzer Abrechnungszeitraum. "
               "Neue Zeilen unten in der Tabelle hinzufügen, Zeilen links markieren und löschen.")
    mieter_warn = st.container()
    mdf = st.data_editor(
        st.session_state["mieter_base"], key=f"mieter_{ver}", num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "Mieter": st.column_config.TextColumn(required=False),
            "Fläche (m²)": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
            "Einzug": st.column_config.DateColumn(format="DD.MM.YYYY"),
            "Auszug": st.column_config.DateColumn(format="DD.MM.YYYY"),
            "Personen": st.column_config.NumberColumn(min_value=0, step=1, format="%d", default=0),
            "Vorauszahlung / Monat (€)": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
            "Vorauszahlungen Ist (€)": st.column_config.NumberColumn(
                min_value=0.0, format="%.2f", help="Optional: tatsächlich gezahlte Summe. Leer = monatlicher Betrag × Monate."),
            "Verbrauch 1": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
            "Verbrauch 2": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
            "Verbrauch 3": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
        })

# ------------------------------------------------------------------ 3 Kosten
with tabs[2]:
    st.caption("Umlagefähige Ausgaben je Posten mit Verteilerschlüssel. 'Umlagefähig' abwählen nimmt einen Posten aus der Umlage.")
    kosten_warn = st.container()
    kdf = st.data_editor(
        st.session_state["kosten_base"], key=f"kosten_{ver}", num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "Gesamtbetrag (€)": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
            "Verteilerschlüssel": st.column_config.SelectboxColumn(options=SCHLUESSEL),
            "Umlagefähig": st.column_config.CheckboxColumn(default=True),
            "davon Arbeitskosten § 35a (€)": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
        })

# ------------------------------------------------------------------ Berechnung
projekt = projekt_aus_ui(mdf, kdf)
erg = berechne(projekt)
s = projekt.einstellungen

with mieter_warn:
    for me in erg.mieter:
        for h in me.hinweise:
            st.warning(f"{me.mieter.name}: {h}")
    for w in erg.warnungen:
        if "Mietzeiten" in w:
            st.warning(w)
with kosten_warn:
    for w in erg.warnungen:
        if "Kostenposten" in w or "Schlüssel" in w or "Verbrauch" in w or "Wohn" in w or "Personentage" in w:
            st.warning(w)

# ------------------------------------------------------------------ 4 Ergebnis
with tabs[3]:
    if not erg.mieter or not erg.posten:
        st.info("Bitte zuerst Mieter und Kostenposten erfassen.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Umlagefähige Kosten", eur(erg.umlage_gesamt))
        m2.metric("Auf Mieter verteilt", eur(erg.verteilt))
        m3.metric("Anteil Vermieter (Leerstand)", eur(erg.vermieteranteil))
        m4.metric("Frist Zugang beim Mieter", datum(erg.frist),
                  delta=f"{erg.tage_bis_frist} Tage" if erg.tage_bis_frist >= 0 else "überschritten",
                  delta_color="normal" if erg.tage_bis_frist > 30 else "inverse")
        for w in erg.warnungen:
            st.warning(w)
        uebersicht = pd.DataFrame([{
            "Mieter": me.mieter.name, "Einheit": me.mieter.einheit, "Von": datum(me.von), "Bis": datum(me.bis),
            "Tage": me.tage, "Kostenanteil": eur(me.kostenanteil), "Vorauszahlungen": eur(me.vorauszahlung),
            "Ergebnis": eur(abs(me.saldo)), "Art": me.art} for me in erg.mieter])
        st.subheader("Guthaben und Nachzahlungen")
        st.dataframe(uebersicht.style.apply(
            lambda col: ["color:#C00000;font-weight:bold" if v == "Nachzahlung" else
                         "color:#00803C;font-weight:bold" if v == "Guthaben" else "" for v in col], subset=["Art"]),
            hide_index=True, width="stretch")
        with st.expander("Verteilung der Kosten (Posten × Mieter)"):
            vt = pd.DataFrame(
                [[p.bezeichnung, p.schluessel, eur(p.betrag)] + [eur(me.posten[i].anteil) for me in erg.mieter] +
                 [eur(p.vermieteranteil)] for i, p in enumerate(erg.posten)],
                columns=["Kostenposten", "Schlüssel", "Betrag"] + [me.mieter.name for me in erg.mieter] + ["Vermieter"])
            st.dataframe(vt, hide_index=True, width="stretch")
        with st.expander("Schlüssel-Anteile und Nenner"):
            sk = pd.DataFrame(
                [[k, zahl(erg.nenner[k]), *[prozent(me.quoten[k].quote) for me in erg.mieter],
                  prozent(max(0.0, 1 - erg.quotensumme[k]))] for k in SCHLUESSEL],
                columns=["Schlüssel", "Nenner"] + [me.mieter.name for me in erg.mieter] + ["Vermieter"])
            st.dataframe(sk, hide_index=True, width="stretch")
            st.caption("Nenner: Wohnfläche = Gesamtfläche × Tage; Wohneinheiten = Einheiten × Tage; "
                       "Personen = Summe aller Personentage; Verbrauch = Gesamtverbrauch (Hauszähler oder Summe der Mieter).")
        with st.expander("Nachweis: Tage, Flächentage, Personentage"):
            nw = pd.DataFrame([{"Mieter": me.mieter.name, "Von": datum(me.von), "Bis": datum(me.bis), "Tage": me.tage,
                                "Flächentage": zahl(me.flaechentage), "Personentage": zahl(me.personentage, 0),
                                "Monate": me.monate} for me in erg.mieter])
            st.dataframe(nw, hide_index=True, width="stretch")

# ------------------------------------------------------------------ 5 Einzelabrechnung
with tabs[4]:
    aktiv = [me for me in erg.mieter if me.tage > 0]
    if not aktiv or not erg.posten:
        st.info("Bitte zuerst Mieter und Kostenposten erfassen.")
    else:
        sel = st.selectbox("Mieter auswählen", [me.mieter.name for me in aktiv])
        me = next(x for x in aktiv if x.mieter.name == sel)
        c1, c2, c3 = st.columns(3)
        c1.metric("Ihr Kostenanteil", eur(me.kostenanteil))
        c2.metric("Vorauszahlungen", eur(me.vorauszahlung))
        c3.metric(me.art if me.art != "ausgeglichen" else "Ergebnis", eur(abs(me.saldo)))
        st.caption(f"{me.mieter.einheit} · {datum(me.von)} – {datum(me.bis)} · {me.tage} Tage · "
                   f"{zahl(me.mieter.flaeche)} m² · {me.mieter.personen} Personen")
        tb = pd.DataFrame([{"Kostenart": a.bezeichnung, "Gesamtkosten Haus": eur(a.betrag), "Schlüssel": a.schluessel,
                            "Ihr Anteil": eur(a.anteil)} for a in me.posten])
        st.dataframe(tb, hide_index=True, width="stretch")
        if me.arbeitskosten > 0:
            st.caption(f"Darin enthaltene Arbeitskosten nach § 35a EStG: {eur(me.arbeitskosten)}")
        if me.saldo > 0.004:
            st.caption(f"Vorschlag neue Vorauszahlung (Jahreskosten ÷ 12, aufgerundet): {eur(me.neue_vorauszahlung)} "
                       f"(aktuell {eur(me.mieter.vz_monat)}). Eine Anpassung ist nur nach Vertrag/Gesetz möglich.")
        with st.expander("Anschreiben (Textvorschlag)", expanded=True):
            st.markdown("\n\n".join(anschreiben(erg, me)))
        st.download_button("📄 PDF für diesen Mieter herunterladen", mieter_pdf(erg, me), file_name=dateiname(me, erg),
                           mime="application/pdf", type="primary")

# ------------------------------------------------------------------ 6 Export
with tabs[5]:
    ok = bool(erg.mieter and erg.posten)
    if not ok:
        st.info("Bitte zuerst Mieter und Kostenposten erfassen.")
    else:
        st.subheader("Alle Abrechnungen")
        e1, e2 = st.columns(2)
        with e1:
            if st.button("PDFs aller Mieter erzeugen (ZIP)"):
                st.session_state["zip_bytes"] = alle_pdfs_zip(erg)
            if "zip_bytes" in st.session_state:
                st.download_button("⬇️ ZIP mit allen PDFs", st.session_state["zip_bytes"],
                                   file_name=f"Abrechnungen_{s.bis.year}.zip", mime="application/zip")
                st.caption("Hinweis: Die ZIP-Datei zeigt den Stand beim Erzeugen. Nach Änderungen neu erzeugen.")
        with e2:
            if st.button("Excel-Nachweis erzeugen"):
                st.session_state["xlsx_bytes"] = export_excel(erg)
            if "xlsx_bytes" in st.session_state:
                st.download_button("⬇️ Excel (Übersicht, Verteilung, Nachweis)", st.session_state["xlsx_bytes"],
                                   file_name=f"Nebenkosten_{s.bis.year}.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.divider()
    st.subheader("Projekt sichern")
    st.caption("Die App speichert nichts auf dem Server. Sichere dein Projekt als Datei und lade es später wieder.")
    st.download_button("💾 Projekt als JSON speichern", json.dumps(projekt.to_dict(), ensure_ascii=False, indent=2),
                       file_name=f"nebenkosten_{s.bis.year}.json", mime="application/json")

# ------------------------------------------------------------------ Seitenleiste
with st.sidebar:
    st.header("Projekt")
    st.button("Beispieldaten laden", on_click=_cb_beispiel, width="stretch")
    st.button("Neues leeres Projekt", on_click=_cb_leer, width="stretch")
    st.file_uploader("Projekt laden (JSON)", type="json", key="upload", on_change=_cb_upload)
    st.divider()
    st.caption("Personenbezogene Daten (Mieter) werden nur in deiner Sitzung verarbeitet und nicht gespeichert. "
               "Sichere dein Projekt über 'Export'.")
    if erg.tage_bis_frist < 0:
        st.error(f"Frist {datum(erg.frist)} überschritten!")
    elif erg.tage_bis_frist <= 30:
        st.warning(f"Frist {datum(erg.frist)}: noch {erg.tage_bis_frist} Tage")
    else:
        st.caption(f"Frist Zugang beim Mieter: {datum(erg.frist)}")
