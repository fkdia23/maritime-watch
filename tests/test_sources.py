from datetime import datetime

from maritime_watch.sources import parse_locations, parse_vessels, parse_wikidata
from tests.samples import WIKIDATA, location, vessel

MS = 1797552474222  # 2026-12-18 00:07:54 UTC


def test_locations_are_decoded_and_unavailable_values_become_null() -> None:
    data = {"type": "FeatureCollection", "features": [
        location(999000001, 60.1, 24.9, 12.3, MS),
        location(999000002, 60.2, 25.0, 102.3, MS, cog=360.0),  # vitesse et cap « non disponibles »
        location(999000003, 95.0, 25.0, 1.0, MS),               # latitude impossible : ignorée
    ]}
    rows = parse_locations(data)
    assert [r["mmsi"] for r in rows] == [999000001, 999000002]
    assert rows[0]["ts_utc"] == datetime(2026, 12, 18, 0, 7, 54)
    assert (rows[0]["lat"], rows[0]["lon"], rows[0]["sog_kn"]) == (60.1, 24.9, 12.3)
    assert (rows[1]["sog_kn"], rows[1]["cog_deg"]) == (None, None)


def test_vessel_dimensions_come_from_the_reference_points() -> None:
    row = parse_vessels([vessel(999000001, 80, 236, 38, 18, 30, imo=9194995, name=" VALIDE ")])[0]
    assert (row["length_m"], row["width_m"], row["draught_m"]) == (274, 48, 9.5)
    assert (row["imo"], row["name"]) == (9194995, "VALIDE")
    unknown = parse_vessels([vessel(999000002, 0, 0, 0, 0, 0, imo=0, name="")])[0]
    assert (unknown["length_m"], unknown["imo"], unknown["name"]) == (None, None, None)


def test_wikidata_keeps_the_oldest_year_per_imo() -> None:
    rows = {r["imo"]: r for r in parse_wikidata(WIKIDATA)}
    assert rows[9194995]["build_year"] == 1999 and rows[9194995]["builder"] == "Chantier A"
    assert rows[9194995]["qid"] == "Q111"
    assert rows[9317676]["build_year"] is None  # navire connu de Wikidata, sans date
