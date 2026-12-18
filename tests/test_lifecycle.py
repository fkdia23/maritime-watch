import pytest

from maritime_watch.lifecycle import asbestos_presence, operation_score, ship_card

TANKER = {"mmsi": 999000001, "imo": 9194995, "name": "VALIDE", "ship_type": 80, "length_m": 274, "width_m": 48,
          "build_year": 1999, "builder": "Chantier A", "qid": "Q111"}


def test_asbestos_follows_the_solas_dates() -> None:
    assert [asbestos_presence(y) for y in (2001, 2002, 2011, 2012, None)] == [
        "probable", "possible", "possible", "peu probable", None]


def test_tanker_card_from_construction_to_second_life() -> None:
    card = ship_card(TANKER, eco=None, category_median_kg_per_nm=None, today_year=2026)
    stages = {s["stage"]: s for s in card["stages"]}
    assert list(stages) == ["Naissance", "En service", "Fin de vie", "Démantèlement", "Seconde vie"]
    ldt = 1.8 * 274 * 48
    steel = ldt * 0.846
    birth = stages["Naissance"]["figures"]
    assert birth["Poids lège (LDT)"]["value"] == pytest.approx(ldt, rel=0.01)
    assert birth["CO₂ de construction"]["value"] == pytest.approx(steel * 1.95, rel=0.01)
    assert birth["CO₂ de construction"]["nature"] == "estimé" and "worldsteel" in birth["CO₂ de construction"]["source"]
    credit = stages["Seconde vie"]["figures"]["CO₂ évitable si l'acier est recyclé"]
    assert credit["value"] == pytest.approx(steel * (2.65 - 0.76), rel=0.01)
    assert stages["Fin de vie"]["figures"]["Matières dangereuses"]["value"] == pytest.approx(ldt * 0.0129, rel=0.01)
    toxics = {t["substance"]: t for t in stages["Fin de vie"]["toxics"]}
    assert toxics["Amiante"]["presence"] == "probable" and toxics["PCB"]["max_quantity"] is None
    assert stages["En service"]["status"] == "signal absent"
    # Profil : 100 − amiante probable 25 − PCB 15 − (27 ans − 10) = 43 ; seul sous-score disponible
    assert card["scores"]["Profil du navire"]["score"] == 43
    assert card["scores"]["Exploitation"] is None and card["score"] == 43


def test_unknown_build_year_gives_no_profile_score() -> None:
    card = ship_card({**TANKER, "build_year": None}, eco=None, category_median_kg_per_nm=None, today_year=2026)
    assert card["score"] is None  # « données insuffisantes »


def test_operation_score_penalises_idling_and_high_intensity() -> None:
    eco = {"estimable": True, "hours_observed": 10, "stop_share": 0.5, "co2_kg_per_nm": 140.0}
    assert operation_score(eco, category_median_kg_per_nm=100.0)["score"] == 100 - 20 - 20
    assert operation_score({**eco, "hours_observed": 0.5}, 100.0) is None  # moins d'une heure observée
