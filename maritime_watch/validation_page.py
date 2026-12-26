"""Page « validation du CO₂ » : static/validation.html, remplie avec les fichiers de validation_mrv/resultats."""
import csv
import json
import re
from html import escape
from pathlib import Path

from maritime_watch.precision import MEASURED, RESULTS, pct
from maritime_watch.references import CATEGORY_LABELS, TRANSIT_KN

TEMPLATE = Path(__file__).resolve().parent.parent / "static" / "validation.html"
METHODS = {
    "modele_brut": "Modèle de l'application",
    "facteur_global": "Modèle × un facteur unique",
    "facteur_par_categorie_ais": "Modèle × un facteur par catégorie AIS",
    "facteur_par_type_mrv": "Modèle × un facteur par type MRV",
    "naif_mediane_du_type": "Référence simple : médiane du type",
    "regression_log": "Régression (surface, vitesse, type)",
}


def signed(x: float) -> str:
    n = round(100 * x)
    return (f"{n:+d}" if n else "0").replace("-", "−") + "\u00a0%"


def between(low: float, high: float, fmt=pct) -> str:
    return f"{fmt(low)} à {fmt(high)}"


def decimal(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def thousands(x: int) -> str:
    return f"{x:,}".replace(",", "\u202f")


def table_row(cells: list[str], css: str = "") -> str:
    first, *others = cells
    return f'<tr class="{css}"><td>{escape(first)}</td>' + "".join(f'<td class="n">{c}</td>' for c in others) + "</tr>"


def error_cells(m: dict) -> list[str]:
    return [str(m["n"]), f"{pct(m['erreur_abs_mediane'])} [{between(m['ic95_erreur_bas'], m['ic95_erreur_haut'])}]",
            signed(m["biais_median"])]


def render(map_url: str) -> str:
    summary = json.loads((RESULTS / "resume.json").read_text(encoding="utf-8"))
    with open(RESULTS / "validation_croisee.csv", encoding="utf-8", newline="") as f:
        methods = {r["methode"]: {k: float(v) for k, v in r.items() if k != "methode"} for r in csv.DictReader(f)}
    total, ic = MEASURED["global"], summary["global"]["ic95"]
    by_size = lambda groups: sorted(groups.items(), key=lambda kv: -kv[1]["n"])
    categories = [(CATEGORY_LABELS[k], m) for k, m in by_size(MEASURED["categories"])] + [("Ensemble", total)]
    gain, gain_low, gain_high = (-100 * x for x in summary["gains_apparies"]["regression_log - naif_mediane_du_type"])
    start, end = (f"{d[8:10]}/{d[5:7]}/{d[:4]} {d[11:16]}" for d in MEASURED["periode_ais_utc"])
    values = {
        "carte": map_url, "n": total["n"], "transit_kn": f"{TRANSIT_KN:g}", "min_navires": MEASURED["min_navires"],
        "min_milles": MEASURED["min_milles"], "annee": MEASURED["annee_mrv"], "debut": start, "fin": end,
        "erreur": pct(total["erreur_abs_mediane"]), "erreur_ic": between(*ic["erreur_abs_mediane"]),
        "biais": signed(total["biais_median"]), "biais_ic": between(*ic["biais_median"], signed),
        "part30": pct(total["part_30"]), "part30_ic": between(*ic["part_30"]),
        "fois_passagers": f"{1 + MEASURED['categories']['passagers']['biais_median']:.1f}".replace(".", ","),
        "sauts": thousands(summary["sauts_gps"]["ecartes"]), "intervalles": thousands(summary["sauts_gps"]["intervalles_transit"]),
        "erreur_brute": pct(summary["sans_filtre_gps"]["erreur_abs_mediane"]), "n_brut": summary["sans_filtre_gps"]["n"],
        "gain_regression": f"{gain:.0f} points (intervalle à 95 % : {gain_high:.0f} à {gain_low:.0f})",
        "lignes_categories": "\n".join(table_row([name, *error_cells(m), between(m["ratio_bas"], m["ratio_haut"], decimal),
                                                  pct(m["part_couverte"])]) for name, m in categories),
        "lignes_types": "\n".join(table_row([k, *error_cells(m)]) for k, m in by_size(MEASURED["types_mrv"])),
        "lignes_methodes": "\n".join(table_row(
            [label, f"{pct(m['erreur_abs_mediane'])} [{between(m['ic95_erreur_bas'], m['ic95_erreur_haut'])}]",
             signed(m["biais_median"]), pct(m["part_30"])], "used" if key == "modele_brut" else "")
            for key, label in METHODS.items() for m in [methods[key]]),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m[1]]), TEMPLATE.read_text(encoding="utf-8"))
