"""
Collecteur : tourne en tâche de fond dans l'API.

- toutes les 60 s : dernières positions Digitraffic -> SQLite, puis purge au-delà de 24 h ;
- toutes les 15 min : fiches des navires, puis années de mise en service sur Wikidata pour les IMO nouveaux ;
- toutes les 5 min : archive, un bilan par navire et par jour (gardé, lui, sans limite de durée) ;
- toutes les 6 h : trafic quotidien des zones stratégiques (IMF PortWatch, mis à jour par le FMI avec
  quelques jours de décalage).

Une erreur réseau n'arrête rien : elle est notée dans `STATUS` et on réessaie au tour suivant.
"""
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from maritime_watch import sources, store, zones
from maritime_watch.eco import daily_eco

POLL_S = 60
VESSELS_EVERY_S = 15 * 60
ARCHIVE_EVERY_S = 5 * 60
ZONES_EVERY_S = 6 * 3600
WINDOW_H = 24
WIKIDATA_BATCH = 150     # IMO par requête SPARQL
WIKIDATA_PER_ROUND = 600

STATUS = {"started_utc": None, "last_positions_utc": None, "last_vessels_utc": None, "last_archive_utc": None,
          "last_zones_utc": None, "zones_errors": [], "new_positions": 0, "last_error": None}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def collect_positions(path: Path) -> int:
    now = utcnow()
    since = now - timedelta(hours=WINDOW_H)
    rows = [r for r in sources.fetch_locations() if r["ts_utc"] >= since]
    added = store.save_positions(rows, path)
    store.purge_positions(since, path)
    STATUS.update(last_positions_utc=now.isoformat(), new_positions=added)
    return added


def collect_vessels(path: Path) -> None:
    now = utcnow()
    store.save_vessels(sources.fetch_vessels(), now, path)
    STATUS["last_vessels_utc"] = now.isoformat()
    imos = store.imos_to_check(WIKIDATA_PER_ROUND, path)
    for i in range(0, len(imos), WIKIDATA_BATCH):
        batch = imos[i:i + WIKIDATA_BATCH]
        store.save_wikidata(sources.fetch_build_years(batch), batch, utcnow(), path)
        time.sleep(2)  # être poli avec le service public de Wikidata


def update_archive(path: Path) -> None:
    """Bilan par navire et par jour, calculé sur les positions des dernières 24 h."""
    now = utcnow()
    positions = store.load_positions(now - timedelta(hours=WINDOW_H), path)
    store.save_daily(daily_eco(positions, store.load_vessels(path)), path)
    STATUS["last_archive_utc"] = now.isoformat()


def collect_zones(path: Path) -> None:
    """Trafic des zones stratégiques : un peu plus d'un an la première fois, puis les 10 derniers jours
    (PortWatch corrige parfois les jours récents). Une zone en erreur n'empêche pas les autres."""
    today = utcnow().date()
    known = store.last_zone_days(path)
    errors = []
    for zone in zones.ZONES:
        last = known.get(zone["id"])
        since = date.fromisoformat(last) - timedelta(days=10) if last else today - timedelta(days=zones.DAYS_KEPT)
        try:
            store.save_zone_daily(zones.fetch_daily(zone, since), path)
        except Exception as exc:  # réseau, service en maintenance...
            errors.append(f"{zone['name']} : {exc.__class__.__name__}")
    store.purge_zone_daily(f"{today - timedelta(days=zones.DAYS_KEPT):%Y-%m-%d}", path)
    STATUS["last_zones_utc"] = utcnow().isoformat()
    STATUS["zones_errors"] = errors


def run_forever(path: Path, stop: threading.Event) -> None:
    store.init_db(path)
    STATUS["started_utc"] = utcnow().isoformat()
    next_vessels = next_archive = next_zones = 0.0
    while not stop.is_set():
        try:
            if time.monotonic() >= next_vessels:
                collect_vessels(path)
                next_vessels = time.monotonic() + VESSELS_EVERY_S
            collect_positions(path)
            if time.monotonic() >= next_archive:
                update_archive(path)
                next_archive = time.monotonic() + ARCHIVE_EVERY_S
            if time.monotonic() >= next_zones:
                next_zones = time.monotonic() + ZONES_EVERY_S
                collect_zones(path)
            STATUS["last_error"] = None
        except Exception as exc:  # réseau coupé, service en maintenance...
            STATUS["last_error"] = f"{utcnow():%H:%M:%S} {exc.__class__.__name__} : {exc}"
            print("Collecteur :", STATUS["last_error"])
        stop.wait(POLL_S)


def start(path: Path) -> threading.Event:
    stop = threading.Event()
    threading.Thread(target=run_forever, args=(path, stop), daemon=True, name="collecteur").start()
    return stop
