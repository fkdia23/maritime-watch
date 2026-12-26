"""
Bilan d'exploitation de chaque navire sur les dernières heures observées.

Entre deux positions successives d'un navire, on suppose la vitesse de la première constante :
    puissance de propulsion = P_max × (v / v_conception)³   (0 sous 1 nœud)
    carburant = (P_propulsion × SFOC + P_auxiliaires × SFOC_aux) × durée
    CO2 = carburant × 3,206          SOx = carburant × 0,10 % × 2
Un intervalle de plus de 30 min (trou de signal) ou un saut GPS n'est pas compté.
"""
import numpy as np
import pandas as pd

from maritime_watch.references import (CATEGORY_LABELS, CO2_PER_T_FUEL, JUMP_MARGIN_NM, JUMP_MAX_KN, JUMP_SPEED_FACTOR,
                                       MAX_GAP_H, PROFILES, SFOC_AUX_G_KWH, SFOC_MAIN_G_KWH, SOX_PER_T_SULPHUR,
                                       STOP_KN, SULPHUR_SHARE, TRANSIT_KN, category)

PHASES = ("transit", "manœuvre", "arrêt", "inconnue")


def phase(sog_kn) -> str:
    if sog_kn is None or sog_kn != sog_kn:
        return "inconnue"
    if sog_kn > TRANSIT_KN:
        return "transit"
    if sog_kn >= STOP_KN:
        return "manœuvre"
    return "arrêt"


def profile(category_key: str, length_m, width_m) -> dict | None:
    """Puissance et poids lège estimés à partir des dimensions ; None si les dimensions manquent."""
    if not length_m or not width_m or length_m != length_m or width_m != width_m:
        return None
    p = PROFILES.get(category_key, PROFILES["autre"])
    area = length_m * width_m
    return {**p, "p_max_kw": p["kw_per_m2"] * area, "aux_kw": p["aux_kw_per_m2"] * area, "ldt_t": p["ldt_per_m2"] * area}


def fuel_rate_t_per_h(prof: dict, sog_kn) -> float | None:
    """Consommation instantanée (t/h) ; None si la vitesse est inconnue."""
    if sog_kn is None or sog_kn != sog_kn:
        return None
    load = 0.0 if sog_kn < STOP_KN else min(1.0, (sog_kn / prof["design_kn"]) ** 3)
    grams_per_h = prof["p_max_kw"] * load * SFOC_MAIN_G_KWH + prof["aux_kw"] * SFOC_AUX_G_KWH
    return grams_per_h / 1e6


def haversine_nm(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 3440.065 * np.arcsin(np.sqrt(a))  # rayon de la Terre en milles nautiques


def gps_jump(df: pd.DataFrame) -> pd.Series:
    """Vrai si la distance entre deux points est incompatible avec la vitesse déclarée par le navire.
    Vitesse inconnue : on accepte jusqu'à la vitesse maximale. La validation MRV utilise cette même fonction."""
    limit_nm = JUMP_SPEED_FACTOR * df["sog_kn"].fillna(JUMP_MAX_KN) * df["dt_h"] + JUMP_MARGIN_NM
    return (df["dist_nm"] > limit_nm) | (df["sog_kn"] > JUMP_MAX_KN)


def intervals(positions: pd.DataFrame, drop_jumps: bool = True) -> pd.DataFrame:
    """Chaque position + la durée et la distance jusqu'à la suivante du même navire."""
    df = positions.sort_values(["mmsi", "ts_utc"]).reset_index(drop=True)
    nxt = df.groupby("mmsi")[["ts_utc", "lat", "lon"]].shift(-1)
    df["dt_h"] = (nxt["ts_utc"] - df["ts_utc"]).dt.total_seconds() / 3600
    df.loc[df["dt_h"] > MAX_GAP_H, "dt_h"] = 0.0      # trou de signal : rien n'est compté
    df["dt_h"] = df["dt_h"].fillna(0.0)                 # dernière position : pas d'intervalle après
    df["dist_nm"] = np.where(df["dt_h"] > 0, haversine_nm(df["lat"], df["lon"], nxt["lat"], nxt["lon"]), np.nan)
    if drop_jumps:                                      # position fausse : rien n'est compté non plus
        df.loc[gps_jump(df), ["dt_h", "dist_nm"]] = (0.0, np.nan)
    df["phase"] = df["sog_kn"].map(phase)
    return df


def with_fuel(positions: pd.DataFrame, vessels: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Intervalles + catégorie + carburant de chaque intervalle ; et le profil estimé de chaque navire."""
    df = intervals(positions).merge(vessels, on="mmsi", how="left")
    df["category"] = df["ship_type"].map(category)
    df = df[df["category"] != "militaire"]  # positions militaires : exclues par principe
    profiles = {m: profile(c, l, w) for m, c, l, w in
                df[["mmsi", "category", "length_m", "width_m"]].drop_duplicates("mmsi").itertuples(index=False)}
    rates = [None if profiles[m] is None else fuel_rate_t_per_h(profiles[m], s)
             for m, s in zip(df["mmsi"], df["sog_kn"])]
    df["fuel_t"] = pd.to_numeric(pd.Series(rates, index=df.index), errors="coerce") * df["dt_h"]
    df.loc[df["dt_h"] == 0, "fuel_t"] = np.nan  # rien d'observé : inconnu, pas zéro
    return df, profiles


def fleet_eco(positions: pd.DataFrame, vessels: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par navire : heures par phase, distance, carburant, CO2, SOx, dernière position."""
    if positions.empty:
        return pd.DataFrame()
    df, profiles = with_fuel(positions, vessels)

    rows = []
    for mmsi, g in df.groupby("mmsi"):
        last = g.iloc[-1]
        prof = profiles[mmsi]
        hours = {p: g.loc[g["phase"] == p, "dt_h"].sum() for p in PHASES}
        counted_h = hours["transit"] + hours["manœuvre"] + hours["arrêt"]
        fuel = g["fuel_t"].sum(min_count=1) if prof else np.nan
        # Part en transit : la seule où l'erreur du modèle a été mesurée (0 si le navire n'a pas navigué)
        fuel_transit = g.loc[g["phase"] == "transit", "fuel_t"].sum() if prof and counted_h else np.nan
        now_rate = fuel_rate_t_per_h(prof, last["sog_kn"]) if prof else None
        distance = g["dist_nm"].sum(min_count=1)
        name = last["name"]
        if last["category"] == "plaisance":
            name = None  # petits navires liés à des personnes : le type, pas le nom
        rows.append({
            "mmsi": int(mmsi), "name": name, "imo": last["imo"], "category": last["category"],
            "category_label": CATEGORY_LABELS[last["category"]],
            "lat": last["lat"], "lon": last["lon"], "sog_kn": last["sog_kn"], "cog_deg": last["cog_deg"],
            "phase": last["phase"], "destination": last.get("destination"),
            "last_ts_utc": last["ts_utc"], "first_ts_utc": g["ts_utc"].iloc[0],
            "hours_observed": counted_h,
            "hours_transit": hours["transit"], "hours_manoeuvre": hours["manœuvre"], "hours_stop": hours["arrêt"],
            "stop_share": hours["arrêt"] / counted_h if counted_h else np.nan,
            "distance_nm": distance,
            "estimable": prof is not None,
            "fuel_t": fuel,
            "co2_t": fuel * CO2_PER_T_FUEL,
            "co2_transit_t": fuel_transit * CO2_PER_T_FUEL,
            "sox_kg": fuel * SULPHUR_SHARE * SOX_PER_T_SULPHUR * 1000,
            "co2_kg_per_nm": fuel * CO2_PER_T_FUEL * 1000 / distance if distance >= 5 else np.nan,
            "co2_now_t_per_h": now_rate * CO2_PER_T_FUEL if now_rate is not None else np.nan,
        })
    return pd.DataFrame(rows)


def daily_eco(positions: pd.DataFrame, vessels: pd.DataFrame) -> pd.DataFrame:
    """Archive : une ligne par navire et par jour UTC (heures par phase, distance, carburant, CO2, SOx)."""
    if positions.empty:
        return pd.DataFrame()
    df, _ = with_fuel(positions, vessels)
    df["day"] = df["ts_utc"].dt.strftime("%Y-%m-%d")
    for key, p in (("hours_transit", "transit"), ("hours_manoeuvre", "manœuvre"), ("hours_stop", "arrêt")):
        df[key] = df["dt_h"].where(df["phase"] == p, 0.0)
    total = lambda s: s.sum(min_count=1)  # aucune valeur connue : vide, pas zéro
    out = (df.groupby(["mmsi", "day"])
             .agg(hours_transit=("hours_transit", "sum"), hours_manoeuvre=("hours_manoeuvre", "sum"),
                  hours_stop=("hours_stop", "sum"), distance_nm=("dist_nm", total), fuel_t=("fuel_t", total), n_positions=("ts_utc", "size"),
                  first_utc=("ts_utc", "min"), last_utc=("ts_utc", "max"))
             .reset_index())
    out["hours_observed"] = out["hours_transit"] + out["hours_manoeuvre"] + out["hours_stop"]
    out["co2_t"] = out["fuel_t"] * CO2_PER_T_FUEL
    out["sox_kg"] = out["fuel_t"] * SULPHUR_SHARE * SOX_PER_T_SULPHUR * 1000
    return out


def category_medians(fleet: pd.DataFrame) -> dict[str, float]:
    """Intensité CO2 médiane (kg / mille) par catégorie, dès 3 navires comparables."""
    medians = {}
    for cat, g in fleet.dropna(subset=["co2_kg_per_nm"]).groupby("category"):
        if len(g) >= 3:
            medians[cat] = float(g["co2_kg_per_nm"].median())
    return medians
