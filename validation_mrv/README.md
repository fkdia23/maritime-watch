# Validation du CO₂ contre EU THETIS-MRV

**Question :** l'intensité CO₂ estimée par Maritime Watch (kg par mille en transit) ressemble-t-elle à celle que les navires déclarent à l'Union européenne ?

**Réponse :** en partie. Sur 173 navires, l'erreur médiane est de 25 %, mais 59 % seulement des navires sont à moins de 30 % de la valeur déclarée. L'application affichait « ±30 % » partout ; elle affiche maintenant l'erreur mesurée ici (`resultats/precision.json`). Le modèle surestime (biais médian +18 %), surtout les ferries ro-pax (×2,1).

| Méthode (validation croisée par navire, n = 173) | Erreur médiane [IC 95 %] | Biais médian | Dans ±30 % |
|---|---|---|---|
| Modèle actuel | 25 % [21 – 30] | +18 % | 59 % |
| × facteur par type MRV | 20 % [17 – 22] | −1 % | 72 % |
| Référence naïve : médiane du type | 21 % [18 – 25] | 0 % | 67 % |
| Régression log(surface, vitesse, type) | **14 %** [11 – 16] | −1 % | **84 %** |

Le modèle calibré ne fait **pas** mieux que la référence naïve de façon démontrée (écart −0,8 point, IC −5,6 à +2,5). La régression, elle, fait mieux.

## Méthode
- **AIS** : base locale, 24 h (18/12/2026), intervalles de transit (> 5 nœuds), au moins 10 milles.
- **Référence** : MRV 2025 v121 (25/12/2026). En mer = (CO₂ total − CO₂ dans les ports de l'UE) / distance ; distance = CO₂ total / intensité publiée.
- **Sauts GPS** : intervalles écartés si la distance dépasse 1,5 × vitesse × durée + 0,5 mille, ou si la vitesse dépasse 40 nœuds (2 734 sur 129 213). La règle est celle de l'application (`eco.gps_jump`). Distance = vitesse × durée.
- **Validation croisée** : 5 plis, 40 tirages, un navire par ligne. IC : bootstrap sur les navires.

## Limites
Un seul jour, en Baltique ; navires de plus de 5 000 GT surtout ; aucun navire offshore apparié ; vitesse d'un jour comparée à une moyenne annuelle ; groupes de moins de 8 navires non interprétables. Les règles anti-saut ont été affinées après avoir vu des vitesses impossibles (jamais d'après l'erreur) ; sans filtre : 27 % d'erreur, 53 % dans ±30 %, n = 184.

## Refaire
Il faut une base de 24 h dans `data/`. Elle n'est pas versionnée, et le collecteur efface les positions après 24 h : garder une copie de la base.

    python validation_mrv/telecharger.py
    python validation_mrv/valider.py
    python -m pytest validation_mrv/test_validation.py
Dépendances : pandas, numpy, openpyxl, requests, pytest. Résultats dans `resultats/`.
