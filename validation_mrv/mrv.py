"""Fonctions de la validation : lecture d'EU THETIS-MRV, intensité prédite par le modèle, mesures d'erreur."""
import csv
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
from maritime_watch.eco import fuel_rate_t_per_h, gps_jump as saut_gps, intervals, profile  # noqa: E402  (ceux de l'appli)
from maritime_watch.references import CO2_PER_T_FUEL, TRANSIT_KN, category    # noqa: E402

BASE = ICI.parent / "data" / "maritime_watch.sqlite"
# Position des colonnes utiles dans le fichier officiel (3 lignes d'en-tête)
COLS = {"imo": 0, "nom_mrv": 1, "type_mrv": 2, "carburant_t": 23, "carburant_dp_t": 27, "co2_t": 28,
        "co2_quai_t": 32, "co2_port_t": 33, "heures_mer": 70, "kg_mille_publie": 85}


def lire_mrv(annee: int) -> pd.DataFrame:
    """Rapports complets d'une année. Distance = CO2 total / intensité publiée ; en mer = total - ports."""
    with open(ICI / "donnees" / f"mrv_{annee}_brut.csv", encoding="utf-8", newline="") as f:
        lignes = list(csv.reader(f))
    entete = lignes[2]
    assert entete[0] == "IMO Number" and entete[28].startswith("Total CO") and "per distance" in entete[85]
    df = pd.DataFrame([[r[i] for i in COLS.values()] for r in lignes[3:]], columns=list(COLS))
    for c in COLS:
        if c not in ("nom_mrv", "type_mrv"):
            df[c] = pd.to_numeric(df[c], errors="coerce")       # « N/A », « Division by zero! » -> vide
    return deriver(df)


def deriver(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["distance_nm"] = df["co2_t"] * 1000 / df["kg_mille_publie"]
    port = df[["co2_quai_t", "co2_port_t"]].max(axis=1).fillna(0)   # le quai est compris dans le port
    df["kg_mille_mer"] = (df["co2_t"] - port) * 1000 / df["distance_nm"]
    df["vitesse_moy_kn"] = df["distance_nm"] / df["heures_mer"]
    return df


def mrv_plausible(df: pd.DataFrame) -> pd.Series:
    """Écarte les déclarations impossibles, sans regarder les prédictions."""
    return (df["kg_mille_mer"].between(5, 3000) & df["vitesse_moy_kn"].between(3, 30)
            & (df["distance_nm"] >= 1000) & (df["co2_t"] > 0))


def charger_ais() -> tuple[pd.DataFrame, pd.DataFrame]:
    con = sqlite3.connect(f"{BASE.as_uri()}?mode=ro", uri=True)
    try:
        pos = pd.read_sql_query("SELECT * FROM positions", con, parse_dates=["ts_utc"])
        nav = pd.read_sql_query("SELECT * FROM vessels", con)
    finally:
        con.close()
    return pos, nav


def kg_par_mille(prof: dict, v_kn: float) -> float:
    """Intensité du modèle à vitesse constante."""
    return fuel_rate_t_per_h(prof, v_kn) * CO2_PER_T_FUEL * 1000 / v_kn


def predire_transit(pos: pd.DataFrame, nav: pd.DataFrame, filtrer: bool = True) -> pd.DataFrame:
    """Par navire : kg de CO2 par mille sur les seuls intervalles de transit (> 5 nœuds)."""
    it = intervals(pos, drop_jumps=filtrer)
    it = it[(it["sog_kn"] > TRANSIT_KN) & (it["dt_h"] > 0)]
    fiches = nav.set_index("mmsi")
    lignes = []
    for mmsi, g in it.groupby("mmsi"):
        if mmsi not in fiches.index:
            continue
        f = fiches.loc[mmsi]
        cat = category(f["ship_type"])
        prof = profile(cat, f["length_m"], f["width_m"])
        if prof is None or cat == "militaire" or pd.isna(f["imo"]):
            continue
        taux = np.array([fuel_rate_t_per_h(prof, s) for s in g["sog_kn"]])
        heures = g["dt_h"].sum()
        # Distance = vitesse x durée (même vitesse que pour le carburant) : insensible aux sauts GPS restants
        milles = (g["sog_kn"] * g["dt_h"]).sum() if filtrer else g["dist_nm"].sum()
        lignes.append({"mmsi": mmsi, "imo": int(f["imo"]), "nom": f["name"], "categorie": cat,
                       "longueur_m": f["length_m"], "largeur_m": f["width_m"], "p_max_kw": prof["p_max_kw"],
                       "aux_kw": prof["aux_kw"], "v_conception": prof["design_kn"], "milles_transit": milles,
                       "heures_transit": heures, "vitesse_ais_kn": milles / heures if heures else np.nan,
                       "carburant_t": (taux * g["dt_h"].to_numpy()).sum()})
    d = pd.DataFrame(lignes)
    d["kg_mille_modele"] = d["carburant_t"] * CO2_PER_T_FUEL * 1000 / d["milles_transit"]
    return d


def mesures(pred, vrai) -> dict:
    """Erreur relative = prédit / déclaré - 1."""
    e = np.asarray(pred, float) / np.asarray(vrai, float) - 1
    a = np.abs(e)
    return {"n": len(e), "erreur_abs_mediane": np.median(a), "biais_median": np.median(e),
            "q25": np.quantile(e, .25), "q75": np.quantile(e, .75), "part_30": np.mean(a <= .30)}


def bootstrap(pred, vrai, n=4000, graine=0) -> dict:
    e = np.asarray(pred, float) / np.asarray(vrai, float) - 1
    t = np.random.default_rng(graine).integers(0, len(e), (n, len(e)))
    q = lambda x: tuple(np.quantile(x, [.025, .975]))
    return {"erreur_abs_mediane": q(np.median(np.abs(e[t]), axis=1)), "biais_median": q(np.median(e[t], axis=1)),
            "part_30": q(np.mean(np.abs(e[t]) <= .30, axis=1))}


def fourchette(modele, declare, part=.80) -> dict:
    """Fourchette qui contient la part centrale (80 %) des ratios déclaré / modèle : à multiplier par l'estimation.
    `part_couverte` est vérifiée navire par navire, avec une fourchette calculée sans lui."""
    r = np.asarray(declare, float) / np.asarray(modele, float)
    q = [(1 - part) / 2, (1 + part) / 2]
    sans_lui = [np.quantile(np.delete(r, i), q) for i in range(len(r))]
    bas, haut = np.quantile(r, q)
    return {"ratio_bas": bas, "ratio_haut": haut,
            "part_couverte": np.mean([b <= x <= h for x, (b, h) in zip(r, sans_lui)]),
            "part_surestimee": np.mean(r < 1)}


def facteurs(train: pd.DataFrame, cle: str, mini: int = 8) -> tuple[dict, float]:
    """Facteur = médiane(déclaré / modèle) du type ; facteur global si le type a moins de `mini` navires."""
    r = train["kg_mille_mer"] / train["kg_mille_modele"]
    return {t: float(x.median()) for t, x in r.groupby(train[cle]) if len(x) >= mini}, float(r.median())
