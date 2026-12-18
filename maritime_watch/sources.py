"""
Les deux sources publiques du prototype.

- Digitraffic (Finlande, CC BY 4.0, sans compte) : positions AIS en direct et fiches des navires.
- Wikidata (CC0) : année de mise en service et chantier, retrouvés par le numéro IMO.
"""
from datetime import datetime, timezone

import requests

LOCATIONS_URL = "https://meri.digitraffic.fi/api/ais/v1/locations"
VESSELS_URL = "https://meri.digitraffic.fi/api/ais/v1/vessels"
WIKIDATA_URL = "https://query.wikidata.org/sparql"

# Nom d'application générique, sans donnée personnelle (Digitraffic demande l'en-tête Digitraffic-User)
APP_NAME = "maritime-watch-prototype/0.1"
DIGITRAFFIC_HEADERS = {"Digitraffic-User": APP_NAME, "Accept-Encoding": "gzip"}
WIKIDATA_HEADERS = {"User-Agent": f"{APP_NAME} (student project)", "Accept": "application/sparql-results+json"}

SOG_NOT_AVAILABLE = 102.3  # valeur AIS « vitesse inconnue »


def fetch_json(url: str, headers: dict, params: dict | None = None, timeout: int = 30):
    response = requests.get(url, headers=headers, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def parse_locations(data: dict) -> list[dict]:
    """GeoJSON Digitraffic -> une ligne par navire : mmsi, heure UTC, position, vitesse, cap."""
    rows = []
    for feature in data.get("features", []):
        p = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"]
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        sog = p.get("sog")
        cog = p.get("cog")
        rows.append({
            "mmsi": int(feature["mmsi"]),
            # timestampExternal : millisecondes depuis 1970, en UTC
            "ts_utc": datetime.fromtimestamp(p["timestampExternal"] / 1000, tz=timezone.utc)
                              .replace(tzinfo=None, microsecond=0),
            "lat": lat,
            "lon": lon,
            "sog_kn": None if sog is None or sog >= SOG_NOT_AVAILABLE else sog,
            "cog_deg": None if cog is None or cog >= 360 else cog,
            "nav_status": p.get("navStat"),
        })
    return rows


def parse_vessels(data: list[dict]) -> list[dict]:
    """Fiches Digitraffic -> nom, IMO, type, dimensions (A + B = longueur, C + D = largeur)."""
    rows = []
    for v in data:
        length = (v.get("referencePointA") or 0) + (v.get("referencePointB") or 0)
        width = (v.get("referencePointC") or 0) + (v.get("referencePointD") or 0)
        imo = v.get("imo")
        rows.append({
            "mmsi": int(v["mmsi"]),
            "imo": imo if imo and 1_000_000 <= imo <= 9_999_999 else None,  # un IMO a 7 chiffres
            "name": (v.get("name") or "").strip() or None,
            "call_sign": (v.get("callSign") or "").strip() or None,
            "ship_type": v.get("shipType"),
            "length_m": length or None,
            "width_m": width or None,
            "draught_m": v["draught"] / 10 if v.get("draught") else None,  # donné en décimètres
            "destination": (v.get("destination") or "").strip() or None,
        })
    return rows


def wikidata_query(imos: list[int]) -> str:
    values = " ".join(f'"{imo}"' for imo in imos)
    return f"""
SELECT ?imo ?ship ?shipLabel ?inception ?service ?builderLabel WHERE {{
  VALUES ?imo {{ {values} }}
  ?ship wdt:P458 ?imo .
  OPTIONAL {{ ?ship wdt:P571 ?inception }}
  OPTIONAL {{ ?ship wdt:P729 ?service }}
  OPTIONAL {{ ?ship wdt:P176 ?builder }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "fr,en". }}
}}"""


def parse_wikidata(data: dict) -> list[dict]:
    """Réponse SPARQL -> une ligne par IMO, avec la plus ancienne année trouvée (construction ou mise en service)."""
    by_imo = {}
    for b in data["results"]["bindings"]:
        imo = int(b["imo"]["value"])
        dates = [b[k]["value"] for k in ("inception", "service") if k in b]
        years = [int(d[:4]) for d in dates if d[:4].isdigit()]
        row = by_imo.setdefault(imo, {"imo": imo, "qid": b["ship"]["value"].rsplit("/", 1)[-1],
                                      "label": b.get("shipLabel", {}).get("value"),
                                      "build_year": None, "builder": None})
        if years and (row["build_year"] is None or min(years) < row["build_year"]):
            row["build_year"] = min(years)
        if row["builder"] is None and "builderLabel" in b:
            row["builder"] = b["builderLabel"]["value"]
    return list(by_imo.values())


def fetch_locations() -> list[dict]:
    return parse_locations(fetch_json(LOCATIONS_URL, DIGITRAFFIC_HEADERS))


def fetch_vessels() -> list[dict]:
    return parse_vessels(fetch_json(VESSELS_URL, DIGITRAFFIC_HEADERS))


def fetch_build_years(imos: list[int]) -> list[dict]:
    data = fetch_json(WIKIDATA_URL, WIKIDATA_HEADERS, params={"query": wikidata_query(imos)}, timeout=60)
    return parse_wikidata(data)
