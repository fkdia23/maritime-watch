"""
Tous les chiffres du modèle, avec leur source. La page Méthodologie les affiche tels quels.

Règle de rigueur : chaque chiffre montré dit sa nature, sa fourchette et sa source.
    mesuré  : vient directement de l'AIS (position, vitesse) ;
    déclaré : publié par une source (dimensions AIS, année de mise en service sur Wikidata) ;
    estimé  : calculé avec un modèle et des coefficients publics ou des hypothèses ;
    corrélé : déduit d'une tendance (amiante selon l'année de construction), pas mesuré sur ce navire.
"""



SPREAD = 0.30  # fourchette affichée autour de chaque estimation : ±30 %

SOURCES = {
    "digitraffic": "Source : Fintraffic / digitraffic.fi, licence CC BY 4.0 (positions et fiches AIS, eaux finlandaises)",
    "wikidata": "Wikidata (CC0) : année de mise en service, chantier",
    "omi_ghg4": "OMI, quatrième étude sur les gaz à effet de serre (2020) : méthode bottom-up, SFOC, facteurs CO₂",
    "omi_soufre": "OMI, plafond de soufre 2020 ; zone de contrôle des émissions de la Baltique : 0,10 %",
    "jain2017": "Jain, Pruyn, Hopman (2017), Material flow analysis as a tool to improve ship recycling, Ocean Engineering",
    "solas": "OMI, SOLAS règle II-1/3-5 : amiante interdit dans les nouvelles installations dès 2002, sans exception dès 2011",
    "worldsteel2025": "worldsteel 2025, intensité CO₂ de l'acier selon la filière",
    "ong2025": "ONG Shipbreaking Platform, navires démantelés en 2025",
    "hypothese": "Hypothèse du prototype, à calibrer (par exemple avec EU THETIS-MRV)",
    "itu_mid": "UIT, table des codes pays MID : pavillon lu dans les 3 premiers chiffres du MMSI (déclaré)",
    "ue_1257": "Règlement (UE) n° 1257/2013 relatif au recyclage des navires (EUR-Lex)",
    "portwatch": "IMF PortWatch (portwatch.imf.org) : passages et escales quotidiens des navires de commerce, à partir "
                 "des signaux AIS ; Arslanalp, Koepke et Verschuur (2021), IMF Working Paper 21/225",
}

# --- Exploitation : carburant, CO2, soufre (méthode bottom-up de l'OMI, simplifiée) -------------
TRANSIT_KN = 5.0          # au-dessus : transit
STOP_KN = 1.0             # en dessous : à l'arrêt (les auxiliaires tournent encore, c'est compté)
MAX_GAP_H = 0.5           # plus de 30 min sans signal : rien n'est compté sur l'intervalle
JUMP_SPEED_FACTOR = 1.5   # saut GPS : distance > 1,5 × vitesse déclarée × durée + 0,5 mille...
JUMP_MARGIN_NM = 0.5
JUMP_MAX_KN = 40          # ... ou vitesse déclarée impossible (> 40 nœuds)
SFOC_MAIN_G_KWH = 190     # consommation spécifique du moteur principal
SFOC_AUX_G_KWH = 220      # consommation spécifique des auxiliaires
CO2_PER_T_FUEL = 3.206    # diesel marin : le carburant attendu en zone de contrôle des émissions
SULPHUR_SHARE = 0.001     # 0,10 % de soufre : toute la zone Digitraffic est en Baltique (SECA)
SOX_PER_T_SULPHUR = 2     # SO2 = 2 × masse de soufre (64 / 32)

# --- Matière et toxiques (Jain et al. 2017) -----------------------------------------------------
COMPOSITION = {           # part du poids lège (LDT)
    "Acier": 0.846,
    "Machines": 0.0618,
    "Minéraux (dont amiante possible)": 0.0252,
    "Métaux non ferreux (dont cuivre)": 0.0104,
    "Liquides (hydrocarbures)": 0.0103,
}
HAZARDOUS_SHARE = 0.0129  # matières dangereuses totales : 1,29 % du LDT
ASBESTOS_PROBABLE_BEFORE = 2002   # amiante probable si construit avant 2002
ASBESTOS_POSSIBLE_UNTIL = 2011    # possible jusqu'en 2011, peu probable ensuite
PCB_POSSIBLE_BEFORE = 2000        # hypothèse du prototype

# --- Cycle de vie (worldsteel 2025) --------------------------------------------------------------
STEEL_CO2_T_PER_T = 1.95          # CO2 de l'acier de la coque (moyenne mondiale)
STEEL_CO2_BLAST_FURNACE = 2.65    # acier neuf, haut-fourneau (t CO2e / t)
STEEL_CO2_SCRAP_EAF = 0.76        # acier recyclé, four électrique à ferraille (t CO2e / t)
HOURS_PER_YEAR = 8760

# --- Score éco (sur 100, indicatif) ---------------------------------------------------------------
SCORE_ASBESTOS = {"probable": 25, "possible": 10, "peu probable": 0}
SCORE_PCB = 15
SCORE_AGE_FREE_YEARS = 10         # 1 point par an au-delà de 10 ans
SCORE_AGE_MAX = 25
SCORE_STOP_WEIGHT = 40            # 40 points si le navire passe tout son temps à l'arrêt
SCORE_INTENSITY_WEIGHT = 50       # 10 points par tranche de 20 % au-dessus de la médiane de sa catégorie
SCORE_INTENSITY_MAX = 30

# --- Catégories de navires (code « type » de l'AIS) -------------------------------------------------
CATEGORY_LABELS = {
    "passagers": "Passagers",
    "cargo": "Cargo",
    "petrolier": "Pétrolier / chimiquier",
    "remorqueur": "Remorqueur",
    "service": "Service (pilote, sauvetage, dragage…)",
    "grande_vitesse": "Grande vitesse",
    "plaisance": "Plaisance",
    "militaire": "Militaire",
    "autre": "Autre",
}

# Profil type par catégorie (hypothèses) : puissance de propulsion par m² (longueur × largeur),
# vitesse de conception, puissance des auxiliaires par m², poids lège par m².
# Les auxiliaires (électricité de bord) grandissent avec le navire : une navette de 34 m × 8 m a environ
# 100 kW, un grand ferry de 220 m × 32 m environ 2 500 kW.
# Exemple : un pétrolier de 274 m × 48 m donne 23 700 kW de propulsion, 1 450 kW d'auxiliaires
# et 23 700 t de poids lège.
PROFILES = {
    "passagers":      {"kw_per_m2": 6.5, "design_kn": 20, "aux_kw_per_m2": 0.35, "ldt_per_m2": 2.8},
    "cargo":          {"kw_per_m2": 2.2, "design_kn": 14, "aux_kw_per_m2": 0.11, "ldt_per_m2": 1.6},
    "petrolier":      {"kw_per_m2": 1.8, "design_kn": 14, "aux_kw_per_m2": 0.11, "ldt_per_m2": 1.8},
    "remorqueur":     {"kw_per_m2": 8.0, "design_kn": 12, "aux_kw_per_m2": 0.27, "ldt_per_m2": 1.2},
    "service":        {"kw_per_m2": 4.0, "design_kn": 12, "aux_kw_per_m2": 0.30, "ldt_per_m2": 1.0},
    "grande_vitesse": {"kw_per_m2": 8.0, "design_kn": 30, "aux_kw_per_m2": 0.38, "ldt_per_m2": 0.6},
    "plaisance":      {"kw_per_m2": 3.0, "design_kn": 8,  "aux_kw_per_m2": 0.10, "ldt_per_m2": 0.5},
    "autre":          {"kw_per_m2": 2.5, "design_kn": 12, "aux_kw_per_m2": 0.11, "ldt_per_m2": 1.4},
}


def category(ship_type) -> str:
    """Code « type » de l'AIS (0 à 99) -> catégorie du projet."""
    if ship_type is None or ship_type != ship_type:  # None ou NaN
        return "autre"
    t = int(ship_type)
    if t == 35:
        return "militaire"
    if t in (36, 37):
        return "plaisance"
    if 40 <= t <= 49:
        return "grande_vitesse"
    if t in (31, 32, 52):
        return "remorqueur"
    if t in (33, 50, 51, 53, 54, 55, 58):
        return "service"
    if 60 <= t <= 69:
        return "passagers"
    if 70 <= t <= 79:
        return "cargo"
    if 80 <= t <= 89:
        return "petrolier"
    return "autre"


def figure(value, unit: str, nature: str, source: str, spread: float = SPREAD) -> dict | None:
    """Un chiffre montré à l'utilisateur : valeur, fourchette, unité, nature et source."""
    if value is None or value != value:
        return None
    low, high = value * (1 - spread), value * (1 + spread)
    return {"value": _round(value), "low": _round(low), "high": _round(high),
            "unit": unit, "nature": nature, "source": SOURCES.get(source, source)}


def _round(x: float) -> float:
    """3 chiffres significatifs : 23 712 -> 23 700 ; 0,012 34 -> 0,0123."""
    return float(f"{x:.3g}")


def _fr(x) -> str:
    """3.206 -> « 3,206 » ; 0.001 -> « 0,001 »."""
    return f"{x:g}".replace(".", ",")


def methodology() -> list[dict]:
    """Les coefficients, pour la page Méthodologie."""
    rows = [
        ("Phase « transit »", f"> {TRANSIT_KN:g} nœuds", "omi_ghg4"),
        ("Phase « à l'arrêt »", f"< {STOP_KN:g} nœud (auxiliaires comptés)", "omi_ghg4"),
        ("Trou de signal", f"> {MAX_GAP_H * 60:.0f} min : rien n'est compté", "hypothese"),
        ("Saut GPS", f"distance > {_fr(JUMP_SPEED_FACTOR)} × vitesse × durée + {_fr(JUMP_MARGIN_NM)} mille, "
                     f"ou vitesse > {JUMP_MAX_KN} nœuds : rien n'est compté", "hypothese"),
        ("Puissance de propulsion", "P = P_max × (v / v_conception)³, plafonnée à P_max", "omi_ghg4"),
        ("SFOC moteur principal", f"{SFOC_MAIN_G_KWH} g/kWh", "omi_ghg4"),
        ("SFOC auxiliaires", f"{SFOC_AUX_G_KWH} g/kWh", "omi_ghg4"),
        ("Facteur CO₂ (diesel marin)", f"{_fr(CO2_PER_T_FUEL)} t CO₂ / t", "omi_ghg4"),
        ("Soufre du carburant (Baltique, SECA)", f"{_fr(SULPHUR_SHARE * 100)} %", "omi_soufre"),
        ("SOx", "carburant × soufre × 2", "omi_soufre"),
        ("Poids lège (LDT)", "longueur × largeur × coefficient de la catégorie", "hypothese"),
        ("Matières dangereuses", f"{_fr(HAZARDOUS_SHARE * 100)} % du LDT", "jain2017"),
        *[(f"Composition : {k}", f"{_fr(round(v * 100, 2))} % du LDT", "jain2017") for k, v in COMPOSITION.items()],
        ("Amiante", f"probable avant {ASBESTOS_PROBABLE_BEFORE}, possible jusqu'en {ASBESTOS_POSSIBLE_UNTIL}", "solas"),
        ("PCB", f"possible avant {PCB_POSSIBLE_BEFORE}, non quantifié", "hypothese"),
        ("CO₂ de construction", f"acier de la coque × {_fr(STEEL_CO2_T_PER_T)} t CO₂ / t", "worldsteel2025"),
        ("CO₂ évitable (seconde vie)", f"acier × ({_fr(STEEL_CO2_BLAST_FURNACE)} − {_fr(STEEL_CO2_SCRAP_EAF)}) t CO₂e / t, "
                                       "affiché à part, jamais déduit du bilan", "worldsteel2025"),
        ("Fourchette", f"±{SPREAD * 100:.0f} % autour de chaque estimation", "hypothese"),
    ]
    for key, p in PROFILES.items():
        rows.append((f"Profil {CATEGORY_LABELS[key]}",
                     f"{_fr(p['kw_per_m2'])} kW/m², {p['design_kn']} nœuds, auxiliaires {_fr(p['aux_kw_per_m2'])} kW/m², "
                     f"LDT {_fr(p['ldt_per_m2'])} t/m²", "hypothese"))
    return [{"element": e, "valeur": v, "source": SOURCES[s]} for e, v, s in rows]
