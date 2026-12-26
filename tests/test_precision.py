"""La fourchette affichée vient de la validation contre EU THETIS-MRV, et seulement là où l'erreur est mesurée."""
import pytest

from maritime_watch.lifecycle import ship_card
from maritime_watch.precision import MEASURED, precision
from maritime_watch.references import CATEGORY_LABELS, figure

SHIP = {"mmsi": 999000001, "name": "X", "length_m": 200, "width_m": 30, "build_year": 2005}
ECO = {"estimable": True, "hours_observed": 10, "stop_share": 0.5, "phase": "transit", "co2_now_t_per_h": 2.0,
       "fuel_t": 5.0, "co2_t": 16.0, "co2_transit_t": 14.0, "sox_kg": 10.0, "distance_nm": 100.0}


def live(eco: dict, ship_type: int = 60) -> dict:
    return ship_card({**SHIP, "ship_type": ship_type}, eco, None, 2026)["kpis"]["live"]


def test_own_category_from_8_ships_otherwise_all_ships() -> None:
    for category in CATEGORY_LABELS:
        own = MEASURED["effectifs"].get(category, 0) >= 8
        p = precision(category)
        assert p["own_category"] is own
        assert p["n"] == (MEASURED["effectifs"][category] if own else MEASURED["global"]["n"])
        assert ("sans garantie" in p["text"]) is not own


def test_range_is_the_measured_one_and_only_for_transit() -> None:
    p = precision("passagers")
    co2 = live(ECO)
    for name, value in (("CO₂ en ce moment", 2.0), ("dont en transit (24 h)", 14.0)):
        assert co2[name]["low"] == pytest.approx(value * p["ratio_low"], rel=0.01)
        assert co2[name]["high"] == pytest.approx(value * p["ratio_high"], rel=0.01)
    for name in ("CO₂ émis (24 h)", "Carburant (24 h)", "SOx (24 h)"):  # à quai ou soufre : jamais mesuré
        assert co2[name]["low"] is None and co2[name]["high"] is None
    assert live({**ECO, "phase": "arrêt"})["CO₂ en ce moment"]["low"] is None


def test_figure_without_measured_error_has_no_range() -> None:
    assert figure(100, "t", "estimé", "jain2017")["low"] is None
    assert figure(0, "t", "estimé", "omi_ghg4")["value"] == 0 and figure(None, "t", "estimé", "omi_ghg4") is None
