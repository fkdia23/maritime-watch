"""
Version en ligne (GitHub Pages) : la carte, sans serveur.

GitHub Pages ne sert que des fichiers. Ce script fait donc le travail du serveur, une fois par passage :
1. avec --collect, il fait un tour de collecte (fiches, positions, archive, zones), comme le collecteur ;
2. il enregistre en JSON ce que la carte demande à l'API, en appelant les fonctions de api.py :
   les chiffres en ligne sont ainsi calculés exactement comme en local ;
3. il copie la carte en index.html, en mode « statique », et écrit la page validation.html.

Dans le navigateur, la carte lit ces fichiers et prend les positions en direct chez Digitraffic.
GitHub Actions lance ce script toutes les 10 minutes (.github/workflows/pages.yml) ; la base est gardée
d'un passage à l'autre dans le cache d'Actions.

    python build_site.py _site --collect
"""
import argparse
import json
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder

import api
from maritime_watch import collector, store, validation_page, zones
from maritime_watch.eco import with_fuel
from maritime_watch.references import (CO2_PER_T_FUEL, SFOC_AUX_G_KWH, SFOC_MAIN_G_KWH, STOP_KN, TRANSIT_KN)

STATE_FILE = "site-state.json"  # à côté de la base : heure des dernières collectes lentes
VESSELS_EVERY = timedelta(seconds=collector.VESSELS_EVERY_S)
ZONES_EVERY = timedelta(seconds=collector.ZONES_EVERY_S)


def collect(db: Path) -> list[str]:
    """Un tour de collecte. Une étape qui échoue n'empêche pas les autres : on publie ce qu'on a."""
    store.init_db(db)
    state_path = db.parent / STATE_FILE
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    now = collector.utcnow()

    def due(key: str, every: timedelta) -> bool:
        return key not in state or now - datetime.fromisoformat(state[key]) >= every

    steps = []
    if due("vessels", VESSELS_EVERY):  # fiches Digitraffic et années Wikidata : elles changent peu
        steps.append(("vessels", lambda: collector.collect_vessels(db)))
    steps.append(("positions", lambda: collector.collect_positions(db)))
    steps.append(("archive", lambda: collector.update_archive(db)))
    if due("zones", ZONES_EVERY):
        steps.append(("zones", lambda: collector.collect_zones(db)))

    errors = []
    for key, step in steps:
        try:
            step()
            if key in ("vessels", "zones"):
                state[key] = now.isoformat()
        except Exception as exc:  # réseau coupé, service en maintenance...
            errors.append(f"{key} : {exc.__class__.__name__} : {exc}")
    errors += [f"zones : {e}" for e in collector.STATUS.get("zones_errors") or []]
    state_path.write_text(json.dumps(state), encoding="utf-8")
    return errors


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(jsonable_encoder(data), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def compact_positions(positions: pd.DataFrame, keep: set[int]) -> dict:
    """Les positions des 24 h, en tableaux courts : [secondes depuis t0, lat, lon, vitesse, cap] par navire.
    La carte s'en sert pour le rejeu et les sillages."""
    pos = positions[positions["mmsi"].isin(keep)].sort_values(["mmsi", "ts_utc"])
    if pos.empty:
        return {"t0": 0, "ships": {}}
    seconds = (pos["ts_utc"] - pd.Timestamp("1970-01-01")) // pd.Timedelta("1s")
    t0 = int(seconds.min())

    def num(v, digits):
        return None if v is None or v != v else round(float(v), digits)

    ships: dict[str, list] = {}
    for m, s, lat, lon, sog, cog in zip(pos["mmsi"], seconds, pos["lat"], pos["lon"], pos["sog_kn"], pos["cog_deg"]):
        ships.setdefault(str(int(m)), []).append([int(s) - t0, num(lat, 5), num(lon, 5), num(sog, 1), num(cog, 0)])
    return {"t0": t0, "ships": ships}


def export(db: Path, out: Path, errors: list[str] | None = None) -> dict:
    """Écrit le site dans `out` : index.html (la carte), validation.html et data/*.json (les réponses de l'API)."""
    api.DB = db
    api.CACHE_S = 3600  # un seul calcul pour tout l'export
    api._cache.update(at=0.0, data=None)
    store.init_db(db)
    shutil.rmtree(out, ignore_errors=True)
    data_dir = out / "data"
    data_dir.mkdir(parents=True)

    snap = api.snapshot()
    live = api.ships_live()
    profiles = with_fuel(snap["positions"], snap["vessels"])[1] if not snap["positions"].empty else {}
    for ship in live["ships"]:  # ce qu'il faut au navigateur pour recalculer le CO₂ instantané
        prof = profiles.get(ship["mmsi"])
        ship["profile"] = {k: round(prof[k], 2) for k in ("p_max_kw", "aux_kw", "design_kn")} if prof else None
    keep = {s["mmsi"] for s in live["ships"]}

    write(data_dir / "live.json", live)
    write(data_dir / "positions.json", compact_positions(snap["positions"], keep))
    write(data_dir / "summary.json", api.eco_summary())
    write(data_dir / "timeline.json", api.eco_timeline())
    write(data_dir / "icons.json", api.map_icons())
    write(data_dir / "zones.json", api.zones_list())
    for zone in zones.ZONES:
        write(data_dir / "zones" / f"{zone['id']}.json", api.zone_detail(zone["id"]))
    n_cards = 0
    for mmsi in sorted(keep):
        try:
            write(data_dir / "ships" / f"{mmsi}.json", {"eco": api.ship_eco(mmsi), "archive": api.ship_archive(mmsi)})
            n_cards += 1
        except HTTPException:  # pas de fiche Digitraffic : la carte affiche « fiche indisponible »
            pass

    repo = os.environ.get("GITHUB_REPOSITORY")
    meta = {"built_utc": collector.utcnow().isoformat(timespec="seconds"),
            "repo_url": f"https://github.com/{repo}" if repo else None,
            "n_ships": len(keep), "n_cards": n_cards, "errors": errors or [],
            "constants": {"sfoc_main_g_kwh": SFOC_MAIN_G_KWH, "sfoc_aux_g_kwh": SFOC_AUX_G_KWH,
                          "co2_per_t_fuel": CO2_PER_T_FUEL, "stop_kn": STOP_KN, "transit_kn": TRANSIT_KN}}
    write(data_dir / "meta.json", meta)

    page = api.PAGE.read_text(encoding="utf-8")
    assert page.count("</head>") == 1
    (out / "index.html").write_text(page.replace("</head>", "<script>window.MW_STATIC = true;</script>\n</head>"),
                                    encoding="utf-8")
    (out / "validation.html").write_text(validation_page.render("./"), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")  # pas de traitement Jekyll : les fichiers tels quels
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Construit la version en ligne (GitHub Pages) de la carte.")
    parser.add_argument("out", type=Path, help="dossier du site, par exemple _site")
    parser.add_argument("--db", type=Path, default=Path(os.environ.get("MW_DB", store.DB_PATH)))
    parser.add_argument("--collect", action="store_true", help="faire d'abord un tour de collecte")
    args = parser.parse_args()
    errors = collect(args.db) if args.collect else []
    meta = export(args.db, args.out, errors)
    print(f"Site écrit dans {args.out} : {meta['n_ships']} navires, {meta['n_cards']} fiches, à {meta['built_utc']} UTC")
    for e in meta["errors"]:
        print("Attention :", e)


if __name__ == "__main__":
    main()
