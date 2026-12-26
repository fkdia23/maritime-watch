"""Tests courts, sans réseau : pytest validation_mrv/test_validation.py"""
import numpy as np
import pandas as pd
import pytest
import mrv as M


def test_intensite_a_la_main():
    # 100 m x 20 m cargo : 4 400 kW et 220 kW ; à 14 nœuds, charge 100 %
    p = M.profile("cargo", 100, 20)
    attendu = (4400 * 190 + 220 * 220) / 1e6 * 3.206 * 1000 / 14
    assert M.kg_par_mille(p, 14) == pytest.approx(attendu)


def test_derivation_mrv():
    d = M.deriver(pd.DataFrame([{"co2_t": 1000., "kg_mille_publie": 100., "co2_quai_t": 80., "co2_port_t": 100., "heures_mer": 1000.}])).iloc[0]
    assert (d["distance_nm"], d["vitesse_moy_kn"], d["kg_mille_mer"]) == pytest.approx((10000, 10, 90))


def test_transit_exclut_arret_et_trou_de_signal():
    t = pd.Timestamp("2026-01-01")
    pos = pd.DataFrame({"mmsi": 1, "lat": [60, 60 + 5/60, 60 + 5/60, 61], "lon": 20.0, "sog_kn": [12., 0., 12., 12.],
        "cog_deg": 0., "nav_status": 0, "ts_utc": [t, t + pd.Timedelta("25min"), t + pd.Timedelta("30min"), t + pd.Timedelta("3h")]})
    nav = pd.DataFrame([{"mmsi": 1, "imo": 1234567, "name": "X", "ship_type": 70, "length_m": 100., "width_m": 20.}])
    r = M.predire_transit(pos, nav).iloc[0]
    assert r["heures_transit"] == pytest.approx(25/60)
    assert r["milles_transit"] == pytest.approx(5, abs=0.02)


def test_mesures():
    m = M.mesures([110, 80, 200], [100, 100, 100])
    assert (m["erreur_abs_mediane"], m["biais_median"], m["part_30"]) == pytest.approx((.2, .1, 2/3))


def test_fourchette():
    f = M.fourchette([100.] * 11, list(range(50, 161, 11)))    # ratios 0,50 à 1,60 : déciles 0,61 et 1,49
    assert (f["ratio_bas"], f["ratio_haut"]) == pytest.approx((.61, 1.49))
    assert f["part_couverte"] == pytest.approx(7 / 11)         # sans le navire testé, déciles 0,698 et 1,402 : 2 sortent de chaque côté
    assert f["part_surestimee"] == pytest.approx(5 / 11)


def test_facteur_petit_groupe_prend_le_global():
    d = pd.DataFrame({"t": ["a"] * 8 + ["b"], "kg_mille_mer": [50.] * 9, "kg_mille_modele": [100.] * 9})
    f, g = M.facteurs(d, "t")
    assert f == {"a": .5} and g == .5


def test_saut_gps():
    it = pd.DataFrame({"sog_kn": [12., 12., 90.], "dt_h": [.1, .1, .1], "dist_nm": [1.2, 30., 9.]})
    assert M.saut_gps(it).tolist() == [False, True, True]
