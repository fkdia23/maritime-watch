from datetime import datetime, timedelta

import pandas as pd
import pytest

from maritime_watch.eco import daily_eco, fleet_eco, fuel_rate_t_per_h, gps_jump, intervals, phase, profile

T0 = datetime(2026, 12, 18, 6, 0)
TANKER = profile("petrolier", 274, 48)  # 23 674 kW, 14 nœuds, auxiliaires 1 447 kW


def track(mmsi, points):
    """points : (minutes après T0, lat, lon, vitesse)."""
    return pd.DataFrame([{"mmsi": mmsi, "ts_utc": T0 + timedelta(minutes=m), "lat": la, "lon": lo, "sog_kn": s,
                          "cog_deg": None, "nav_status": 0} for m, la, lo, s in points])


def vessels(*rows):
    return pd.DataFrame([{"mmsi": m, "imo": None, "name": n, "ship_type": t, "length_m": l, "width_m": w}
                         for m, n, t, l, w in rows])


def test_phases_follow_the_speed_thresholds() -> None:
    assert [phase(v) for v in (12, 5.1, 5, 1, 0.9, None)] == ["transit", "transit", "manœuvre", "manœuvre",
                                                              "arrêt", "inconnue"]


def test_fuel_is_cubic_in_speed_and_auxiliaries_run_when_stopped() -> None:
    assert TANKER["p_max_kw"] == pytest.approx(1.8 * 274 * 48)
    aux = TANKER["aux_kw"]
    assert aux == pytest.approx(0.11 * 274 * 48)  # les auxiliaires grandissent avec le navire
    full = (TANKER["p_max_kw"] * 190 + aux * 220) / 1e6
    assert fuel_rate_t_per_h(TANKER, 14) == pytest.approx(full)
    assert fuel_rate_t_per_h(TANKER, 20) == pytest.approx(full)  # plafonné à la puissance maximale
    assert fuel_rate_t_per_h(TANKER, 7) == pytest.approx((TANKER["p_max_kw"] / 8 * 190 + aux * 220) / 1e6)
    assert fuel_rate_t_per_h(TANKER, 0.3) == pytest.approx(aux * 220 / 1e6)
    small_ferry = profile("passagers", 34, 8)  # navette de port : environ 100 kW, pas 2 500
    assert small_ferry["aux_kw"] == pytest.approx(0.35 * 34 * 8)
    assert profile("cargo", None, 20) is None


def test_gaps_longer_than_30_minutes_are_not_counted() -> None:
    df = intervals(track(1, [(0, 60.0, 24.0, 18), (10, 60.0, 24.1, 18), (60, 60.0, 24.2, 18)]))
    assert df["dt_h"].round(3).tolist() == [round(10 / 60, 3), 0.0, 0.0]
    assert df["dist_nm"].iloc[0] == pytest.approx(3.0, abs=0.1)  # 0,1° de longitude à 60° N ≈ 3 milles


def test_gps_jump_is_not_counted() -> None:
    # 12 nœuds pendant 10 min = 2 milles. Le 3e point est 60 milles plus au nord : l'aller et le retour sont écartés
    normal = [(0, 60.0, 24.0, 12), (10, 60.0 + 2 / 60, 24.0, 12)]
    df = intervals(track(1, [*normal, (20, 61.0, 24.0, 12), (30, 60.1, 24.0, 12), (40, 60.1 + 2 / 60, 24.0, 12)]))
    assert df["dt_h"].tolist() == pytest.approx([1 / 6, 0, 0, 1 / 6, 0])
    assert df["dist_nm"].iloc[[0, 3]].tolist() == pytest.approx([2, 2], abs=0.01)
    raw = intervals(track(1, [*normal, (20, 61.0, 24.0, 12)]), drop_jumps=False)
    assert raw["dist_nm"].iloc[1] > 50  # la validation MRV compte les sauts à partir des intervalles bruts


def test_gps_jump_rule_on_moving_stopped_and_unknown_speed() -> None:
    df = pd.DataFrame({"sog_kn": [12.0, 0.0, 0.0, 90.0, None, None], "dt_h": [0.1] * 6,
                       "dist_nm": [1.2, 0.01, 5.0, 9.0, 3.0, 30.0]})
    # en route, à quai (le GPS bouge de quelques mètres), à quai avec saut, vitesse impossible, vitesse inconnue × 2
    assert gps_jump(df).tolist() == [False, False, True, True, False, True]


def test_ship_without_jump_keeps_exactly_the_same_balance() -> None:
    clean = track(1, [(m, 60.0 + m / 300, 24.0, 12) for m in range(0, 61, 10)])
    jumping = track(2, [(0, 60.0, 24.0, 12), (10, 62.0, 24.0, 12), (20, 62.03, 24.0, 12)])
    pd.testing.assert_frame_equal(intervals(clean), intervals(clean, drop_jumps=False))
    fiches = vessels((1, "A", 70, 100, 20), (2, "B", 70, 100, 20))
    alone, both = fleet_eco(clean, fiches), fleet_eco(pd.concat([clean, jumping]), fiches)
    pd.testing.assert_frame_equal(alone, both[both["mmsi"] == 1])


def test_no_observed_time_gives_no_balance_but_a_true_zero_stays_zero() -> None:
    positions = pd.concat([
        track(1, [(0, 60.0, 24.0, 12)]),                                   # une seule position
        track(2, [(0, 60.0, 24.0, 12), (50, 60.1, 24.0, 12)]),             # un trou de signal
        track(3, [(0, 60.0, 24.0, 12), (10, 63.0, 24.0, 12)]),             # un saut GPS
        track(4, [(0, 60.0, 24.0, float("nan")), (10, 60.01, 24.0, float("nan"))]),        # vitesse inconnue
        track(5, [(0, 60.0, 24.0, 0.0), (10, 60.0, 24.0, 0.0)]),           # 10 min à quai
    ])
    fiches = vessels(*[(m, "X", 70, 100, 20) for m in range(1, 6)])
    fleet, daily = fleet_eco(positions, fiches).set_index("mmsi"), daily_eco(positions, fiches).set_index("mmsi")
    for bilan in (fleet, daily):
        assert bilan.loc[[1, 2, 3, 4], ["fuel_t", "co2_t", "sox_kg"]].isna().all(axis=None)
        assert bilan.loc[[1, 2, 3], "distance_nm"].isna().all() and (bilan.loc[[1, 2, 3, 4], "hours_observed"] == 0).all()
        assert bilan.loc[5, "distance_nm"] == 0 and bilan.loc[5, "co2_t"] > 0  # à quai : zéro mille, mais du CO₂


def test_empty_positions() -> None:
    empty = track(1, [(0, 60.0, 24.0, 12)]).iloc[:0]
    assert intervals(empty).empty and fleet_eco(empty, vessels((1, "A", 70, 100, 20))).empty
    assert daily_eco(empty, vessels((1, "A", 70, 100, 20))).empty


def test_fleet_balance_for_one_hour_at_design_speed() -> None:
    minutes = range(0, 61, 10)
    positions = pd.concat([
        track(1, [(m, 60.0, 24.0 + m / 200, 14) for m in minutes]),   # pétrolier en transit
        track(2, [(m, 60.5, 25.0, 0.2) for m in minutes]),            # yacht au mouillage
        track(3, [(m, 60.8, 26.0, 15) for m in minutes]),             # navire militaire
    ])
    fleet = fleet_eco(positions, vessels((1, "TANKER", 80, 274, 48), (2, "MON YACHT", 37, 15, 4),
                                         (3, "WARSHIP", 35, 100, 12))).set_index("mmsi")
    assert 3 not in fleet.index                       # militaires exclus par principe
    assert pd.isna(fleet.loc[2, "name"])               # plaisance : pas de nom
    tanker = fleet.loc[1]
    fuel = fuel_rate_t_per_h(TANKER, 14) * 1.0
    assert tanker["hours_observed"] == pytest.approx(1.0)
    assert tanker["fuel_t"] == pytest.approx(fuel)
    assert tanker["co2_t"] == pytest.approx(fuel * 3.206)
    assert tanker["sox_kg"] == pytest.approx(fuel * 0.001 * 2 * 1000)
    assert fleet.loc[2, "stop_share"] == 1.0


def test_daily_eco_splits_by_utc_day_and_the_archive_never_shrinks(tmp_path) -> None:
    from maritime_watch import store
    # 23:30 -> 00:30 : une heure à cheval sur deux jours
    start = datetime(2026, 12, 17, 23, 30)
    positions = pd.DataFrame([{"mmsi": 1, "ts_utc": start + timedelta(minutes=10 * k), "lat": 60.0,
                               "lon": 24.0 + k / 100, "sog_kn": 14.0, "cog_deg": 90.0} for k in range(7)])
    vessels = pd.DataFrame([{"mmsi": 1, "ship_type": 70, "length_m": 150.0, "width_m": 25.0}])
    daily = daily_eco(positions, vessels)
    assert list(daily["day"]) == ["2026-12-17", "2026-12-18"]
    assert daily["hours_observed"].sum() == pytest.approx(1.0)
    assert (daily["co2_t"] > 0).all()

    db = tmp_path / "a.sqlite"
    store.init_db(db)
    store.save_daily(daily, db)
    # Plus tard, les positions de la veille ont été purgées : le bilan plus court n'écrase pas le complet
    store.save_daily(daily_eco(positions.iloc[3:], vessels), db)
    archive = store.load_archive(1, db)
    assert archive.loc[archive["day"] == "2026-12-17", "hours_observed"].iloc[0] == pytest.approx(0.5)
