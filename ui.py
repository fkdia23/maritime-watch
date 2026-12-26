"""
Interface Maritime Watch (Streamlit). Elle lit l'API : lance tout avec `python run.py`,
ou séparément `uvicorn api:app --port 8000` puis `streamlit run ui.py`.
"""
import os

import altair as alt
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

API = os.environ.get("MW_API", "http://localhost:8000")
API_PUBLIC = os.environ.get("MW_API_PUBLIC", API)  # adresse de l'API vue par le navigateur (pour la carte)
DIGITRAFFIC = "Source : Fintraffic / digitraffic.fi, licence CC BY 4.0"

BAR_COLOR = "#338ced"  # premier ton de la palette, version thème sombre
st.set_page_config(page_title="Maritime Watch", page_icon="🌊", layout="wide")


@st.cache_data(ttl=60, show_spinner=False)
def get(path: str):
    response = requests.get(API + path, timeout=60)
    response.raise_for_status()
    return response.json()


def fr(x, digits: int = 1) -> str:
    """1234.5 -> « 1 234,5 » (format français)."""
    if x is None or x != x:
        return "—"
    return f"{x:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def digits_for(v: float) -> int:
    return 0 if v == 0 or abs(v) >= 100 else 1 if abs(v) >= 1 else 3


def value_text(fig: dict | None) -> str:
    return "données insuffisantes" if not fig else f"{fr(fig['value'], digits_for(fig['value']))} {fig['unit']}"


def range_text(fig: dict | None) -> str:
    if not fig:
        return ""
    if fig["low"] is None:
        return "" if fig["nature"] == "mesuré" else "incertitude non mesurée"
    if fig["low"] == fig["high"]:
        return ""
    d = digits_for(fig["value"])
    return f"{fr(fig['low'], d)} à {fr(fig['high'], d)}"


def figures_table(figures: dict) -> pd.DataFrame:
    rows = [{"Indicateur": name, "Valeur": value_text(f), "Fourchette": range_text(f),
             "Nature": f["nature"] if f else "",
             "Source": f["source"] if f else "dimensions, année ou heures observées manquantes"}
            for name, f in figures.items()]
    return pd.DataFrame(rows)


# --- En-tête ----------------------------------------------------------------------------------------
st.title("🌊 Maritime Watch")
st.caption("L'empreinte environnementale des navires, de leur construction à leur démantèlement. "
           "Prototype : eaux finlandaises, en direct.")

try:
    status = get("/status")
except requests.RequestException:
    st.error("L'API ne répond pas sur " + API + ". Lance `python run.py` (ou `uvicorn api:app --port 8000`).")
    st.stop()

c = status["collector"]
st.caption(f"{DIGITRAFFIC} · dernière collecte : {(c['last_positions_utc'] or '—')[11:16]} UTC · "
           f"{fr(status['counts']['positions'], 0)} positions en base, {fr(status['counts']['vessels'], 0)} fiches"
           + (f" · ⚠️ {c['last_error']}" if c.get("last_error") else ""))

tab_eco, tab_map, tab_ship, tab_method = st.tabs(["🌱 Bilan éco", "🗺️ Carte en direct", "🚢 Fiche navire",
                                                   "📐 Méthodologie"])

# --- 1. Bilan éco -------------------------------------------------------------------------------------
with tab_eco:
    summary = get("/eco/summary")
    if not summary["n_ships"]:
        st.info(summary["note"])
    else:
        since = (summary.get("collecting_since_utc") or "")[11:16] or "—"
        st.markdown(f"**{summary['n_ships']} navires** vus ces dernières 24 h, "
                    f"**{fr(summary['hours_observed_total'], 0)} heures** de navigation observées "
                    f"(collecte en cours depuis {since} UTC). Les chiffres grandissent au fil de la collecte.")
        cols = st.columns(len(summary["totals"]))
        for col, (name, fig) in zip(cols, summary["totals"].items()):
            col.metric(name, value_text(fig))
            col.caption(" · ".join(x for x in (range_text(fig), fig["nature"] if fig else "") if x))
        if summary["n_without_dimensions"]:
            st.caption(f"{summary['n_without_dimensions']} navires sans dimensions AIS ne sont pas comptés dans "
                       "les estimations (leur puissance ne peut pas être estimée).")

        left, right = st.columns([2, 3])
        with left:
            st.subheader("CO₂ par catégorie")
            by_cat = pd.DataFrame(summary["by_category"])
            chart = (alt.Chart(by_cat).mark_bar(color=BAR_COLOR, cornerRadiusEnd=4, size=14)
                     .encode(x=alt.X("co2_t:Q", title="CO₂ estimé (t)"),
                             y=alt.Y("category_label:N", sort="-x", title=None),
                             tooltip=[alt.Tooltip("category_label:N", title="Catégorie"),
                                      alt.Tooltip("n_ships:Q", title="Navires"),
                                      alt.Tooltip("co2_t:Q", title="CO₂ (t)", format=".1f")]))
            st.altair_chart(chart, use_container_width=True)
        with right:
            st.subheader("Plus gros émetteurs")
            top = pd.DataFrame(summary["top"])
            top["name"] = top["name"].fillna("(sans nom)")
            st.dataframe(
                top.drop(columns="mmsi"), hide_index=True, use_container_width=True,
                column_config={
                    "name": "Navire", "category_label": "Catégorie",
                    "hours_observed": st.column_config.NumberColumn("Heures observées", format="%.1f"),
                    "hours_stop": st.column_config.NumberColumn("dont à l'arrêt (h)", format="%.1f"),
                    "distance_nm": st.column_config.NumberColumn("Distance (milles)", format="%.0f"),
                    "fuel_t": st.column_config.NumberColumn("Carburant (t)", format="%.2f"),
                    "co2_t": st.column_config.NumberColumn("CO₂ (t)", format="%.2f"),
                    "sox_kg": st.column_config.NumberColumn("SOx (kg)", format="%.1f"),
                    "co2_kg_per_nm": st.column_config.NumberColumn("kg CO₂ par mille", format="%.0f"),
                })
            st.caption("Estimations à partir de la vitesse mesurée et d'un profil type par catégorie. "
                       f"{summary['precision']} [Voir la validation]({API_PUBLIC}/validation).")

# --- 2. Carte en direct ---------------------------------------------------------------------------------
with tab_map:
    # La carte est une page web servie par l'API (déplacement fluide, clic sur un navire, panneau de détails).
    # Elle s'ouvre aussi seule, en plein écran : {API_PUBLIC}/carte
    components.iframe(f"{API_PUBLIC}/carte", height=880)
    st.caption(f"[Ouvrir la carte en plein écran]({API_PUBLIC}/carte) · {DIGITRAFFIC}. Navires de pêche filtrés à "
               "la source ; militaires exclus ; plaisance affichée sans nom. Fond de carte © OpenStreetMap, © CARTO.")
    with st.expander("Voir la liste des navires (tableau)"):
        live = pd.DataFrame(get("/ships/live")["ships"])
        if live.empty:
            st.info("Pas encore de positions : le collecteur remplit la base minute après minute.")
        else:
            live["name"] = live["name"].fillna("(nom masqué ou inconnu)")
            st.dataframe(live[["name", "category_label", "phase", "sog_kn", "co2_now_t_per_h", "build_year", "flag",
                               "last_ts_utc"]],
                         hide_index=True, use_container_width=True,
                         column_config={
                             "name": "Navire", "category_label": "Catégorie", "phase": "Phase",
                             "sog_kn": st.column_config.NumberColumn("Vitesse (nœuds)", format="%.1f"),
                             "co2_now_t_per_h": st.column_config.NumberColumn("CO₂ maintenant (t/h)", format="%.2f"),
                             "build_year": st.column_config.NumberColumn("Mise en service", format="%d"),
                             "flag": "Pavillon (déclaré)", "last_ts_utc": "Dernier signal (UTC)"})

    with st.expander("Zones stratégiques : trafic quotidien (tableau)"):
        zones = pd.DataFrame(get("/zones"))
        st.dataframe(zones[["name", "kind", "last_day", "last_total", "avg_7d", "change_pct"]], hide_index=True,
                     use_container_width=True,
                     column_config={
                         "name": "Zone", "kind": "Type", "last_day": "Dernier jour connu",
                         "last_total": st.column_config.NumberColumn("Navires ce jour-là", format="%d"),
                         "avg_7d": st.column_config.NumberColumn("Moyenne 7 jours (par jour)", format="%.0f"),
                         "change_pct": st.column_config.NumberColumn("Sur un an (%)", format="%+.0f")})
        st.caption("Source : IMF PortWatch. Navires de commerce comptés chaque jour, avec quelques jours de "
                   "décalage : ce n'est pas du temps réel. Les Dardanelles ne sont pas suivies (le Bosphore sert "
                   "d'indicateur) ; pour Macao, ce sont des escales.")

# --- 3. Fiche navire -------------------------------------------------------------------------------------
with tab_ship:
    index = pd.DataFrame(get("/ships"))
    if index.empty:
        st.info("Pas encore de fiches de navires.")
    else:
        def label(row) -> str:
            name = row["name"] if isinstance(row["name"], str) else "(nom masqué ou inconnu)"
            year = f", {int(row['build_year'])}" if row["build_year"] == row["build_year"] and row["build_year"] else ""
            return f"{name}{year}" + ("" if row["seen_24h"] else " · signal absent depuis 24 h")
        options = dict(zip(index["mmsi"], index.apply(label, axis=1)))
        summary = get("/eco/summary")
        # Par défaut : le plus gros émetteur dont l'année de construction est connue (fiche la plus complète)
        known_year = set(index.loc[index["build_year"].notna(), "mmsi"])
        top = [s["mmsi"] for s in summary.get("top", [])]
        default = next((m for m in top if m in known_year), top[0] if top else index["mmsi"].iloc[0])
        mmsi = st.selectbox("Navire (tape un nom pour chercher)", list(options), format_func=options.get,
                            index=list(options).index(default) if default in options else 0)
        card = get(f"/ships/{mmsi}/eco")

        head, score = st.columns([3, 2])
        with head:
            st.subheader(card["name"] or "(nom masqué ou inconnu)")
            dims = card["dimensions"]
            facts = [card["category_label"], f"MMSI {card['mmsi']}"]
            if card.get("imo"):
                facts.append(f"IMO {int(card['imo'])}")
            if dims["length_m"]:
                facts.append(f"{fr(dims['length_m'], 0)} m × {fr(dims['width_m'], 0)} m")
            st.write(" · ".join(facts))
            if card.get("wikidata"):
                st.markdown(f"[Fiche Wikidata {card['wikidata']}](https://www.wikidata.org/wiki/{card['wikidata']})")
            pos = card.get("position")
            if pos:
                speed = "vitesse inconnue" if pos["sog_kn"] is None else f"{fr(pos['sog_kn'], 1)} nœuds"
                st.write(f"En ce moment : {pos['phase']}, {speed} (position de {pos['last_ts_utc'][11:16]} UTC).")
            if not card["estimable"]:
                st.warning("Dimensions AIS manquantes : puissance et poids lège non estimables.")
        with score:
            st.metric("Score éco (indicatif)", f"{card['score']} / 100" if card["score"] is not None
                      else "données insuffisantes")
            for name, s in card["scores"].items():
                st.markdown(f"**{name}** : {s['score']} / 100" if s else f"**{name}** : non disponible")
                if s:
                    st.caption(" ; ".join(s["details"]))

        st.markdown("#### Cycle de vie")
        frise = st.columns(5)
        for col, stage in zip(frise, card["stages"]):
            with col.container(border=True):
                st.markdown(f"**{stage['stage']}**")
                st.caption(stage["status"])
        for stage in card["stages"]:
            st.markdown(f"##### {stage['stage']} · {stage['status']}")
            for k, v in stage["facts"].items():
                st.write(f"{k} : {v}")
            if stage["figures"]:
                st.dataframe(figures_table(stage["figures"]), hide_index=True, use_container_width=True)
            if stage["stage"] == "En service":
                st.caption(f"{card['precision']['text']} [Voir la validation]({API_PUBLIC}/validation).")
            if stage.get("toxics"):
                tox = pd.DataFrame(stage["toxics"])
                tox["max_quantity"] = tox["max_quantity"].map(lambda f: "au plus " + value_text(f) if f else "non quantifié")
                tox["presence"] = tox["presence"].fillna("inconnue (année de construction manquante)")
                st.dataframe(tox.rename(columns={"substance": "Substance", "presence": "Présence (corrélée)",
                                                 "max_quantity": "Quantité", "note": "Note", "source": "Source"}),
                             hide_index=True, use_container_width=True)

# --- 4. Méthodologie --------------------------------------------------------------------------------------
with tab_method:
    refs = get("/references")
    st.markdown("**Règles**\n" + "\n".join(f"- {r}" for r in refs["rules"]))
    st.markdown("**Nature d'un chiffre** : *mesuré* (AIS), *déclaré* (publié par une source), "
                "*estimé* (modèle et coefficients), *corrélé* (tendance, pas une mesure sur ce navire).")
    coefficients = pd.DataFrame(refs["coefficients"]).rename(columns={"element": "Élément", "valeur": "Valeur",
                                                                       "source": "Source"})
    st.dataframe(coefficients, hide_index=True, use_container_width=True,
                 height=35 * (len(coefficients) + 1) + 3)  # toutes les lignes, sans défilement
    st.markdown("**Sources**\n" + "\n".join(f"- {s}" for s in refs["sources"].values()))
