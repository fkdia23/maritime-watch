"""
Base SQLite du prototype : un simple fichier, data/maritime_watch.sqlite.

- positions : une ligne par navire et par instant (24 h gardées, purgées ensuite) ;
- vessels   : la fiche de chaque navire, gardée même quand son signal disparaît ;
- wikidata  : année de mise en service et chantier, par numéro IMO (une ligne même si rien n'est trouvé,
              pour ne pas redemander sans cesse) ;
- ship_daily : l'archive, un bilan par navire et par jour, gardé sans limite de durée ;
- zone_daily : trafic quotidien des zones stratégiques (IMF PortWatch), sur un peu plus d'un an.
"""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "maritime_watch.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS positions (
    mmsi INTEGER NOT NULL,
    ts_utc TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    sog_kn REAL,
    cog_deg REAL,
    nav_status INTEGER,
    PRIMARY KEY (mmsi, ts_utc)
);
CREATE INDEX IF NOT EXISTS positions_ts ON positions (ts_utc);

CREATE TABLE IF NOT EXISTS vessels (
    mmsi INTEGER PRIMARY KEY,
    imo INTEGER,
    name TEXT,
    call_sign TEXT,
    ship_type INTEGER,
    length_m REAL,
    width_m REAL,
    draught_m REAL,
    destination TEXT,
    updated_utc TEXT
);

CREATE TABLE IF NOT EXISTS wikidata (
    imo INTEGER PRIMARY KEY,
    qid TEXT,
    label TEXT,
    build_year INTEGER,
    builder TEXT,
    checked_utc TEXT
);

CREATE TABLE IF NOT EXISTS ship_daily (
    mmsi INTEGER NOT NULL,
    day TEXT NOT NULL,
    hours_observed REAL,
    hours_transit REAL,
    hours_manoeuvre REAL,
    hours_stop REAL,
    distance_nm REAL,
    fuel_t REAL,
    co2_t REAL,
    sox_kg REAL,
    n_positions INTEGER,
    first_utc TEXT,
    last_utc TEXT,
    PRIMARY KEY (mmsi, day)
);

CREATE TABLE IF NOT EXISTS zone_daily (
    zone_id TEXT NOT NULL,
    day TEXT NOT NULL,
    n_total INTEGER,
    n_container INTEGER,
    n_dry_bulk INTEGER,
    n_general_cargo INTEGER,
    n_roro INTEGER,
    n_tanker INTEGER,
    capacity_t REAL,
    PRIMARY KEY (zone_id, day)
);
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")  # l'API lit pendant que le collecteur écrit
    return conn


def init_db(path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn:
        conn.executescript(SCHEMA)


def _text(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%d %H:%M:%S")


def save_positions(rows: list[dict], path: Path = DB_PATH) -> int:
    """Ajoute les positions nouvelles ; une position déjà connue (même navire, même instant) est ignorée."""
    with closing(connect(path)) as conn, conn:
        before = conn.total_changes
        conn.executemany(
            """INSERT OR IGNORE INTO positions (mmsi, ts_utc, lat, lon, sog_kn, cog_deg, nav_status)
               VALUES (:mmsi, :ts_utc, :lat, :lon, :sog_kn, :cog_deg, :nav_status)""",
            [{**r, "ts_utc": _text(r["ts_utc"])} for r in rows])
        return conn.total_changes - before


def save_vessels(rows: list[dict], now: datetime, path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn, conn:
        conn.executemany(
            """INSERT INTO vessels (mmsi, imo, name, call_sign, ship_type, length_m, width_m, draught_m,
                                   destination, updated_utc)
               VALUES (:mmsi, :imo, :name, :call_sign, :ship_type, :length_m, :width_m, :draught_m,
                       :destination, :updated_utc)
               ON CONFLICT (mmsi) DO UPDATE SET
                   imo = COALESCE(excluded.imo, imo), name = COALESCE(excluded.name, name),
                   call_sign = excluded.call_sign, ship_type = COALESCE(excluded.ship_type, ship_type),
                   length_m = COALESCE(excluded.length_m, length_m), width_m = COALESCE(excluded.width_m, width_m),
                   draught_m = excluded.draught_m, destination = excluded.destination,
                   updated_utc = excluded.updated_utc""",
            [{**r, "updated_utc": _text(now)} for r in rows])


def save_wikidata(found: list[dict], asked: list[int], now: datetime, path: Path = DB_PATH) -> None:
    """Enregistre ce que Wikidata a trouvé, et une ligne vide pour chaque IMO demandé sans réponse."""
    found_imos = {r["imo"] for r in found}
    empty = [{"imo": imo, "qid": None, "label": None, "build_year": None, "builder": None}
             for imo in asked if imo not in found_imos]
    with closing(connect(path)) as conn, conn:
        conn.executemany(
            """INSERT OR REPLACE INTO wikidata (imo, qid, label, build_year, builder, checked_utc)
               VALUES (:imo, :qid, :label, :build_year, :builder, :checked_utc)""",
            [{**r, "checked_utc": _text(now)} for r in found + empty])


def imos_to_check(limit: int, path: Path = DB_PATH) -> list[int]:
    with closing(connect(path)) as conn:
        rows = conn.execute("""SELECT DISTINCT v.imo FROM vessels v LEFT JOIN wikidata w ON w.imo = v.imo
                               WHERE v.imo IS NOT NULL AND w.imo IS NULL LIMIT ?""", (limit,)).fetchall()
    return [r[0] for r in rows]


def purge_positions(before: datetime, path: Path = DB_PATH) -> int:
    with closing(connect(path)) as conn, conn:
        return conn.execute("DELETE FROM positions WHERE ts_utc < ?", (_text(before),)).rowcount


DAILY_COLUMNS = ["mmsi", "day", "hours_observed", "hours_transit", "hours_manoeuvre", "hours_stop", "distance_nm",
                 "fuel_t", "co2_t", "sox_kg", "n_positions", "first_utc", "last_utc"]


def save_daily(daily: pd.DataFrame, path: Path = DB_PATH) -> None:
    """Met à jour l'archive. Un jour n'est jamais remplacé par une version plus courte : quand les positions
    du matin ont déjà été purgées, le bilan complet calculé plus tôt est gardé."""
    if daily.empty:
        return
    rows = []
    for r in daily[DAILY_COLUMNS].to_dict("records"):
        row = {k: (None if isinstance(v, float) and v != v else v) for k, v in r.items()}  # NaN -> NULL
        row["first_utc"], row["last_utc"] = _text(row["first_utc"]), _text(row["last_utc"])
        rows.append(row)
    columns = ", ".join(DAILY_COLUMNS)
    updates = ", ".join(f"{c} = excluded.{c}" for c in DAILY_COLUMNS[2:])
    with closing(connect(path)) as conn, conn:
        conn.executemany(
            f"""INSERT INTO ship_daily ({columns}) VALUES ({", ".join(":" + c for c in DAILY_COLUMNS)})
                ON CONFLICT (mmsi, day) DO UPDATE SET {updates}
                WHERE excluded.hours_observed >= ship_daily.hours_observed""", rows)


def load_archive(mmsi: int, path: Path = DB_PATH) -> pd.DataFrame:
    with closing(connect(path)) as conn:
        days = pd.read_sql_query("SELECT * FROM ship_daily WHERE mmsi = ? ORDER BY day", conn, params=(mmsi,))
    # Les archives d'avant cette règle notaient 0 t pour un jour sans aucune heure observée
    days.loc[days["hours_observed"] == 0, ["fuel_t", "co2_t", "sox_kg"]] = None
    return days


ZONE_COLUMNS = ["zone_id", "day", "n_total", "n_container", "n_dry_bulk", "n_general_cargo", "n_roro", "n_tanker",
                "capacity_t"]


def save_zone_daily(rows: list[dict], path: Path = DB_PATH) -> None:
    """Ajoute ou met à jour des jours (PortWatch corrige parfois les jours récents)."""
    if not rows:
        return
    updates = ", ".join(f"{c} = excluded.{c}" for c in ZONE_COLUMNS[2:])
    with closing(connect(path)) as conn, conn:
        conn.executemany(
            f"""INSERT INTO zone_daily ({", ".join(ZONE_COLUMNS)}) VALUES ({", ".join(":" + c for c in ZONE_COLUMNS)})
                ON CONFLICT (zone_id, day) DO UPDATE SET {updates}""", rows)


def load_zone_daily(zone_id: str | None = None, path: Path = DB_PATH) -> pd.DataFrame:
    with closing(connect(path)) as conn:
        if zone_id:
            return pd.read_sql_query("SELECT * FROM zone_daily WHERE zone_id = ? ORDER BY day", conn, params=(zone_id,))
        return pd.read_sql_query("SELECT * FROM zone_daily ORDER BY zone_id, day", conn)


def last_zone_days(path: Path = DB_PATH) -> dict[str, str]:
    """Dernier jour connu de chaque zone."""
    with closing(connect(path)) as conn:
        return dict(conn.execute("SELECT zone_id, MAX(day) FROM zone_daily GROUP BY zone_id").fetchall())


def purge_zone_daily(oldest_day: str, path: Path = DB_PATH) -> None:
    with closing(connect(path)) as conn, conn:
        conn.execute("DELETE FROM zone_daily WHERE day < ?", (oldest_day,))


def load_positions(since: datetime, path: Path = DB_PATH) -> pd.DataFrame:
    with closing(connect(path)) as conn:
        df = pd.read_sql_query("SELECT * FROM positions WHERE ts_utc >= ? ORDER BY mmsi, ts_utc", conn,
                               params=(_text(since),))
    df["ts_utc"] = pd.to_datetime(df["ts_utc"])
    return df


def load_vessels(path: Path = DB_PATH) -> pd.DataFrame:
    """Fiches des navires, avec l'année de mise en service et le chantier quand Wikidata les connaît."""
    with closing(connect(path)) as conn:
        return pd.read_sql_query("""SELECT v.*, w.qid, w.build_year, w.builder FROM vessels v
                                    LEFT JOIN wikidata w ON w.imo = v.imo""", conn)


def counts(path: Path = DB_PATH) -> dict:
    with closing(connect(path)) as conn:
        return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in ("positions", "vessels", "wikidata", "ship_daily", "zone_daily")}
