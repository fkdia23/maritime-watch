"""
Fiche cycle de vie d'un navire, en cinq étapes, et score éco sur 100.

    1. Naissance       : année et chantier (Wikidata), poids lège, CO2 de construction
    2. En service      : carburant, CO2 et SOx observés, projection sur un an, CO2 du cycle de vie
    3. Fin de vie      : matière du navire et toxiques probables selon son année de construction
    4. Démantèlement   : pas encore arrivé pour un navire en service ; enjeux selon la méthode
    5. Seconde vie     : acier récupérable et CO2 évitable (crédit affiché à part, jamais déduit)

Chaque chiffre est un `figure` : valeur, nature, source, et fourchette si l'erreur est mesurée.
"""
from maritime_watch.eco import profile
from maritime_watch.precision import precision
from maritime_watch.references import (ASBESTOS_POSSIBLE_UNTIL, ASBESTOS_PROBABLE_BEFORE, CATEGORY_LABELS, CO2_PER_T_FUEL,
                                       COMPOSITION, HAZARDOUS_SHARE, HOURS_PER_YEAR, PCB_POSSIBLE_BEFORE,
                                       SCORE_AGE_FREE_YEARS, SCORE_AGE_MAX, SCORE_ASBESTOS,
                                       SCORE_INTENSITY_MAX, SCORE_INTENSITY_WEIGHT, SCORE_PCB, SCORE_STOP_WEIGHT, SOURCES,
                                       STEEL_CO2_BLAST_FURNACE, STEEL_CO2_SCRAP_EAF, STEEL_CO2_T_PER_T, category,
                                       figure)


def asbestos_presence(build_year: int | None) -> str | None:
    if build_year is None:
        return None
    if build_year < ASBESTOS_PROBABLE_BEFORE:
        return "probable"
    if build_year <= ASBESTOS_POSSIBLE_UNTIL:
        return "possible"
    return "peu probable"


def toxics(build_year: int | None, ldt_t: float | None) -> list[dict]:
    """Toxiques : présence corrélée à l'année ; quantité seulement quand une part publiée la borne."""
    asbestos = asbestos_presence(build_year)
    pcb = None if build_year is None else ("possible" if build_year < PCB_POSSIBLE_BEFORE else "peu probable")
    upper = (lambda share: figure(ldt_t * share, "t", "estimé", "jain2017") if ldt_t else None)
    rows = [
        {"substance": "Amiante", "presence": asbestos, "max_quantity": upper(COMPOSITION["Minéraux (dont amiante possible)"]),
         "note": "quantité bornée par la part « minéraux »", "source": "solas"},
        {"substance": "PCB", "presence": pcb, "max_quantity": None,
         "note": "non quantifié faute de données publiées", "source": "hypothese"},
        {"substance": "Cuivre", "presence": "probable", "max_quantity": upper(COMPOSITION["Métaux non ferreux (dont cuivre)"]),
         "note": "borné par la part des métaux non ferreux", "source": "jain2017"},
        {"substance": "Hydrocarbures", "presence": "probable", "max_quantity": upper(COMPOSITION["Liquides (hydrocarbures)"]),
         "note": "part « liquides »", "source": "jain2017"},
        {"substance": "Mercure, plomb, cobalt", "presence": "possible", "max_quantity": None,
         "note": "non quantifié faute de données publiées", "source": "jain2017"},
    ]
    return [{**r, "source": SOURCES[r["source"]]} for r in rows]


def profile_score(build_year: int | None, today_year: int) -> dict | None:
    """Profil du navire : 100 − amiante − PCB − âge au-delà de 10 ans."""
    if build_year is None:
        return None
    age = today_year - build_year
    minus_asbestos = SCORE_ASBESTOS[asbestos_presence(build_year)]
    minus_pcb = SCORE_PCB if build_year < PCB_POSSIBLE_BEFORE else 0
    minus_age = min(SCORE_AGE_MAX, max(0, age - SCORE_AGE_FREE_YEARS))
    return {"score": 100 - minus_asbestos - minus_pcb - minus_age,
            "details": [f"amiante {asbestos_presence(build_year)} : −{minus_asbestos}",
                        f"PCB : −{minus_pcb}", f"âge {age} ans : −{minus_age}"]}


def operation_score(eco: dict, category_median_kg_per_nm: float | None) -> dict | None:
    """Exploitation : pénalité pour le temps à l'arrêt moteurs tournants et une intensité CO2 élevée."""
    if not eco or not eco.get("estimable") or eco.get("hours_observed", 0) < 1:
        return None
    minus_stop = round(SCORE_STOP_WEIGHT * eco["stop_share"])
    details = [f"{eco['stop_share']:.0%} du temps à l'arrêt : −{minus_stop}"]
    minus_intensity = 0
    intensity = eco.get("co2_kg_per_nm")
    if category_median_kg_per_nm and intensity == intensity and intensity is not None:
        ratio = intensity / category_median_kg_per_nm
        minus_intensity = round(min(SCORE_INTENSITY_MAX, max(0.0, (ratio - 1) * SCORE_INTENSITY_WEIGHT)))
        details.append(f"intensité CO₂ {ratio:.0%} de la médiane de sa catégorie : −{minus_intensity}")
    else:
        details.append("intensité CO₂ : pas assez de distance ou de navires comparables")
    return {"score": 100 - minus_stop - minus_intensity, "details": details}


def ship_card(vessel: dict, eco: dict | None, category_median_kg_per_nm: float | None, today_year: int) -> dict:
    """Fiche complète d'un navire. `eco` vaut None si le navire n'a pas été vu dans la fenêtre observée."""
    cat = category(vessel.get("ship_type"))
    prof = profile(cat, vessel.get("length_m"), vessel.get("width_m"))
    ldt = prof["ldt_t"] if prof else None
    steel = ldt * COMPOSITION["Acier"] if ldt else None
    year = vessel.get("build_year")
    year = int(year) if year is not None and year == year else None
    age = today_year - year if year else None

    measured = precision(cat)  # vaut pour le CO₂ en transit seulement
    in_transit = eco is not None and eco.get("phase") == "transit"
    construction_co2 = steel * STEEL_CO2_T_PER_T if steel else None
    annual_fuel = annual_co2 = None
    if eco and eco.get("estimable") and eco.get("hours_observed", 0) >= 1:
        # Projection : une année qui ressemblerait aux heures observées (rythme du moment × 8 760 h)
        annual_fuel = eco["fuel_t"] / eco["hours_observed"] * HOURS_PER_YEAR
        annual_co2 = annual_fuel * CO2_PER_T_FUEL
    life_fuel = annual_fuel * age if annual_fuel and age is not None else None
    life_operation_co2 = annual_co2 * age if annual_co2 and age is not None else None
    lifetime_co2 = (construction_co2 + life_operation_co2
                    if construction_co2 and life_operation_co2 is not None else None)

    stages = [
        {"stage": "Naissance", "status": "passée",
         "facts": {"Mise en service": year, "Chantier": vessel.get("builder")},
         "figures": {"Poids lège (LDT)": figure(ldt, "t", "estimé", "hypothese"),
                     "CO₂ de construction": figure(construction_co2, "t CO₂", "estimé", "worldsteel2025")}},
        {"stage": "En service", "status": "en cours" if eco else "signal absent",
         "facts": {"Âge": f"{age} ans" if age is not None else None,
                   "Heures observées": f"{eco['hours_observed']:.1f} h".replace(".", ",") if eco else None},
         "figures": {
             "Carburant observé": figure(eco and eco.get("fuel_t"), "t", "estimé", "omi_ghg4"),
             "CO₂ observé": figure(eco and eco.get("co2_t"), "t CO₂", "estimé", "omi_ghg4"),
             "dont CO₂ en transit": figure(eco and eco.get("co2_transit_t"), "t CO₂", "estimé", "omi_ghg4", measured),
             "SOx observé": figure(eco and eco.get("sox_kg"), "kg", "estimé", "omi_soufre"),
             "Carburant sur un an (si l'année ressemble aux heures observées)": figure(annual_fuel, "t", "corrélé", "omi_ghg4"),
             "CO₂ sur un an (si l'année ressemble aux heures observées)": figure(annual_co2, "t CO₂", "corrélé", "omi_ghg4"),
             "Carburant consommé depuis sa mise en service": figure(life_fuel, "t", "corrélé", "omi_ghg4"),
             "CO₂ d'exploitation depuis sa mise en service": figure(life_operation_co2, "t CO₂", "corrélé", "omi_ghg4"),
             "CO₂ du cycle de vie (construction + années de service)": figure(lifetime_co2, "t CO₂", "estimé", "omi_ghg4"),
         }},
        {"stage": "Fin de vie", "status": "à venir",
         "facts": {},
         "figures": {"Matières dangereuses": figure(ldt * HAZARDOUS_SHARE if ldt else None, "t", "estimé", "jain2017"),
                     **{k: figure(ldt * v if ldt else None, "t", "estimé", "jain2017") for k, v in COMPOSITION.items()}},
         "toxics": toxics(year, ldt)},
        {"stage": "Démantèlement", "status": "à venir",
         "facts": {"Enjeu": "Échouage sur une plage : impacts élevés (santé des ouvriers, mer, sédiments). "
                            "Chantier agréé par l'Union européenne : impacts faibles. "
                            "En 2025, 85 % du tonnage démantelé dans le monde l'a été sur les plages "
                            "du Bangladesh, de l'Inde et du Pakistan (ONG Shipbreaking Platform)."},
         "figures": {}},
        {"stage": "Seconde vie", "status": "à venir",
         "facts": {"Crédit": "affiché à part, jamais déduit du bilan"},
         "figures": {"Acier récupérable": figure(steel, "t", "estimé", "jain2017"),
                     "CO₂ évitable si l'acier est recyclé": figure(
                         steel * (STEEL_CO2_BLAST_FURNACE - STEEL_CO2_SCRAP_EAF) if steel else None,
                         "t CO₂e", "estimé", "worldsteel2025")}},
    ]
    for stage in stages:  # pas de ligne vide dans les faits
        stage["facts"] = {k: v for k, v in stage["facts"].items() if v is not None}

    scores = {"Profil du navire": profile_score(year, today_year),
              "Exploitation": operation_score(eco, category_median_kg_per_nm),
              "Fin de vie": None}  # connue seulement après démantèlement
    available = [s["score"] for s in scores.values() if s]
    name = vessel.get("name") if cat != "plaisance" else None
    return {
        "mmsi": int(vessel["mmsi"]), "imo": vessel.get("imo"), "name": name,
        "category": cat, "category_label": CATEGORY_LABELS[cat],
        "dimensions": {"length_m": vessel.get("length_m"), "width_m": vessel.get("width_m")},
        "wikidata": vessel.get("qid"),
        "estimable": prof is not None,
        "stages": stages,
        "precision": measured,
        "scores": scores,
        "score": round(sum(available) / len(available)) if available else None,  # « données insuffisantes » sinon
        # Les chiffres clés, pour le panneau de la carte
        "kpis": {
            "live": {
                "CO₂ en ce moment": figure(eco and eco.get("co2_now_t_per_h"), "t/h", "estimé", "omi_ghg4",
                                           measured if in_transit else None),
                "CO₂ émis (24 h)": figure(eco and eco.get("co2_t"), "t", "estimé", "omi_ghg4"),
                "dont en transit (24 h)": figure(eco and eco.get("co2_transit_t"), "t", "estimé", "omi_ghg4", measured),
                "Carburant (24 h)": figure(eco and eco.get("fuel_t"), "t", "estimé", "omi_ghg4"),
                "SOx (24 h)": figure(eco and eco.get("sox_kg"), "kg", "estimé", "omi_soufre"),
                "Heures observées (24 h)": figure(eco and eco.get("hours_observed"), "h", "mesuré", "digitraffic"),
                "Distance (24 h)": figure(eco and eco.get("distance_nm"), "milles", "mesuré", "digitraffic"),
                "Temps à l'arrêt (24 h)": figure(100 * eco["stop_share"] if eco and eco.get("stop_share") is not None
                                                  else None, "%", "mesuré", "digitraffic"),
            },
            "life": {
                "Carburant consommé sur sa vie": figure(life_fuel, "t", "corrélé", "omi_ghg4"),
                "CO₂ d'exploitation sur sa vie": figure(life_operation_co2, "t", "corrélé", "omi_ghg4"),
                "CO₂ de construction": figure(construction_co2, "t", "estimé", "worldsteel2025"),
                "CO₂ du cycle de vie": figure(lifetime_co2, "t", "estimé", "omi_ghg4"),
            },
        },
        "age_years": age, "build_year": year, "builder": vessel.get("builder"),
    }
