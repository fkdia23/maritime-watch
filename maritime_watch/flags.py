"""
Pavillon d'un navire, lu dans son MMSI : les 3 premiers chiffres sont le code pays (MID) attribué par l'UIT.
C'est un pavillon *déclaré* par le signal AIS, pas vérifié.

Sert à dire si le règlement européen sur le recyclage des navires s'applique (pavillon d'un pays de l'UE).
"""

EU = {
    "Autriche": [203], "Belgique": [205], "Bulgarie": [207], "Chypre": [209, 210, 212], "Croatie": [238],
    "Tchéquie": [270], "Danemark": [219, 220], "Estonie": [276], "Finlande": [230], "France": [226, 227, 228],
    "Allemagne": [211, 218], "Grèce": [237, 239, 240, 241], "Hongrie": [243], "Irlande": [250], "Italie": [247],
    "Lettonie": [275], "Lituanie": [277], "Luxembourg": [253], "Malte": [215, 229, 248, 249, 256],
    "Pays-Bas": [244, 245, 246], "Pologne": [261], "Portugal": [255, 263], "Roumanie": [264], "Slovaquie": [267],
    "Slovénie": [278], "Espagne": [224, 225], "Suède": [265, 266],
}
OTHERS = {
    "Norvège": [257, 258, 259], "Islande": [251], "Royaume-Uni": [232, 233, 234, 235], "Gibraltar": [236],
    "Îles Féroé": [231], "Russie": [273], "Ukraine": [272], "Turquie": [271], "Suisse": [269], "Monaco": [254],
    "Panama": [351, 352, 353, 354, 355, 356, 357, 370, 371, 372, 373], "Libéria": [636, 637],
    "Îles Marshall": [538], "Bahamas": [308, 309, 311], "Antigua-et-Barbuda": [304, 305], "Hong Kong": [477],
    "Singapour": [563, 564, 565, 566], "Chine": [412, 413, 414], "Japon": [431, 432], "Corée du Sud": [440, 441],
    "États-Unis": [338, 366, 367, 368, 369], "Canada": [316], "Belize": [312], "Barbade": [314],
    "Saint-Vincent-et-les-Grenadines": [375, 376, 377], "Saint-Christophe-et-Niévès": [341], "Bermudes": [310],
    "Îles Caïmans": [319], "Îles Cook": [518], "Comores": [616], "Togo": [671], "Sierra Leone": [667],
    "Moldavie": [214], "Géorgie": [213], "Tuvalu": [572], "Vanuatu": [576, 577], "Palaos": [511],
    "Inde": [419], "Bangladesh": [405], "Pakistan": [463], "Émirats arabes unis": [470],
}
MID = {mid: (country, True) for country, mids in EU.items() for mid in mids}
MID.update({mid: (country, False) for country, mids in OTHERS.items() for mid in mids})


def flag(mmsi: int) -> dict:
    """{"mid": 230, "country": "Finlande", "eu": True} ; country None si le code n'est pas dans la liste."""
    text = str(mmsi)
    if len(text) != 9 or text[0] not in "234567":  # un MMSI de navire commence par 2 à 7
        return {"mid": None, "country": None, "eu": None}
    mid = int(text[:3])
    country, eu = MID.get(mid, (None, None))
    return {"mid": mid, "country": country, "eu": eu}


def eu_rules(eu: bool | None) -> list[str]:
    """Ce que le règlement (UE) n° 1257/2013 impose, selon le pavillon."""
    if eu:
        return ["Pavillon de l'UE : le navire devra être démantelé dans un chantier de la liste européenne "
                "(navires de 500 GT et plus).",
                "Il doit avoir à bord un inventaire des matières dangereuses (IHM)."]
    if eu is False:
        return ["Pavillon hors UE : le démantèlement en chantier agréé n'est pas imposé par le droit européen.",
                "Depuis le 31/12/2020, il doit tout de même avoir un inventaire des matières dangereuses (IHM) "
                "lorsqu'il fait escale dans un port de l'UE.",
                "Un changement de pavillon juste avant la fin de vie est une pratique connue pour éviter les règles "
                "européennes (ONG Shipbreaking Platform)."]
    return ["Pavillon non identifié : impossible de dire quelles règles s'appliquent."]
