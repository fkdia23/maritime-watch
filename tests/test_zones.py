"""Zones stratégiques (IMF PortWatch) : lecture des réponses, chiffres d'une zone, base."""
from datetime import date, timedelta

import pandas as pd
import pytest

from maritime_watch import store, zones

SUEZ, MACAO = zones.BY_ID["suez"], zones.BY_ID["macao"]


def test_strait_and_port_answers_get_the_same_columns() -> None:
    strait = {"features": [{"attributes": {"date": "2026-12-13", "n_total": 37, "n_container": 15, "n_dry_bulk": 6,
                                           "n_general_cargo": 3, "n_roro": 2, "n_tanker": 11, "capacity": 1995198}}]}
    port = {"features": [{"attributes": {"date": "2026-12-11", "portcalls": 1, "portcalls_container": 0,
                                         "portcalls_dry_bulk": 0, "portcalls_general_cargo": 0, "portcalls_roro": 0,
                                         "portcalls_tanker": 1}}]}
    s = zones.parse_daily(strait, SUEZ)[0]
    assert s == {"zone_id": "suez", "day": "2026-12-13", "n_total": 37, "capacity_t": 1995198, "n_container": 15,
                 "n_dry_bulk": 6, "n_general_cargo": 3, "n_roro": 2, "n_tanker": 11}
    p = zones.parse_daily(port, MACAO)[0]
    assert p["n_total"] == 1 and p["n_tanker"] == 1 and p["capacity_t"] is None
    with pytest.raises(ValueError):
        zones.parse_daily({"error": {"message": "Invalid query"}}, SUEZ)
    url, params = zones.query(MACAO, date(2025, 11, 1))
    assert "Daily_Ports_Data" in url and "port674" in params["where"] and "DATE '2025-11-01'" in params["where"]


def daily_rows(zone_id: str, end: date, n_days: int, total_now: int, total_year_before: int) -> list[dict]:
    rows = []
    for k in range(n_days):
        day = end - timedelta(days=k)
        total = total_now if k < 200 else total_year_before
        rows.append({"zone_id": zone_id, "day": f"{day:%Y-%m-%d}", "n_total": total, "n_container": total - 10,
                     "n_dry_bulk": 0, "n_general_cargo": 0, "n_roro": 0, "n_tanker": 10, "capacity_t": 1000.0 * total})
    return rows


def test_summary_compares_with_the_same_30_days_a_year_before() -> None:
    days = pd.DataFrame(daily_rows("suez", date(2026, 12, 13), 400, total_now=40, total_year_before=80))
    s = zones.summary(days)
    assert s["last_day"] == "2026-12-13" and s["last_total"] == 40
    assert s["avg_7d"] == 40 and s["avg_30d"] == 40 and s["avg_30d_year_before"] == 80
    assert s["change_pct"] == pytest.approx(-50)            # trafic divisé par deux en un an
    assert s["tanker_share_30d"] == pytest.approx(25)       # 10 pétroliers sur 40
    weekly = s["weekly"]                                     # moyenne par jour de chaque semaine, tout l'historique
    assert 57 <= len(weekly) <= 59 and weekly[0]["n_total"] == 80 and weekly[-1]["n_total"] == 40
    assert weekly[-1]["week"] == "2026-12-07"                # semaine du lundi 7 décembre
    short = zones.summary(days.head(60))                    # moins d'un an d'historique : pas de comparaison
    assert short["change_pct"] is None and "20 jours" in short["change_note"]
    assert zones.summary(days.iloc[0:0]) is None
    tiny = pd.DataFrame(daily_rows("macao", date(2026, 12, 13), 400, total_now=1, total_year_before=2))
    assert zones.summary(tiny)["change_pct"] is None        # 1 navire contre 2 : pas de pourcentage
    assert "trop faible" in zones.summary(tiny)["change_note"]


def test_zone_days_are_upserted_and_purged(tmp_path) -> None:
    db = tmp_path / "z.sqlite"
    store.init_db(db)
    rows = daily_rows("suez", date(2026, 12, 13), 3, 40, 40)
    store.save_zone_daily(rows, db)
    store.save_zone_daily([{**rows[0], "n_total": 41}], db)  # PortWatch corrige un jour récent
    assert store.load_zone_daily("suez", db)["n_total"].tolist() == [40, 40, 41]
    assert store.last_zone_days(db) == {"suez": "2026-12-13"}
    store.purge_zone_daily("2026-12-12", db)
    assert len(store.load_zone_daily(path=db)) == 2
