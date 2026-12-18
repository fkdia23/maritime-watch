"""
Zones stratégiques : trafic quotidien des navires de commerce, d'après IMF PortWatch.

Ce n'est PAS du temps réel. Chaque jour, PortWatch compte, à partir des signaux AIS (dont satellite), les navires
de commerce (porte-conteneurs, vraquiers, cargos, rouliers, pétroliers) qui traversent un détroit, ou qui font
escale dans un port. Les données arrivent avec quelques jours de décalage.

Il n'existe pas de flux AIS gratuit, navire par navire et en direct, pour ces zones : il faudrait un fournisseur
d'AIS satellite payant.
"""
from datetime import date, timedelta

import pandas as pd
import requests

from maritime_watch.sources import APP_NAME

PORTWATCH = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services"
HEADERS = {"User-Agent": f"{APP_NAME} (student project)"}
DAYS_KEPT = 400   # un peu plus d'un an : pour comparer avec la même période l'année précédente
MIN_FOR_CHANGE = 5  # moins de 5 navires par jour un an plus tôt : un pourcentage ne voudrait rien dire
TYPES = {"container": "Porte-conteneurs", "dry_bulk": "Vraquiers", "general_cargo": "Cargos",
         "roro": "Rouliers (ro-ro)", "tanker": "Pétroliers et chimiquiers"}

# Coordonnées : base des détroits et des ports de PortWatch
ZONES = [
    {"id": "ormuz", "portwatch": "chokepoint6", "kind": "détroit", "group": "influence",
     "name": "Détroit d'Ormuz", "lat": 26.297, "lon": 56.860, "zoom": 6.6},
    {"id": "malacca", "portwatch": "chokepoint5", "kind": "détroit", "group": "influence",
     "name": "Détroit de Malacca", "lat": 1.517, "lon": 102.665, "zoom": 6.2},
    {"id": "suez", "portwatch": "chokepoint1", "kind": "détroit", "group": "influence",
     "name": "Canal de Suez", "lat": 30.593, "lon": 32.437, "zoom": 7},
    {"id": "bab-el-mandeb", "portwatch": "chokepoint4", "kind": "détroit", "group": "influence",
     "name": "Détroit de Bab-el-Mandeb", "lat": 12.789, "lon": 43.350, "zoom": 7},
    {"id": "bosphore", "portwatch": "chokepoint3", "kind": "détroit", "group": "influence",
     "name": "Bosphore (détroits turcs)", "lat": 41.169, "lon": 29.092, "zoom": 8,
     "note": "PortWatch ne suit pas les Dardanelles : le Bosphore sert d'indicateur pour les détroits turcs."},
    {"id": "macao", "portwatch": "port674", "kind": "port", "group": "influence",
     "name": "Macao (port)", "lat": 22.155, "lon": 113.558, "zoom": 9.5,
     "note": "Pour un port, PortWatch compte les escales, pas les passages, et seulement les navires de commerce : "
             "les ferries de passagers ne sont pas comptés."},
    {"id": "pas-de-calais", "portwatch": "chokepoint9", "kind": "détroit", "group": "europe",
     "name": "Pas-de-Calais (Manche)", "lat": 51.030, "lon": 1.506, "zoom": 8},
    {"id": "gibraltar", "portwatch": "chokepoint8", "kind": "détroit", "group": "europe",
     "name": "Détroit de Gibraltar", "lat": 35.942, "lon": -5.755, "zoom": 8},
    {"id": "oresund", "portwatch": "chokepoint10", "kind": "détroit", "group": "europe",
     "name": "Øresund (Danemark – Suède)", "lat": 55.508, "lon": 12.851, "zoom": 8},
]
BY_ID = {z["id"]: z for z in ZONES}

# Les détroits et les ports n'ont pas les mêmes noms de colonnes
FIELDS = {
    "détroit": {"service": "Daily_Chokepoints_Data", "total": "n_total", "type": "n_{}", "capacity": "capacity"},
    "port": {"service": "Daily_Ports_Data", "total": "portcalls", "type": "portcalls_{}", "capacity": None},
}


def query(zone: dict, since: date) -> tuple[str, dict]:
    f = FIELDS[zone["kind"]]
    fields = ["date", f["total"], *(f["type"].format(t) for t in TYPES)] + ([f["capacity"]] if f["capacity"] else [])
    url = f"{PORTWATCH}/{f['service']}/FeatureServer/0/query"
    params = {"where": f"portid = '{zone['portwatch']}' AND date >= DATE '{since:%Y-%m-%d}'",
              "outFields": ",".join(fields), "orderByFields": "date", "resultRecordCount": 1000, "f": "json"}
    return url, params


def parse_daily(payload: dict, zone: dict) -> list[dict]:
    """Réponse ArcGIS -> une ligne par jour, avec des noms de colonnes communs aux détroits et aux ports."""
    if "error" in payload:
        raise ValueError(f"PortWatch : {payload['error'].get('message')}")
    f = FIELDS[zone["kind"]]
    rows = []
    for feature in payload.get("features", []):
        a = feature["attributes"]
        row = {"zone_id": zone["id"], "day": str(a["date"])[:10], "n_total": a.get(f["total"]),
               "capacity_t": a.get(f["capacity"]) if f["capacity"] else None}
        row.update({f"n_{t}": a.get(f["type"].format(t)) for t in TYPES})
        rows.append(row)
    return rows


def fetch_daily(zone: dict, since: date) -> list[dict]:
    url, params = query(zone, since)
    response = requests.get(url, params=params, headers=HEADERS, timeout=60)
    response.raise_for_status()
    return parse_daily(response.json(), zone)


def summary(days: pd.DataFrame) -> dict | None:
    """Chiffres d'une zone : dernier jour, moyennes, évolution sur un an, part des pétroliers, et pour le graphique
    la moyenne par jour de chaque semaine sur tout l'historique (les ruptures se voient mieux que jour par jour)."""
    if days.empty:
        return None
    days = days.assign(day=pd.to_datetime(days["day"])).sort_values("day")
    last = days.iloc[-1]
    end = last["day"]

    def window(start_days_ago: int, end_days_ago: int) -> pd.DataFrame:
        return days[(days["day"] > end - timedelta(days=start_days_ago)) & (days["day"] <= end - timedelta(days=end_days_ago))]

    last7, last30 = window(7, 0), window(30, 0)
    year_before = window(365 + 30, 365)  # les mêmes 30 jours, un an plus tôt
    avg30 = last30["n_total"].mean()
    before = year_before["n_total"].mean() if len(year_before) >= 20 else None
    totals_30 = {t: int(last30[f"n_{t}"].sum()) for t in TYPES}
    all_30 = sum(totals_30.values())
    if before is None:
        change_note = "Moins de 20 jours de données un an plus tôt : pas de comparaison possible."
    elif before < MIN_FOR_CHANGE:
        before_fr = f"{before:.1f}".replace(".", ",")
        change_note = f"Trafic trop faible un an plus tôt ({before_fr} par jour) : un pourcentage ne voudrait rien dire."
    else:
        change_note = None
    weeks = (days.set_index("day")[["n_total", "n_tanker"]].resample("W-MON", label="left", closed="left").mean()
             .dropna().reset_index())
    return {
        "last_day": end.strftime("%Y-%m-%d"),
        "last_total": int(last["n_total"]),
        "avg_7d": float(last7["n_total"].mean()),
        "avg_30d": float(avg30),
        "avg_30d_year_before": float(before) if before is not None else None,
        "change_pct": None if change_note else float(100 * (avg30 / before - 1)),
        "change_note": change_note,
        "tanker_share_30d": float(100 * totals_30["tanker"] / all_30) if all_30 else None,
        "capacity_30d_t": float(last30["capacity_t"].mean()) if last30["capacity_t"].notna().any() else None,
        "by_type_30d": [{"type": t, "label": TYPES[t], "n": n} for t, n in totals_30.items()],
        "weekly": [{"week": d.strftime("%Y-%m-%d"), "n_total": round(float(n), 1), "n_tanker": round(float(k), 1)}
                   for d, n, k in zip(weeks["day"], weeks["n_total"], weeks["n_tanker"])],
    }
