"""Télécharge les fichiers publics EU THETIS-MRV (site officiel, sans compte) et les convertit en CSV.
    python validation_mrv/telecharger.py            puis   python validation_mrv/valider.py
Si le réseau bloque : dépose donnees/mrv_2024.xlsx et donnees/mrv_2025.xlsx à la main, puis relance avec --local."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

API = "https://mrv.emsa.europa.eu/api/public-emission-report"
D = Path(__file__).resolve().parent / "donnees"
ANNEES = (2024, 2025)


def convertir(annee):
    import openpyxl
    feuille = openpyxl.load_workbook(D / f"mrv_{annee}.xlsx", read_only=True).worksheets[0]  # « Full ERs »
    with open(D / f"mrv_{annee}_brut.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        n = sum(1 for r in feuille.iter_rows(values_only=True) if w.writerow(["" if v is None else v for v in r]))
    return annee, n


if __name__ == "__main__":
    D.mkdir(exist_ok=True)
    if "--local" not in sys.argv:
        import requests
        for f in requests.get(f"{API}/downloadable-files", timeout=60).json()["results"]:
            if f["reportingPeriod"] in ANNEES:
                r = requests.get(f"{API}/reporting-period-document/binary/{f['reportingPeriod']}/{f['version']}", timeout=180)
                r.raise_for_status()
                (D / f"mrv_{f['reportingPeriod']}.xlsx").write_bytes(r.content)
                print("Téléchargé :", f["fileName"])
    with ProcessPoolExecutor(2) as ex:
        print(list(ex.map(convertir, ANNEES)))
