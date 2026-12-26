"""
Précision du CO₂ estimé, mesurée contre les déclarations EU THETIS-MRV (dossier validation_mrv/).

La mesure porte sur le CO₂ par mille en transit. Elle ne dit rien du CO₂ à quai ou en manœuvre, du SOx,
ni des navires jamais comparés (offshore, remorqueurs, plaisance) : la fourchette globale leur est alors
appliquée par défaut, et le texte affiché le dit.
"""
import json
from pathlib import Path

from maritime_watch.references import CATEGORY_LABELS

RESULTS = Path(__file__).resolve().parent.parent / "validation_mrv" / "resultats"  # versionné avec le code
MEASURED = json.loads((RESULTS / "precision.json").read_text(encoding="utf-8"))
NOT_MEASURED = "Rien n'est mesuré à quai, en manœuvre, ni pour le SOx."


def pct(x: float) -> str:
    return f"{100 * x:.0f}\u00a0%"  # espace insécable


def precision(category: str | None = None) -> dict:
    """Erreur mesurée d'une catégorie AIS si au moins 8 navires ont été comparés, sinon de l'ensemble.
    `ratio_low` et `ratio_high` : bornes des ratios déclaré / estimé, à multiplier par l'estimation."""
    own = MEASURED["categories"].get(category)
    m = own or MEASURED["global"]
    label, n_category = CATEGORY_LABELS.get(category), MEASURED["effectifs"].get(category, 0)
    ships = f"{m['n']} navires « {label} »" if own else f"{m['n']} navires, toutes catégories"
    text = (f"CO₂ par mille en transit comparé aux déclarations EU THETIS-MRV {MEASURED['annee_mrv']} : "
            f"erreur médiane de {pct(m['erreur_abs_mediane'])} sur {ships} ; modèle trop haut pour "
            f"{pct(m['part_surestimee'])} d'entre eux. ")
    if category and not own:
        compared = f"{n_category} seulement" if n_category else "aucun"
        text += f"Navires « {label} » comparés : {compared}. Fourchette de l'ensemble, sans garantie ici. "
    if category:
        text += f"La fourchette en transit contient la valeur déclarée de {pct(m['part_couverte'])} des navires comparés"
        text += ", mais elle est entièrement sous l'estimation. " if m["ratio_haut"] < 1 else ". "
    return {"n": m["n"], "own_category": own is not None, "median_error": m["erreur_abs_mediane"],
            "ratio_low": m["ratio_bas"], "ratio_high": m["ratio_haut"], "coverage": m["part_couverte"],
            "text": text + NOT_MEASURED}


def methodology_rows() -> list[dict]:
    """Les erreurs mesurées, pour la page Méthodologie."""
    source = f"EU THETIS-MRV {MEASURED['annee_mrv']} (mrv.emsa.europa.eu), voir la page Validation"
    groups = [("ensemble", MEASURED["global"])] + [(CATEGORY_LABELS[k], m) for k, m in MEASURED["categories"].items()]
    rows = [{"element": f"Erreur du CO₂ par mille en transit : {name}",
             "valeur": f"{pct(m['erreur_abs_mediane'])} en médiane sur {m['n']} navires ; fourchette = estimation × "
                       f"{m['ratio_bas']:.2f} à {m['ratio_haut']:.2f}".replace(".", ","),
             "source": source} for name, m in groups]
    return rows + [{"element": "Autres estimations (quai, SOx, matière, cycle de vie)",
                    "valeur": "pas de fourchette : l'incertitude n'a pas été mesurée", "source": "Maritime Watch"}]
