"""L'API sur une base SQLite temporaire, sans réseau ni collecteur."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import api
from maritime_watch import collector, store
from maritime_watch.sources import parse_vessels, parse_wikidata
from tests.samples import WIKIDATA, vessel


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "test.sqlite"
    monkeypatch.setattr(api, "DB", db)
    monkeypatch.setenv("MW_COLLECTOR", "0")
    monkeypatch.setitem(api._cache, "data", None)
    store.init_db(db)
    now = collector.utcnow()
    store.save_vessels(parse_vessels([vessel(999000001, 80, 236, 38, 18, 30, imo=9194995, name="VALIDE"),
                                      vessel(999000003, 35, 50, 50, 6, 6, name="WARSHIP")]), now, db)
    store.save_wikidata(parse_wikidata(WIKIDATA), [9194995], now, db)
    store.save_positions([{"mmsi": m, "ts_utc": now - timedelta(minutes=60 - k), "lat": 60.0, "lon": 24.0 + k / 100,
                           "sog_kn": 14.0, "cog_deg": 90.0, "nav_status": 0}
                          for m in (999000001, 999000003) for k in range(0, 61, 10)], db)
    with TestClient(api.app) as c:
        yield c


def test_status_and_live_ships(client) -> None:
    assert client.get("/status").json()["counts"] == {"positions": 14, "vessels": 2, "wikidata": 2, "ship_daily": 0,
                                                       "zone_daily": 0}
    ships = client.get("/ships/live").json()["ships"]
    assert [s["name"] for s in ships] == ["VALIDE"]  # le militaire n'apparaît pas
    assert ships[0]["phase"] == "transit" and ships[0]["co2_now_t_per_h"] > 0
    assert ships[0]["cog_deg"] == 90.0 and ships[0]["fix_age_s"] < 60


def test_tracks_track_and_archive(client) -> None:
    tracks = client.get("/ships/tracks?minutes=90").json()
    assert [t["mmsi"] for t in tracks] == [999000001] and len(tracks[0]["path"]) == 7  # sans le militaire
    track = client.get("/ships/999000001/track").json()
    assert len(track) == 7 and track[0]["phase"] == "transit"
    assert client.get("/ships/999000003/track").json() == []

    assert client.get("/ships/999000001/archive").json() == {"days": [], "totals": None}
    collector.update_archive(api.DB)
    archive = client.get("/ships/999000001/archive").json()
    assert sum(d["hours_observed"] for d in archive["days"]) == pytest.approx(1.0)
    assert archive["totals"]["CO₂ émis depuis le début du suivi"]["value"] > 0
    assert client.get("/ships/999000003/archive").status_code == 404  # militaire


def test_project_extends_the_last_fix_along_the_course() -> None:
    lat, lon, moved = api.project(60.0, 24.0, 12.0, 0.0, 300)   # 12 nœuds plein nord pendant 5 min = 1 mille
    assert moved and lat == pytest.approx(60.0 + 1 / 60) and lon == pytest.approx(24.0)
    assert api.project(60.0, 24.0, 12.0, 0.0, 900)[0] == pytest.approx(lat)  # au-delà de 5 min : on n'avance plus
    assert api.project(60.0, 24.0, 12.0, 0.0, 3600) == (60.0, 24.0, False)  # signal de plus de 30 min : rien
    assert api.project(60.0, 24.0, 0.2, 0.0, 60) == (60.0, 24.0, False)     # à l'arrêt
    assert api.project(60.0, 24.0, 12.0, None, 60) == (60.0, 24.0, False)   # cap inconnu


def test_summary_totals_carry_nature_source_and_measured_precision(client) -> None:
    summary = client.get("/eco/summary").json()
    co2 = summary["totals"]["CO₂"]
    assert co2["low"] is None and co2["high"] is None  # total à quai compris : erreur non mesurée, pas de fourchette
    assert "THETIS-MRV" in summary["precision"]
    assert co2["nature"] == "estimé" and co2["source"]
    assert summary["top"][0]["name"] == "VALIDE"


def test_ship_seen_only_once_says_insufficient_data_not_zero(client) -> None:
    now = collector.utcnow()
    store.save_vessels(parse_vessels([vessel(999000009, 70, 80, 20, 8, 8, name="VU UNE FOIS")]), now, api.DB)
    store.save_positions([{"mmsi": 999000009, "ts_utc": now, "lat": 60.0, "lon": 24.0, "sog_kn": 10.0,
                           "cog_deg": 90.0, "nav_status": 0}], api.DB)
    live = client.get("/ships/999000009/eco").json()["kpis"]["live"]
    assert live["CO₂ émis (24 h)"] is None and live["Distance (24 h)"] is None  # affichés « données insuffisantes »
    assert live["Heures observées (24 h)"]["value"] == 0 and live["CO₂ en ce moment"]["value"] > 0
    assert 999000009 not in [s["mmsi"] for s in client.get("/eco/summary").json()["top"]]
    collector.update_archive(api.DB)
    archive = client.get("/ships/999000009/archive").json()
    assert archive["days"][0]["co2_t"] is None and archive["totals"]["CO₂ émis depuis le début du suivi"] is None


def test_archived_day_without_hours_is_not_zero(tmp_path) -> None:
    from contextlib import closing
    db = tmp_path / "old.sqlite"
    store.init_db(db)
    with closing(store.connect(db)) as conn, conn:  # lignes écrites avant la correction, puis un vrai bilan
        conn.executemany("INSERT INTO ship_daily (mmsi, day, hours_observed, fuel_t, co2_t, sox_kg) VALUES (1, ?, ?, ?, ?, ?)",
                         [("2026-12-17", 0, 0, 0, 0), ("2026-12-18", 2, 0, 0, 0)])
    co2 = store.load_archive(1, db)["co2_t"]
    assert co2.isna().tolist() == [True, False] and co2.iloc[1] == 0  # un vrai zéro reste zéro


def test_ship_card_and_refusals(client) -> None:
    card = client.get("/ships/999000001/eco").json()
    assert card["name"] == "VALIDE" and card["wikidata"] == "Q111"
    assert len(card["stages"]) == 5 and card["position"]["phase"] == "transit"
    assert card["scores"]["Exploitation"]["score"] == 100  # 1 h en transit, jamais à l'arrêt
    life = card["kpis"]["life"]
    assert card["build_year"] == 1999 and card["age_years"] == collector.utcnow().year - 1999  # la plus ancienne date Wikidata
    # Carburant sur la vie = carburant observé par heure × 8 760 h × âge ; nature « corrélé »
    fuel_24h = card["kpis"]["live"]["Carburant (24 h)"]["value"]
    assert life["Carburant consommé sur sa vie"]["value"] == pytest.approx(fuel_24h * 8760 * card["age_years"], rel=0.01)
    assert life["Carburant consommé sur sa vie"]["nature"] == "corrélé"
    assert client.get("/ships/999000003/eco").status_code == 404  # militaire
    assert client.get("/ships/123/eco").status_code == 404
    assert all(r["source"] for r in client.get("/references").json()["coefficients"])


def test_replay_timeline_icons_and_map_page(client) -> None:
    at = client.get("/ships/at?minutes_ago=30").json()["ships"]
    assert [s["mmsi"] for s in at] == [999000001]  # le militaire n'est jamais rejoué
    assert client.get("/ships/at?minutes_ago=600").json()["ships"] == []  # rien 10 h avant
    timeline = client.get("/eco/timeline").json()
    assert timeline["since_utc"] and timeline["step_min"] == 15
    assert all(p["co2_t_per_h"] > 0 and p["moving"] == 1 for p in timeline["points"])  # créneaux complets
    icons_ = client.get("/map/icons").json()
    assert icons_["atlas"].startswith("data:image/png;base64,") and "cargo" in icons_["mapping"]
    page = client.get("/carte")
    assert page.status_code == 200 and "Maritime Watch" in page.text


def test_validation_page_shows_the_result_files(client) -> None:
    from maritime_watch.precision import MEASURED, pct
    page = client.get("/validation")
    assert page.status_code == 200 and "{{" not in page.text and 'href="/carte"' in page.text
    assert f"<b>{MEASURED['global']['n']}</b>" in page.text and pct(MEASURED["global"]["erreur_abs_mediane"]) in page.text
    assert "ce n'est pas le modèle de" in page.text  # la régression est évaluée, pas utilisée


def test_card_says_which_eu_rules_apply(client) -> None:
    card = client.get("/ships/999000001/eco").json()
    assert card["flag"]["country"] is None  # MMSI de test (999…) : pas un code pays
    assert card["eu"]["rules"] and "1257/2013" in card["eu"]["source"]


def test_zones_show_daily_traffic_and_never_claim_real_time(client) -> None:
    from datetime import date
    from tests.test_zones import daily_rows
    listing = client.get("/zones").json()
    assert {z["id"] for z in listing} >= {"ormuz", "malacca", "suez", "bab-el-mandeb", "bosphore", "macao"}
    assert all(z["avg_7d"] is None for z in listing)  # rien en base pour l'instant
    assert client.get("/zones/suez").json()["summary"] is None
    store.save_zone_daily(daily_rows("suez", date(2026, 12, 13), 400, 40, 80), api.DB)
    suez = next(z for z in client.get("/zones").json() if z["id"] == "suez")
    assert suez["avg_7d"] == 40 and suez["change_pct"] == -50
    detail = client.get("/zones/suez").json()
    assert detail["figures"]["Passages le 13/12"]["value"] == 40
    assert "PortWatch" in detail["source"] and detail["word"] == "passages"
    assert "Capacité transportée (moyenne 30 j)" in detail["figures"] and detail["notes"] == {}
    store.save_zone_daily(daily_rows("macao", date(2026, 12, 11), 400, 1, 2), api.DB)
    macao = client.get("/zones/macao").json()        # un port : des escales, pas de capacité, trafic trop faible
    assert macao["word"] == "escales" and "Capacité transportée (moyenne 30 j)" not in macao["figures"]
    assert macao["figures"]["Sur un an (30 derniers jours)"] is None
    assert "trop faible" in macao["notes"]["Sur un an (30 derniers jours)"]
    assert client.get("/zones/atlantide").status_code == 404
