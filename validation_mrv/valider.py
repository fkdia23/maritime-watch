"""Validation du CO2 de Maritime Watch contre EU THETIS-MRV 2025. Lance : python validation_mrv/valider.py"""
import json
import numpy as np
import pandas as pd
import mrv as M

R = M.ICI / "resultats"
R.mkdir(exist_ok=True)
MIN_MILLES, PLIS, REPETITIONS = 10, 5, 40
journal = {}


def moindres_carres(tr, te):
    """log(kg/mille) = a + b log(surface) + c log(vitesse) + effet du type (petite pénalité)."""
    types = sorted(tr["type_mrv"].unique())
    X = lambda d: np.column_stack([np.ones(len(d)), np.log(d["longueur_m"] * d["largeur_m"]) - 8, np.log(d["vitesse_ais_kn"]) - 2.5]
                                  + [(d["type_mrv"] == t).astype(float) for t in types])
    A, y = X(tr), np.log(tr["kg_mille_mer"].to_numpy())
    P = np.diag([0, 0, 0] + [1.0] * len(types))
    return np.exp(X(te) @ np.linalg.solve(A.T @ A + P, A.T @ y))


def predictions(tr, te):
    out = {"modele_brut": te["kg_mille_modele"].to_numpy()}
    f, g = M.facteurs(tr, "type_mrv"); out["facteur_par_type_mrv"] = out["modele_brut"] * te["type_mrv"].map(f).fillna(g).to_numpy()
    f, g = M.facteurs(tr, "categorie"); out["facteur_par_categorie_ais"] = out["modele_brut"] * te["categorie"].map(f).fillna(g).to_numpy()
    out["facteur_global"] = out["modele_brut"] * g
    m = tr.groupby("type_mrv")["kg_mille_mer"].median()
    out["naif_mediane_du_type"] = te["type_mrv"].map(m).fillna(tr["kg_mille_mer"].median()).to_numpy()
    out["regression_log"] = moindres_carres(tr, te)
    return out


def validation_croisee(d):
    """5 plis x 40 tirages ; chaque ligne est un navire : il n'est jamais à la fois ajusté et évalué."""
    n, somme = len(d), {}
    erreurs = []
    for rep in range(REPETITIONS):
        pli = np.random.default_rng(rep).permutation(n) % PLIS
        acc = {}
        for k in range(PLIS):
            for nom, p in predictions(d[pli != k], d[pli == k]).items():
                acc.setdefault(nom, np.empty(n))[pli == k] = p
        for nom, p in acc.items():
            somme.setdefault(nom, []).append(p)
            erreurs.append({"methode": nom, "tirage": rep, **M.mesures(p, d["kg_mille_mer"])})
    return somme, pd.DataFrame(erreurs)


pos, nav = M.charger_ais()
m25, m24 = M.lire_mrv(2025), M.lire_mrv(2024)
ok = M.mrv_plausible(m25)
journal["mrv_2025"] = {"lignes": len(m25), "imo_uniques": int(m25["imo"].nunique()), "plausibles": int(ok.sum())}
ref = m25[ok].drop_duplicates("imo", keep=False)
pred = M.predire_transit(pos, nav)
doublons = pred["imo"].duplicated(keep=False)
apparies = pred[~doublons].merge(ref, on="imo", validate="one_to_one")
d = apparies[apparies["milles_transit"] >= MIN_MILLES].reset_index(drop=True)
journal["entonnoir"] = {"navires_avec_positions": int(pos["mmsi"].nunique()), "fiches_avec_imo": int(nav["imo"].notna().sum()),
    "transit_predit_avec_imo": len(pred), "imo_en_double_ais": int(doublons.sum()),
    "transit_au_moins_10_milles": int((pred["milles_transit"] >= MIN_MILLES).sum()), "apparies_mrv": len(apparies), "retenus": len(d)}
it = M.intervals(pos, drop_jumps=False); it = it[(it["sog_kn"] > M.TRANSIT_KN) & (it["dt_h"] > 0)]; saut = M.saut_gps(it)
journal["sauts_gps"] = {"intervalles_transit": len(it), "ecartes": int(saut.sum()), "navires_touches": int(it.loc[saut, "mmsi"].nunique()),
    "milles_avant": it["dist_nm"].sum(), "milles_apres": it.loc[~saut, "dist_nm"].sum()}
b = M.predire_transit(pos, nav, filtrer=False).merge(ref, on="imo"); b = b[b["milles_transit"] >= MIN_MILLES]
journal["sans_filtre_gps"] = M.mesures(b["kg_mille_modele"], b["kg_mille_mer"])
d["erreur_rel"] = d["kg_mille_modele"] / d["kg_mille_mer"] - 1
d["ecart_vitesse"] = d["vitesse_ais_kn"] / d["vitesse_moy_kn"] - 1
d.sort_values("erreur_rel").to_csv(R / "navires_apparies.csv", index=False, float_format="%.4f")

journal["global"] = {**M.mesures(d["kg_mille_modele"], d["kg_mille_mer"]), "ic95": M.bootstrap(d["kg_mille_modele"], d["kg_mille_mer"])}
def bilan(g):
    ic = M.bootstrap(g["kg_mille_modele"], g["kg_mille_mer"])["erreur_abs_mediane"]
    return {**M.mesures(g["kg_mille_modele"], g["kg_mille_mer"]), "ic95_erreur_bas": ic[0], "ic95_erreur_haut": ic[1],
            **M.fourchette(g["kg_mille_modele"], g["kg_mille_mer"])}


# Ce que l'application affiche : lu par maritime_watch/precision.py (groupes d'au moins 8 navires, sinon global)
(R / "precision.json").write_text(json.dumps({
    "periode_ais_utc": [str(pos["ts_utc"].min()), str(pos["ts_utc"].max())], "annee_mrv": 2025, "min_navires": 8, "min_milles": MIN_MILLES,
    "global": bilan(d), "effectifs": d["categorie"].value_counts().to_dict(),
    "categories": {k: bilan(g) for k, g in d.groupby("categorie") if len(g) >= 8},
    "types_mrv": {k: bilan(g) for k, g in d.groupby("type_mrv") if len(g) >= 8}},
    ensure_ascii=False, indent=1, default=float), encoding="utf-8")
journal["global_contre_intensite_publiee"] = M.mesures(d["kg_mille_modele"], d["kg_mille_publie"])
for cle in ("type_mrv", "categorie"):
    t = pd.DataFrame([{cle: k, **M.mesures(g["kg_mille_modele"], g["kg_mille_mer"]),
                       "facteur_median": (g["kg_mille_mer"] / g["kg_mille_modele"]).median(), "vitesse_ais": g["vitesse_ais_kn"].median(),
                       "vitesse_mrv": g["vitesse_moy_kn"].median(), "trop_petit": len(g) < 8} for k, g in d.groupby(cle)]).sort_values("n", ascending=False)
    t.to_csv(R / f"erreurs_par_{cle}.csv", index=False, float_format="%.3f"); print(t.round(3).to_string(), "\n")

preds, err = validation_croisee(d)
vrai = d["kg_mille_mer"].to_numpy()
lignes = []
for nom, liste in preds.items():
    moy = err[err["methode"] == nom].mean(numeric_only=True)
    ic = M.bootstrap(np.median(liste, axis=0), vrai)      # rééchantillonne les navires, prédictions hors pli
    lignes.append({"methode": nom, "n": len(d), **{k: moy[k] for k in ("erreur_abs_mediane", "biais_median", "part_30")},
                   "ic95_erreur_bas": ic["erreur_abs_mediane"][0], "ic95_erreur_haut": ic["erreur_abs_mediane"][1],
                   "ic95_part30_bas": ic["part_30"][0], "ic95_part30_haut": ic["part_30"][1]})
cv = pd.DataFrame(lignes); cv.to_csv(R / "validation_croisee.csv", index=False, float_format="%.3f"); print(cv.round(3).to_string(), "\n")

# Écarts appariés entre méthodes (mêmes navires) : le gain est-il réel ?
abs_e = {k: np.abs(np.median(v, axis=0) / vrai - 1) for k, v in preds.items()}
t = np.random.default_rng(1).integers(0, len(d), (4000, len(d)))
journal["gains_apparies"] = {f"{a} - {b}": [float(np.median(abs_e[a]) - np.median(abs_e[b])),
        *np.quantile(np.median(abs_e[a][t], axis=1) - np.median(abs_e[b][t], axis=1), [.025, .975]).tolist()]
    for a, b in (("facteur_par_type_mrv", "modele_brut"), ("facteur_par_type_mrv", "naif_mediane_du_type"),
                 ("facteur_par_categorie_ais", "modele_brut"), ("regression_log", "facteur_par_type_mrv"), ("regression_log", "naif_mediane_du_type"))}
f, g = M.facteurs(d, "type_mrv"); journal["facteurs_type_mrv"] = {**f, "global": g}
journal["facteurs_categorie_ais"] = M.facteurs(d, "categorie")[0]

# Diagnostic 1 : modèle nourri avec la vitesse moyenne ANNUELLE déclarée (plus de navires, pas de biais du jour)
nav2 = nav.dropna(subset=["imo"]).drop_duplicates("imo", keep=False).copy()
nav2["categorie"] = nav2["ship_type"].map(M.category)
x = nav2.merge(ref, on="imo")
x["prof"] = [M.profile(c, l, w) for c, l, w in zip(x["categorie"], x["length_m"], x["width_m"])]
x = x[x["prof"].notna() & (x["categorie"] != "militaire")]
x["p"] = [M.kg_par_mille(p, v) for p, v in zip(x["prof"], x["vitesse_moy_kn"])]
journal["diag_vitesse_annuelle"] = M.mesures(x["p"], x["kg_mille_mer"])
journal["diag_meme_echantillon"] = M.mesures(*(x[x["imo"].isin(d["imo"])][c] for c in ("p", "kg_mille_mer")))
# Diagnostic 2 : le même navire d'une année à l'autre (bruit de la référence elle-même)
s = ref.merge(m24[M.mrv_plausible(m24)].drop_duplicates("imo", keep=False), on="imo", suffixes=("", "_24"))
journal["bruit_mrv_2024_2025_flotte"] = M.mesures(s["kg_mille_mer_24"], s["kg_mille_mer"])
s = s[s["imo"].isin(d["imo"])]; journal["bruit_mrv_2024_2025_echantillon"] = M.mesures(s["kg_mille_mer_24"], s["kg_mille_mer"])
# Diagnostic 3 : sensibilité au seuil de distance ; lien erreur / vitesse
journal["seuil_milles"] = {k: M.mesures(*(apparies[apparies["milles_transit"] >= k][c] for c in ("kg_mille_modele", "kg_mille_mer"))) for k in (5, 10, 25, 50, 100)}
journal["spearman_erreur_vs_ecart_vitesse"] = float(d["erreur_rel"].rank().corr(d["ecart_vitesse"].rank()))
# Diagnostic 4 : les navires offshore dans MRV (le carburant de positionnement dynamique n'est pas publié)
o = m25[m25["type_mrv"] == "Other ship types (Offshore)"]; op = o[(o["heures_mer"] > 100) & (o["co2_t"] > 0)]
th = (op["co2_t"] - op[["co2_quai_t", "co2_port_t"]].max(axis=1).fillna(0)) / op["heures_mer"]
journal["offshore_mrv"] = {"navires": len(o), "carburant_dp_publie": int(o["carburant_dp_t"].notna().sum()), "exploitables": len(op),
    "vitesse_moy_mediane_kn": op["vitesse_moy_kn"].median(), "co2_t_par_h_mer_median": th.median(),
    "part_vitesse_moy_sous_5kn": (op["vitesse_moy_kn"] < 5).mean(), "dans_echantillon": int((d["type_mrv"] == "Other ship types (Offshore)").sum())}
(R / "resume.json").write_text(json.dumps(journal, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
print(json.dumps(journal, ensure_ascii=False, indent=1, default=float))
