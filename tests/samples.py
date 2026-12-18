"""Échantillons au format réel de Digitraffic et de Wikidata (valeurs fictives, MMSI en 999…)."""


def location(mmsi, lat, lon, sog, ms, cog=90.0):
    return {"mmsi": mmsi, "type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"mmsi": mmsi, "sog": sog, "cog": cog, "navStat": 0, "rot": 0, "posAcc": False,
                           "raim": False, "heading": 90, "timestamp": 3, "timestampExternal": ms}}


def vessel(mmsi, ship_type, a, b, c, d, imo=None, name="TEST"):
    return {"callSign": "XX0X", "destination": "FIHEL", "draught": 95, "eta": 0, "imo": imo, "mmsi": mmsi,
            "name": name, "posType": 1, "referencePointA": a, "referencePointB": b, "referencePointC": c,
            "referencePointD": d, "shipType": ship_type, "timestamp": 1797466376461}


WIKIDATA = {"results": {"bindings": [
    {"imo": {"value": "9194995"}, "ship": {"value": "http://www.wikidata.org/entity/Q111"},
     "shipLabel": {"value": "Test Tanker"}, "inception": {"value": "2000-06-01T00:00:00Z"},
     "builderLabel": {"value": "Chantier A"}},
    {"imo": {"value": "9194995"}, "ship": {"value": "http://www.wikidata.org/entity/Q111"},
     "shipLabel": {"value": "Test Tanker"}, "service": {"value": "1999-03-01T00:00:00Z"}},
    {"imo": {"value": "9317676"}, "ship": {"value": "http://www.wikidata.org/entity/Q222"},
     "shipLabel": {"value": "Q222"}},
]}}
