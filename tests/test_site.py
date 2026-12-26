"""La version en ligne (GitHub Pages) : l'export reprend les réponses de l'API, sans réseau."""
import json
from datetime import timedelta

import api
import build_site
from maritime_watch import collector, store
from maritime_watch.sources import parse_vessels, parse_wikidata
from tests.samples import WIKIDATA, vessel


def test_export_writes_what_the_map_needs(tmp_path, monkeypatch) -> None:
    db = tmp_path / "test.sqlite"
    for name in ("DB", "CACHE_S"):  # export() les change : on les remet après le test
        monkeypatch.setattr(api, name, getattr(api, name))
    monkeypatch.setitem(api._cache, "data", None)
    store.init_db(db)
    now = collector.utcnow()
    store.save_vessels(parse_vessels([vessel(999000001, 80, 236, 38, 18, 30, imo=9194995, name="VALIDE"),
                                      vessel(999000003, 35, 50, 50, 6, 6, name="WARSHIP")]), now, db)
    store.save_wikidata(parse_wikidata(WIKIDATA), [9194995], now, db)
    store.save_positions([{"mmsi": m, "ts_utc": now - timedelta(minutes=60 - k), "lat": 60.0, "lon": 24.0 + k / 100,
                           "sog_kn": 14.0, "cog_deg": 90.0, "nav_status": 0}
                          for m in (999000001, 999000003) for k in range(0, 61, 10)], db)
    collector.update_archive(db)

    out = tmp_path / "_site"
    meta = build_site.export(db, out)
    data = out / "data"

    def read(name: str):
        return json.loads((data / name).read_text(encoding="utf-8"))

    assert "window.MW_STATIC = true" in (out / "index.html").read_text(encoding="utf-8")
    assert (out / ".nojekyll").exists() and meta["n_ships"] == 1 and meta["n_cards"] == 1

    validation = (out / "validation.html").read_text(encoding="utf-8")
    assert 'href="./"' in validation and "{{" not in validation
    assert '"validation.html"' in (out / "index.html").read_text(encoding="utf-8")

    live = read("live.json")["ships"]
    assert [s["mmsi"] for s in live] == [999000001]  # pas de militaire, en ligne non plus
    # Le navigateur recalcule le CO₂ instantané avec le profil et les constantes exportés : même résultat
    ship, prof, c = live[0], live[0]["profile"], meta["constants"]
    load = min(1.0, (ship["sog_kn"] / prof["design_kn"]) ** 3)
    rate = (prof["p_max_kw"] * load * c["sfoc_main_g_kwh"] + prof["aux_kw"] * c["sfoc_aux_g_kwh"]) / 1e6
    assert abs(rate * c["co2_per_t_fuel"] / ship["co2_now_t_per_h"] - 1) < 0.01

    positions = read("positions.json")["ships"]
    assert list(positions) == ["999000001"] and len(positions["999000001"]) == 7
    first, last = positions["999000001"][0], positions["999000001"][-1]
    assert last[0] - first[0] == 3600 and first[1:] == [60.0, 24.0, 14.0, 90.0]

    card = read("ships/999000001.json")
    assert card["eco"]["stages"] and card["archive"]["days"]
    assert not (data / "ships" / "999000003.json").exists()

    assert read("summary.json")["window_start_utc"] and read("timeline.json")["step_min"] == 15
    assert len(read("zones.json")) == 9 and (data / "zones" / "ormuz.json").exists()
    assert set(read("icons.json")) >= {"atlas", "mapping", "legend"}
