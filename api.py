"""
API Maritime Watch (FastAPI). Elle lance le collecteur Digitraffic en tâche de fond et ne fait que lire SQLite.

    uvicorn api:app --port 8000        puis http://localhost:8000/docs

Variables d'environnement (utiles pour les tests) :
    MW_DB         chemin de la base SQLite (par défaut data/maritime_watch.sqlite)
    MW_COLLECTOR  "0" pour ne pas lancer le collecteur
"""
import json
import math
import os
import time
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from maritime_watch import collector, icons, store, validation_page, zones
from maritime_watch.eco import category_medians, fleet_eco, phase, with_fuel
from maritime_watch.flags import eu_rules, flag
from maritime_watch.lifecycle import ship_card
from maritime_watch.precision import methodology_rows, precision
from maritime_watch.references import CATEGORY_LABELS, CO2_PER_T_FUEL, MAX_GAP_H, SOURCES, STOP_KN, figure, methodology

DB = Path(os.environ.get("MW_DB", store.DB_PATH))
PAGE = Path(__file__).parent / "static" / "carte.html"
CACHE_S = 60


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db(DB)
    stop = collector.start(DB) if os.environ.get("MW_COLLECTOR", "1") != "0" else None
    yield
    if stop:
        stop.set()


app = FastAPI(title="Maritime Watch — prototype",
              description="Empreinte environnementale des navires, de la construction au démantèlement. "
                          "Positions en direct : " + SOURCES["digitraffic"],
              lifespan=lifespan)

_cache = {"at": 0.0, "data": None}


def snapshot() -> dict:
    """Positions des dernières 24 h, fiches et bilan par navire ; recalculé au plus une fois par minute."""
    if _cache["data"] is not None and time.monotonic() - _cache["at"] < CACHE_S:
        return _cache["data"]
    now = collector.utcnow()
    positions = store.load_positions(now - timedelta(hours=collector.WINDOW_H), DB)
    vessels = store.load_vessels(DB)
    fleet = fleet_eco(positions, vessels)
    data = {"now": now, "positions": positions, "vessels": vessels, "fleet": fleet,
            "medians": category_medians(fleet) if not fleet.empty else {}}
    _cache.update(at=time.monotonic(), data=data)
    return data


def records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> JSON (dates ISO, NaN -> null)."""
    return json.loads(df.to_json(orient="records", date_format="iso"))


@app.get("/status")
def status() -> dict:
    """État du collecteur et taille de la base."""
    return {"collector": collector.STATUS, "counts": store.counts(DB), "source": SOURCES["digitraffic"]}


PROJECT_MAX_S = 5 * 60  # on prolonge un signal de 5 minutes au plus


def project(lat: float, lon: float, sog_kn, cog_deg, age_s: float) -> tuple[float, float, bool]:
    """Position estimée maintenant, à partir du dernier signal, du cap et de la vitesse (navigation à l'estime).
    Signal de plus de 30 min : pas d'estimation, le navire est montré à sa dernière position connue."""
    if sog_kn is None or cog_deg is None or sog_kn != sog_kn or cog_deg != cog_deg \
            or sog_kn < STOP_KN or not 0 < age_s <= MAX_GAP_H * 3600:
        return lat, lon, False
    dist_nm = sog_kn * min(age_s, PROJECT_MAX_S) / 3600
    dlat = dist_nm * math.cos(math.radians(cog_deg)) / 60
    dlon = dist_nm * math.sin(math.radians(cog_deg)) / (60 * math.cos(math.radians(lat)))
    return lat + dlat, lon + dlon, True


@app.get("/ships/live")
def ships_live() -> dict:
    """Chaque navire vu dans les 24 h : position estimée maintenant (sinon la dernière reçue), phase, cap,
    CO₂ instantané (t/h). La position estimée prolonge le dernier signal selon le cap et la vitesse, 5 min au plus."""
    data = snapshot()
    fleet = data["fleet"]
    now = collector.utcnow()
    if fleet.empty:
        return {"now_utc": now.isoformat(), "ships": []}
    columns = ["mmsi", "name", "imo", "category", "category_label", "lat", "lon", "sog_kn", "cog_deg", "phase",
               "destination", "last_ts_utc", "co2_now_t_per_h", "co2_t", "estimable"]
    years = data["vessels"].set_index("mmsi")["build_year"]
    ships = records(fleet[columns])
    for ship, last in zip(ships, fleet["last_ts_utc"]):
        age_s = (now - last).total_seconds()
        ship["fix_lat"], ship["fix_lon"], ship["fix_age_s"] = ship["lat"], ship["lon"], round(age_s)
        ship["lat"], ship["lon"], ship["estimated"] = project(ship["lat"], ship["lon"], ship["sog_kn"],
                                                              ship["cog_deg"], age_s)
        year = years.get(ship["mmsi"])
        ship["build_year"] = int(year) if year is not None and year == year else None
        ship["flag"] = flag(ship["mmsi"])["country"]
    return {"now_utc": now.isoformat(), "ships": ships}


@app.get("/ships/at")
def ships_at(minutes_ago: int = 60) -> dict:
    """Rejeu : la dernière position de chaque navire à un instant passé des dernières 24 h
    (positions de plus de 30 min avant cet instant ignorées)."""
    data = snapshot()
    positions, fleet = data["positions"], data["fleet"]
    at = data["now"] - timedelta(minutes=max(0, min(minutes_ago, 24 * 60)))
    if positions.empty or fleet.empty:
        return {"at_utc": at.isoformat(), "ships": []}
    window = positions[(positions["ts_utc"] <= at) & (positions["ts_utc"] >= at - timedelta(hours=MAX_GAP_H))]
    last = window.groupby("mmsi").tail(1)
    last = last.merge(fleet[["mmsi", "name", "category", "category_label"]], on="mmsi")  # sans les militaires
    last = last.assign(phase=last["sog_kn"].map(phase))
    return {"at_utc": at.isoformat(),
            "ships": records(last[["mmsi", "name", "category", "category_label", "lat", "lon", "sog_kn",
                                   "cog_deg", "phase", "ts_utc"]])}


TIMELINE_STEP_MIN = 15


@app.get("/eco/timeline")
def eco_timeline() -> dict:
    """Quart d'heure par quart d'heure : rythme d'émission de la flotte (t de CO₂ par heure) et navires en transit.
    `since_utc` : début des intervalles mesurés (le rejeu ne peut pas remonter plus loin)."""
    data = snapshot()
    if "timeline" not in data:
        timeline = {"since_utc": None, "step_min": TIMELINE_STEP_MIN, "points": []}
        if not data["positions"].empty:
            df, _ = with_fuel(data["positions"], data["vessels"])
            df = df[df["dt_h"] > 0]  # seulement les intervalles mesurés
        if not data["positions"].empty and not df.empty:
            step = f"{TIMELINE_STEP_MIN}min"
            df["slot"] = df["ts_utc"].dt.floor(step)
            df["moving"] = df["mmsi"].where(df["phase"] == "transit")  # nunique ignore les vides
            slots = (df.groupby("slot").agg(fuel_t=("fuel_t", "sum"), moving=("moving", "nunique"),
                                            ships=("mmsi", "nunique")).reset_index())
            slots = slots[slots["slot"] < pd.Timestamp(data["now"]).floor(step)]  # pas le créneau en cours
            # La courbe commence au premier créneau où la moitié de la flotte habituelle est déjà suivie :
            # avant, la collecte démarrait et les chiffres seraient trompeusement bas.
            full = slots[slots["ships"] >= 0.5 * slots["ships"].median()]
            since = full["slot"].min() if not full.empty else df["ts_utc"].min()
            slots = slots[slots["slot"] >= since]
            slots["co2_t_per_h"] = slots["fuel_t"] * CO2_PER_T_FUEL * 60 / TIMELINE_STEP_MIN
            timeline = {"since_utc": since.isoformat(), "step_min": TIMELINE_STEP_MIN,
                        "points": records(slots.rename(columns={"slot": "start_utc"})[["start_utc", "co2_t_per_h", "moving"]])}
        data["timeline"] = timeline
    return data["timeline"]


@app.get("/zones")
def zones_list() -> list[dict]:
    """Zones stratégiques (détroits, port de Macao) : trafic quotidien d'après IMF PortWatch. Pas du temps réel."""
    days = store.load_zone_daily(path=DB)
    out = []
    for zone in zones.ZONES:
        s = zones.summary(days[days["zone_id"] == zone["id"]]) if not days.empty else None
        out.append({**zone, "last_day": s["last_day"] if s else None, "last_total": s["last_total"] if s else None,
                    "avg_7d": round(s["avg_7d"], 2) if s else None,
                    "change_pct": round(s["change_pct"], 2) if s and s["change_pct"] is not None else None})
    return out


@app.get("/zones/{zone_id}")
def zone_detail(zone_id: str) -> dict:
    """Une zone : derniers jours, moyennes, évolution sur un an, types de navires, série des 120 derniers jours."""
    zone = zones.BY_ID.get(zone_id)
    if not zone:
        raise HTTPException(404, f"zone inconnue : {zone_id}")
    s = zones.summary(store.load_zone_daily(zone_id, DB))
    if not s:
        return {**zone, "summary": None, "source": SOURCES["portwatch"],
                "note_data": "Pas encore de données : le collecteur les charge au démarrage puis toutes les 6 h."}
    word = "escales" if zone["kind"] == "port" else "passages"
    figures = {
        f"{word.capitalize()} le {s['last_day'][8:10]}/{s['last_day'][5:7]}": figure(s["last_total"], "navires", "mesuré", "portwatch"),
        "Moyenne sur 7 jours": figure(s["avg_7d"], "par jour", "mesuré", "portwatch"),
        "Moyenne sur 30 jours": figure(s["avg_30d"], "par jour", "mesuré", "portwatch"),
        "Sur un an (30 derniers jours)": figure(s["change_pct"], "%", "mesuré", "portwatch"),
        "Part des pétroliers et chimiquiers (30 j)": figure(s["tanker_share_30d"], "%", "mesuré", "portwatch"),
    }
    if zone["kind"] != "port":  # PortWatch ne donne pas de capacité pour les escales
        figures["Capacité transportée (moyenne 30 j)"] = figure(s["capacity_30d_t"], "t par jour", "estimé", "portwatch")
    notes = {"Sur un an (30 derniers jours)": s["change_note"]} if s["change_note"] else {}
    return {**zone, "word": word, "summary": s, "figures": figures, "notes": notes, "source": SOURCES["portwatch"]}


@app.get("/map/icons")
def map_icons() -> dict:
    """Pictogrammes des catégories : image pour la carte et pastilles pour la légende."""
    atlas, mapping = icons.atlas()
    return {"atlas": atlas, "mapping": mapping,
            "legend": {cat: icons.legend_icon(cat) for cat in icons.CATEGORIES},
            "labels": {cat: CATEGORY_LABELS[cat] for cat in icons.CATEGORIES}}


@app.get("/carte", include_in_schema=False)
def carte() -> FileResponse:
    """La carte en direct (page web autonome, aussi affichée dans l'onglet Streamlit)."""
    return FileResponse(PAGE, media_type="text/html")


@app.get("/validation", include_in_schema=False)
def validation() -> HTMLResponse:
    """Précision du CO₂ en transit, mesurée contre EU THETIS-MRV."""
    return HTMLResponse(validation_page.render("/carte"))


@app.get("/ships/tracks")
def ships_tracks(minutes: int = 60) -> list[dict]:
    """Sillages : le chemin de chaque navire en mouvement sur les dernières `minutes`."""
    data = snapshot()
    positions = data["positions"]
    if positions.empty or data["fleet"].empty:
        return []
    recent = positions[positions["ts_utc"] >= data["now"] - timedelta(minutes=minutes)]
    recent = recent[recent["mmsi"].isin(set(data["fleet"]["mmsi"]))]  # pas de militaires
    tracks = []
    for mmsi, g in recent.groupby("mmsi"):
        if len(g) < 2 or (g["sog_kn"].fillna(0) < STOP_KN).all():
            continue  # immobile : pas de sillage
        tracks.append({"mmsi": int(mmsi), "path": g[["lon", "lat"]].round(5).values.tolist()})
    return tracks


@app.get("/ships/{mmsi}/track")
def ship_track(mmsi: int) -> list[dict]:
    """Trajet d'un navire sur les dernières 24 h (heure, position, vitesse, phase)."""
    positions = snapshot()["positions"]
    g = positions[positions["mmsi"] == mmsi]
    if g.empty or _is_military(mmsi):
        return []
    g = g.assign(phase=g["sog_kn"].map(phase))
    return records(g[["ts_utc", "lat", "lon", "sog_kn", "phase"]])


@app.get("/ships/{mmsi}/archive")
def ship_archive(mmsi: int) -> dict:
    """Archive d'un navire : un bilan par jour depuis le début du suivi, et les totaux."""
    if _is_military(mmsi):
        raise HTTPException(404, "navire militaire : exclu par principe")
    days = store.load_archive(mmsi, DB)
    if days.empty:
        return {"days": [], "totals": None}
    totals = {
        "first_seen_utc": days["first_utc"].min(), "last_seen_utc": days["last_utc"].max(),
        "n_days": int(len(days)), "hours_observed": round(float(days["hours_observed"].sum()), 1),
        "CO₂ émis depuis le début du suivi": figure(days["co2_t"].sum(min_count=1), "t", "estimé", "omi_ghg4"),
        "Carburant depuis le début du suivi": figure(days["fuel_t"].sum(min_count=1), "t", "estimé", "omi_ghg4"),
        "SOx depuis le début du suivi": figure(days["sox_kg"].sum(min_count=1), "kg", "estimé", "omi_soufre"),
        "Distance depuis le début du suivi": figure(days["distance_nm"].sum(min_count=1), "milles", "mesuré", "digitraffic"),
    }
    return {"days": records(days.drop(columns="mmsi")), "totals": totals}


def _is_military(mmsi: int) -> bool:
    vessels = snapshot()["vessels"]
    return bool((vessels.loc[vessels["mmsi"] == mmsi, "ship_type"] == 35).any())


@app.get("/eco/summary")
def eco_summary() -> dict:
    """Bilan de la flotte observée : totaux, précision mesurée, par catégorie, plus gros émetteurs."""
    data = snapshot()
    fleet = data["fleet"]
    if fleet.empty:
        return {"now_utc": data["now"].isoformat(), "n_ships": 0, "totals": {}, "by_category": [], "top": [],
                "note": "Pas encore de positions : le collecteur remplit la base minute après minute."}
    est = fleet[fleet["estimable"]]
    hours = fleet["hours_observed"].sum()
    totals = {
        "Carburant": figure(est["fuel_t"].sum(min_count=1), "t", "estimé", "omi_ghg4"),
        "CO₂": figure(est["co2_t"].sum(min_count=1), "t CO₂", "estimé", "omi_ghg4"),
        "SOx": figure(est["sox_kg"].sum(min_count=1), "kg", "estimé", "omi_soufre"),
        "Temps à l'arrêt moteurs tournants": figure(
            100 * fleet["hours_stop"].sum() / hours if hours else None, "%", "mesuré", "digitraffic"),
    }
    by_cat = (est.groupby("category").agg(n_ships=("mmsi", "count"),
                                          co2_t=("co2_t", lambda s: s.sum(min_count=1)),
                                          hours=("hours_observed", "sum"))
              .reset_index().sort_values("co2_t", ascending=False))
    by_cat["category_label"] = by_cat["category"].map(CATEGORY_LABELS)
    top = est.dropna(subset=["co2_t"]).sort_values("co2_t", ascending=False).head(15)
    return {
        "now_utc": data["now"].isoformat(),
        "collecting_since_utc": collector.STATUS["started_utc"],
        # début du suivi de la flotte (premier quart d'heure où elle est suivie) : avant 24 h de collecte,
        # les totaux couvrent moins de 24 h, et la carte le dit
        "window_start_utc": eco_timeline()["since_utc"],
        "hours_observed_total": round(float(hours), 1),
        "n_ships": int(len(fleet)), "n_estimable": int(len(est)),
        "n_without_dimensions": int((~fleet["estimable"]).sum()),
        "totals": totals,
        "precision": precision()["text"],
        "by_category": records(by_cat),
        "top": records(top[["mmsi", "name", "category_label", "hours_observed", "hours_stop", "distance_nm",
                            "fuel_t", "co2_t", "sox_kg", "co2_kg_per_nm"]]),
    }


@app.get("/ships")
def ships_index() -> list[dict]:
    """Tous les navires connus (même sans position récente), pour choisir une fiche."""
    data = snapshot()
    vessels, fleet = data["vessels"], data["fleet"]
    seen = set(fleet["mmsi"]) if not fleet.empty else set()
    out = vessels.loc[vessels["ship_type"] != 35, ["mmsi", "name", "ship_type", "build_year"]].copy()  # pas de militaires
    out["seen_24h"] = out["mmsi"].isin(seen)
    out.loc[out["ship_type"].isin([36, 37]), "name"] = None  # plaisance : le type, pas le nom
    return records(out.sort_values(["seen_24h", "name"], ascending=[False, True]))


@app.get("/ships/{mmsi}/eco")
def ship_eco(mmsi: int) -> dict:
    """Fiche cycle de vie d'un navire : 5 étapes, chiffres avec nature et source, score éco."""
    data = snapshot()
    vessels = data["vessels"]
    match = vessels[vessels["mmsi"] == mmsi]
    if match.empty:
        raise HTTPException(404, f"navire inconnu : {mmsi}")
    vessel = records(match)[0]
    if vessel.get("ship_type") == 35:
        raise HTTPException(404, "navire militaire : exclu par principe")
    fleet = data["fleet"]
    eco_row = fleet[fleet["mmsi"] == mmsi] if not fleet.empty else fleet
    eco = records(eco_row)[0] if not eco_row.empty else None
    card = ship_card(vessel, eco, data["medians"].get(eco["category"]) if eco else None, data["now"].year)
    card["position"] = ({k: eco[k] for k in ("lat", "lon", "sog_kn", "cog_deg", "phase", "destination", "last_ts_utc")}
                        if eco else None)
    card["flag"] = flag(mmsi)
    card["flag"]["source"] = SOURCES["itu_mid"]
    card["eu"] = {"rules": eu_rules(card["flag"]["eu"]), "source": SOURCES["ue_1257"]}
    return card


@app.get("/references")
def references() -> dict:
    """Méthodologie : chaque coefficient, sa valeur et sa source."""
    return {"coefficients": methodology() + methodology_rows(), "sources": SOURCES,
            "rules": ["Chaque chiffre affiche sa nature (mesuré, déclaré, estimé, corrélé) et sa source.",
                      "Une fourchette n'est affichée que si l'erreur a été mesurée : le CO₂ en transit.",
                      "Les navires militaires sont exclus par principe.",
                      "Pour la plaisance, le type est affiché, pas le nom.",
                      "Le crédit de seconde vie est affiché à part, jamais déduit du bilan.",
                      "Le score éco est indicatif."]}
