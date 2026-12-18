"""
Pictogrammes des catégories de navires (vue de profil, proue à droite), dessinés avec Pillow.

- `atlas()` : une image avec tous les pictogrammes en blanc, pour la carte (couche IconLayer de pydeck) ;
- `legend_icon(cat)` : le pictogramme sur une pastille, pour la légende et le panneau de détails.
"""
import base64
import io
from functools import lru_cache

from PIL import Image, ImageDraw

CELL = 64     # taille d'un pictogramme dans l'atlas
SCALE = 4     # dessin 4 fois plus grand puis réduit : bords lisses

HULL = ("poly", [(10, 38), (54, 38), (49, 47), (15, 47)])

# Formes en coordonnées 0-64
SHAPES = {
    "passagers": [HULL, ("rect", (15, 30, 50, 38)), ("rect", (19, 23, 45, 30)), ("rect", (36, 15, 42, 23))],
    "cargo": [HULL, ("rect", (13, 29, 20, 38)), ("rect", (21, 29, 28, 38)), ("rect", (29, 29, 36, 38)),
              ("rect", (13, 22, 20, 28)), ("rect", (29, 22, 36, 28)), ("rect", (41, 19, 48, 38))],
    "petrolier": [("poly", [(6, 39), (58, 39), (53, 47), (11, 47)]), ("rect", (10, 35, 44, 37)),
                  ("rect", (46, 26, 54, 39)), ("rect", (49, 20, 52, 26))],
    "remorqueur": [("poly", [(16, 38), (50, 38), (45, 47), (21, 47)]), ("rect", (22, 26, 36, 38)),
                   ("rect", (28, 16, 31, 26)), ("rect", (38, 32, 44, 38))],
    "service": [HULL, ("rect", (22, 29, 40, 38)), ("rect", (30, 17, 32, 29)), ("ellipse", (27, 11, 35, 19))],
    "grande_vitesse": [("poly", [(12, 39), (56, 36), (50, 45), (15, 45)]), ("poly", [(22, 30), (44, 30), (50, 36), (20, 37)]),
                       ("rect", (2, 32, 10, 34)), ("rect", (0, 38, 9, 40))],
    "plaisance": [("poly", [(18, 42), (48, 42), (43, 48), (23, 48)]), ("rect", (32, 10, 34, 42)),
                  ("poly", [(35, 12), (35, 39), (50, 39)]), ("poly", [(31, 18), (31, 39), (20, 39)])],
    "autre": [HULL, ("rect", (24, 29, 40, 38)), ("rect", (28, 22, 36, 29))],
}
CATEGORIES = list(SHAPES)


def _draw(cat: str, color: str, badge: str | None = None, size: int = CELL) -> Image.Image:
    big = CELL * SCALE
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if badge:
        d.ellipse([1 * SCALE, 1 * SCALE, 63 * SCALE, 63 * SCALE], fill=badge)
    for kind, coords in SHAPES[cat]:
        if kind == "poly":
            d.polygon([(x * SCALE, y * SCALE) for x, y in coords], fill=color)
        elif kind == "rect":
            d.rectangle([c * SCALE for c in coords], fill=color)
        else:
            d.ellipse([c * SCALE for c in coords], fill=color)
    return img.resize((size, size), Image.LANCZOS)


def _data_url(img: Image.Image) -> str:
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


@lru_cache
def atlas() -> tuple[str, dict]:
    """Image de tous les pictogrammes (blancs, teintés par la carte) et leur emplacement dans l'image."""
    sheet = Image.new("RGBA", (CELL * len(CATEGORIES), CELL), (0, 0, 0, 0))
    mapping = {}
    for i, cat in enumerate(CATEGORIES):
        sheet.paste(_draw(cat, "white"), (i * CELL, 0))
        mapping[cat] = {"x": i * CELL, "y": 0, "width": CELL, "height": CELL, "mask": True}
    return _data_url(sheet), mapping


@lru_cache
def legend_icon(cat: str, badge: str = "#2f3b4c", size: int = 48) -> str:
    """Pictogramme blanc sur une pastille, en image PNG intégrée (data URL)."""
    return _data_url(_draw(cat if cat in SHAPES else "autre", "white", badge=badge, size=size))
