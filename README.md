# 🌊 Maritime Watch

**Suivre l'empreinte environnementale d'un navire, de sa construction jusqu'à son démantèlement.**

🌐 **Démo en ligne : [fkdia23.github.io/maritime-watch](https://fkdia23.github.io/maritime-watch/)** (la carte, en direct, sans rien installer)

Maritime Watch est un prototype d'éco-responsabilité maritime. Il suit en direct les navires des eaux finlandaises et estime, pour chacun, ce qu'il coûte à l'environnement : carburant, CO₂, soufre, temps passé moteurs tournants à quai. Il établit aussi la fiche de son cycle de vie : âge, matières dangereuses probables, règles européennes de recyclage. Enfin, il montre le trafic quotidien des grands détroits du commerce mondial. Le prototype n'utilise que des données ouvertes.

<p align="center">
  <img src="docs/media/rejeu.gif" alt="Rejeu du trafic entre Helsinki et Tallinn : les navires avancent sur la carte" width="900">
</p>
<p align="center"><sub>Rejeu des 44 dernières minutes de trafic entre Helsinki et Tallinn, une image toutes les 2 minutes. Chaque point est un vrai navire, coloré selon sa phase : bleu en transit, orange en manœuvre, vert à l'arrêt. <a href="docs/media/rejeu.mp4">Version MP4</a>.</sub></p>

---

## 💡 Pourquoi ce projet

Ce dépôt est né de ma curiosité. Je me suis demandé ce que devient un navire quand il ne navigue plus. En cherchant, je suis tombé sur trois reportages qui m'ont marqué :

- **[Dans l'enfer du plus grand cimetière de navires au monde](https://www.youtube.com/watch?v=jwnMbu67eZI&t=751s)** (Investigation, décembre 2021, 25 min). À Alang, en Inde, des « casseurs de bateaux » démantèlent les épaves venues d'Europe, comme le paquebot *France*, dans des conditions que le reportage qualifie de déplorables.
- **[Arrivée fracassante d'un bateau sur son quai de démantèlement en Turquie](https://www.youtube.com/watch?v=ml7L6Ag0Zw4)** (euronews, janvier 2014, 1 min). Un ferry arrive de façon spectaculaire au port d'Aliağa pour y être découpé.
- **[Démantèlement des bateaux de plaisance en fin de vie : sans financement, point de filière](https://www.youtube.com/watch?v=V_47i1-zbZg)** (Actu-Environnement, novembre 2014, 3 min). Faute de financement, les bateaux hors d'usage sont souvent abandonnés, brûlés ou coulés.

Ce que j'en ai retenu :

- **La plupart des navires finissent sur une plage.** En 2025, 85 % du tonnage démantelé dans le monde l'a été par échouage sur les plages du Bangladesh, de l'Inde et du Pakistan (ONG Shipbreaking Platform).
- **Un navire est aussi un stock de matières dangereuses.** Il contient de l'amiante, des PCB, des métaux lourds et des hydrocarbures : environ 1,29 % de son poids à vide (Jain et al., 2017). Pour le ferry VIKING CINDERELLA, construit en 1989, le prototype estime ce stock à environ 230 t, amiante probable (l'incertitude de ce chiffre n'a pas été mesurée).
- **Ce sont les ouvriers et les populations qui vivent autour de ces plages qui en paient le prix.** Sur le sable, sans confinement, ces matières finissent dans la mer, les sédiments et les poumons.
- **Les règles existent, mais elles sont contournées.** Un navire peut, par exemple, changer de pavillon juste avant sa fin de vie pour échapper aux règles européennes.

D'où la question qui a lancé ce projet : **et si l'on pouvait suivre en temps réel ce qu'un navire coûte à l'environnement, de sa construction jusqu'à sa dernière tôle ?**

## 🎯 L'idée, à terme

Ce prototype est une première étape. Voici où je veux aller :

1. **Suivre chaque navire toute sa vie.** Chaque indicateur serait mis à jour en temps réel et archivé jour après jour : carburant, CO₂, soufre, temps à l'arrêt, pavillon, propriétaire, inventaire des matières dangereuses.
2. **Voir venir la fin de vie.** Un vieux navire qui change de pavillon, réduit son activité ou met le cap sur Alang (Inde), Chattogram (Bangladesh) ou Gadani (Pakistan) devrait déclencher une alerte.
3. **Maîtriser l'impact du démantèlement**, surtout dans les pays où les règles en vigueur sont peu appliquées, comme l'Inde ou le Bangladesh. Il s'agit de savoir quels navires y arrivent, avec quelles matières dangereuses à bord, et sous quelle responsabilité.

Les textes existent. Le règlement (UE) n° 1257/2013 impose aux navires sous pavillon européen un chantier agréé par l'Union. La convention de Hong Kong de l'OMI, sur le recyclage des navires, est en vigueur depuis le 26 juin 2025. Mais sans suivi, ces règles restent faciles à éviter. Rendre visible l'histoire complète d'un navire, c'est rendre ce contournement plus difficile.

---

## 🛰️ Ce que fait le prototype aujourd'hui

### 1. Une carte en direct

<table>
  <tr>
    <td><img src="docs/media/carte-baltique.png" alt="Vue d'ensemble : environ 1 000 navires en eaux finlandaises"></td>
    <td><img src="docs/media/carte-port-helsinki.png" alt="Port d'Helsinki : un pictogramme par catégorie de navire"></td>
  </tr>
  <tr>
    <td align="center"><sub>Environ 1 000 navires suivis en eaux finlandaises</sub></td>
    <td align="center"><sub>Port d'Helsinki : un pictogramme par type de navire, et les sillages de la dernière heure</sub></td>
  </tr>
</table>

- **Les positions AIS arrivent chaque minute** depuis Digitraffic. Entre deux signaux, chaque navire continue d'avancer selon son cap et sa vitesse, pendant 5 minutes au plus. Cette position est signalée comme estimée.
- **Un pictogramme par type de navire** : passagers, cargo, pétrolier, remorqueur, service, grande vitesse, plaisance.
- **Deux surlignages de vigilance** : les navires à l'arrêt moteurs tournants, et ceux construits avant 2002, où l'amiante est probable.
- **Un lecteur** rejoue les dernières 24 h. Deux courbes l'accompagnent : le CO₂ de la flotte et le nombre de navires en transit.

### 2. La fiche d'un navire, de sa naissance à son démantèlement

<p align="center">
  <img src="docs/media/fiche.gif" alt="Clic sur un navire : la fiche s'ouvre, puis ses onglets défilent" width="900">
</p>
<p align="center"><sub>Un clic sur le VIKING CINDERELLA ouvre sa fiche : score éco, puis les cinq onglets. <a href="docs/media/fiche.mp4">Version MP4</a>.</sub></p>

<table>
  <tr>
    <td><img src="docs/media/fiche-cycle-de-vie.png" alt="Onglet Cycle de vie"></td>
    <td><img src="docs/media/fiche-bilan-co2.png" alt="Onglet Bilan CO₂"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Cycle de vie</b> : naissance, service, fin de vie, démantèlement, seconde vie</sub></td>
    <td align="center"><sub><b>Bilan CO₂</b> : sur 24 h, puis sur toute la vie du navire</sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/fiche-toxiques.png" alt="Onglet Toxiques"></td>
    <td><img src="docs/media/fiche-fin-de-vie-ue.png" alt="Onglet Fin de vie et UE"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Toxiques</b> : amiante, PCB, métaux, hydrocarbures probables</sub></td>
    <td align="center"><sub><b>Fin de vie & UE</b> : pavillon et règles européennes de recyclage</sub></td>
  </tr>
</table>

Le cinquième onglet, **Archive**, garde le bilan de chaque jour depuis le début du suivi : heures observées, distance, carburant, CO₂, soufre.

### 3. Les zones stratégiques du commerce mondial

<p align="center">
  <img src="docs/media/zones.gif" alt="Vue monde, puis zoom sur le détroit d'Ormuz et sa courbe de trafic" width="900">
</p>
<p align="center"><sub>Vue monde, puis le détroit d'Ormuz : le trafic quotidien sur un an, et la part des pétroliers. <a href="docs/media/zones.mp4">Version MP4</a>.</sub></p>

Neuf passages clés sont suivis : Ormuz, Malacca, le canal de Suez, Bab-el-Mandeb, le Bosphore, le port de Macao, le Pas-de-Calais, Gibraltar et l'Øresund. Pour chacun, le prototype affiche :

- le nombre de navires de commerce par jour, en moyenne sur 7 et 30 jours ;
- l'évolution sur un an et la part des pétroliers ;
- une courbe semaine par semaine.

⚠️ **Ce n'est pas du temps réel.** Aucune source AIS gratuite ne couvre ces zones navire par navire. Les chiffres viennent d'IMF PortWatch, qui publie un total par jour avec environ 5 jours de retard. Chaque écran l'indique.

### 4. Un tableau de bord

<p align="center">
  <img src="docs/media/streamlit-bilan-eco.png" alt="Tableau de bord Streamlit : bilan éco de la flotte" width="900">
</p>

L'interface Streamlit regroupe en quatre onglets le bilan éco de la flotte, la carte, la fiche navire et la méthodologie. L'onglet Méthodologie liste chaque coefficient avec sa source.

---

## 📊 Les KPI éco-responsables

**Règle de rigueur :** chaque chiffre affiche sa **nature** et sa **source**, et une **fourchette** seulement quand l'erreur a été mesurée. La nature est l'une de ces quatre :

- **mesuré** : lu dans l'AIS ;
- **déclaré** : saisi par l'équipage ou lu dans un registre ;
- **estimé** : calculé par un modèle ;
- **corrélé** : extrapolé d'une tendance.

Au survol, la source s'affiche.

| KPI | Ce qu'il dit | Nature | Source |
|---|---|---|---|
| CO₂ en ce moment (t/h) | ce que le navire émet à sa vitesse actuelle | estimé | OMI, 4ᵉ étude GES (2020) |
| Carburant, CO₂, SOx sur 24 h | le bilan de la journée, navire par navire et pour la flotte | estimé | OMI, 4ᵉ étude GES ; plafond de soufre 2020 |
| Temps à l'arrêt moteurs tournants | la part du temps passée à quai ou au mouillage, auxiliaires allumés | mesuré | AIS Digitraffic |
| Distance parcourue | les milles nautiques entre les positions | mesuré | AIS Digitraffic |
| Intensité CO₂ (kg par mille) | comparée à la médiane de la catégorie du navire | estimé | OMI |
| Carburant et CO₂ depuis la mise en service | le rythme observé, prolongé sur l'âge du navire | corrélé | OMI, Wikidata |
| CO₂ de construction | l'acier de la coque | estimé | worldsteel (2025) |
| Matières dangereuses et composition | amiante, PCB, cuivre, hydrocarbures, acier | estimé | Jain et al. (2017), SOLAS II-1/3-5 |
| Pavillon et règles de recyclage | le pays du pavillon, lu dans le MMSI, et ce que l'UE impose | déclaré | UIT (codes MID), règlement (UE) 1257/2013 |
| Acier récupérable et CO₂ évitable | la seconde vie, affichée à part, jamais déduite du bilan | estimé | Jain et al. (2017), worldsteel (2025) |
| Score éco sur 100 | une synthèse indicative : profil du navire, exploitation, fin de vie | indicatif | méthodologie du prototype |
| Trafic des zones stratégiques | navires par jour, évolution sur un an, part des pétroliers | mesuré | IMF PortWatch |

### Le modèle, en bref

- **Phases** : transit au-dessus de 5 nœuds, manœuvre entre 1 et 5 nœuds, arrêt sous 1 nœud. À l'arrêt, les auxiliaires tournent encore, et ils sont comptés.
- **Carburant** = (P_max × (v / v_conception)³ × 190 g/kWh + P_aux × 220 g/kWh) × durée. P_max et P_aux sont estimées à partir de la longueur et de la largeur AIS, avec un profil type par catégorie. Les auxiliaires grandissent avec le navire : une navette de 34 m n'a pas les 2 500 kW d'un grand ferry.
- **CO₂** = carburant × 3,206. **SOx** = carburant × 0,10 % × 2, toute la zone étant une zone de contrôle des émissions (Baltique).
- **Trous de signal** : un intervalle de plus de 30 min sans signal n'est pas compté.
- **Sauts GPS** : un intervalle n'est pas compté non plus si la distance contredit la vitesse déclarée (plus de 1,5 × vitesse × durée + 0,5 mille), ou si la vitesse dépasse 40 nœuds.
- **Données insuffisantes** : sans aucune durée observée, le CO₂ n'est pas estimé. L'écran le dit, au lieu d'afficher 0 t.
- **Poids à vide** (poids lège) = longueur × largeur × coefficient de la catégorie. La composition suit Jain et al. (2017) : 84,6 % d'acier, 1,29 % de matières dangereuses.
- **Toxiques** : l'amiante est probable avant 2002 et possible jusqu'en 2011 (SOLAS). Les PCB, le mercure, le plomb et le cobalt sont signalés comme possibles, mais pas quantifiés.
- **Sur toute la vie** = rythme observé × 8 760 h × âge. C'est une tendance, pas une mesure ; il faut au moins 1 h d'observation et l'année de mise en service.
- **Seconde vie** = acier × (2,65 − 0,76) t CO₂e/t : l'écart entre acier neuf et acier recyclé.

### Le CO₂ est-il juste ? La validation

J'ai comparé le CO₂ par mille en transit de 173 navires à leurs déclarations officielles, [EU THETIS-MRV](https://mrv.emsa.europa.eu/) 2025.

| Catégorie (AIS) | Navires | Erreur médiane | Biais médian | Fourchette (× estimation) |
|---|---|---|---|---|
| Cargo | 115 | 21 % | +11 % | 0,56 à 1,36 |
| Pétrolier / chimiquier | 32 | 26 % | +21 % | 0,57 à 1,16 |
| Passagers | 24 | 107 % | +107 % | 0,30 à 0,74 |
| Ensemble | 173 | 25 % | +18 % | 0,48 à 1,26 |

- **Le modèle est souvent trop haut**, surtout pour les ferries : environ 2 fois le CO₂ déclaré.
- **La fourchette** contient la valeur déclarée d'environ 3 navires sur 4 ou plus (75 à 79 %). Elle n'est affichée que pour le CO₂ en transit.
- **Rien n'est mesuré** à quai, en manœuvre, pour le SOx, ni pour les navires offshore.
- **Une régression fait mieux** (14 % d'erreur médiane en validation croisée), mais elle n'est pas utilisée par l'application.

Détails : page `validation.html` du site, `/validation` en local, et [validation_mrv/](validation_mrv/).

**Le calcul à la main** : [Calcul_Maritime_Watch.pdf](Calcul_Maritime_Watch.pdf) refait ces chiffres pas à pas, du CO₂ d'un seul cargo à la régression sur 173 navires (3 pages).

---

## 🏗️ Comment c'est construit

```mermaid
flowchart LR
  DT["Digitraffic<br/>positions AIS"] -->|chaque minute| C["Collecteur"]
  WD["Wikidata<br/>année, chantier"] -->|toutes les 15 min| C
  PW["IMF PortWatch<br/>zones stratégiques"] -->|toutes les 6 h| C
  C --> DB[("SQLite")]
  DB --> API["API FastAPI"]
  API --> MAP["Carte en direct<br/>MapLibre + deck.gl"]
  API --> ST["Tableau de bord<br/>Streamlit"]
```

- **Python 3.14** : FastAPI pour l'API, Streamlit pour le tableau de bord, pandas pour les calculs, Pillow pour dessiner les pictogrammes.
- **La carte** est une seule page HTML : MapLibre GL pour le fond de carte, deck.gl pour les navires, les sillages et les zones.
- **SQLite** garde les positions 24 h, l'archive quotidienne de chaque navire sans limite, et le trafic des zones sur 400 jours.
- **44 tests**, sans réseau : 37 pour l'application, 7 pour la validation.
- **La version en ligne** : GitHub Actions et GitHub Pages (voir plus bas).

---

## 🌐 La version en ligne (GitHub Pages)

GitHub Pages ne sert que des fichiers : il ne peut faire tourner ni l'API, ni le collecteur, ni Streamlit. La version en ligne partage donc le travail en deux :

```mermaid
flowchart LR
  subgraph GA["GitHub Actions, toutes les 10 minutes"]
    C2["Collecte<br/>Digitraffic, Wikidata, PortWatch"] --> DB2[("SQLite<br/>gardée dans le cache")]
    DB2 --> B["build_site.py<br/>mêmes fonctions que l'API"]
  end
  B -->|"fichiers JSON<br/>bilans, fiches, archives, zones"| GP["GitHub Pages"]
  GP --> NAV["La carte, dans le navigateur"]
  DT2["Digitraffic"] -->|"positions en direct,<br/>chaque minute"| NAV
```

- **Dans le navigateur**, les positions arrivent en direct de Digitraffic, qui autorise ces appels. La carte recalcule le CO₂ instantané de chaque navire, avec le profil et les constantes exportés par le serveur.
- **Toutes les 10 minutes**, GitHub Actions fait un tour de collecte, puis `build_site.py` recalcule tout le reste avec le même code que l'API : bilans sur 24 h, fiches, archives, rejeu, zones. La base SQLite est gardée d'un passage à l'autre dans le cache d'Actions.
- **Ce qui change par rapport au local** :
  - la base reçoit une position toutes les 10 minutes au lieu de chaque minute, donc les sillages et le rejeu sont moins fins ;
  - GitHub peut retarder les tâches planifiées. Un trou de plus de 30 minutes n'est pas compté, et les heures observées le montrent ;
  - le tableau de bord Streamlit n'existe qu'en local.
- **GitHub suspend les tâches planifiées après 60 jours sans activité** sur le dépôt. La carte reste alors en direct, mais les bilans ne sont plus recalculés : il suffit d'un commit, ou de relancer le workflow à la main, pour repartir.

Pour construire le site en local : `.\.venv\Scripts\python build_site.py _site --collect`, puis `python -m http.server -d _site 8090` et http://localhost:8090.

---

## 🚀 Lancer en local

Il faut Python 3.14 et [uv](https://docs.astral.sh/uv/). Sous Windows : `winget install -e --id astral-sh.uv`.

```powershell
uv venv .venv --python 3.14
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python run.py
```

`run.py` démarre :

- le tableau de bord Streamlit sur http://localhost:8501 ;
- la carte en direct, en plein écran, sur http://localhost:8000/carte (pratique pour une présentation) ;
- l'API et sa documentation sur http://localhost:8000/docs ;
- le collecteur, qui interroge Digitraffic chaque minute.

Il ne faut **ni compte ni clé**. Il faut en revanche Internet : pour Digitraffic, mais aussi pour MapLibre et deck.gl (chargés depuis unpkg.com) et pour le fond de carte CARTO. Ctrl+C arrête tout.

Les chiffres grandissent au fil de la collecte. Au bout de quelques minutes, on voit déjà les phases et un CO₂ instantané. Le score d'exploitation, lui, n'apparaît qu'après une heure d'observation d'un navire. **Pour une présentation, lance le prototype une heure avant.**

Pour lancer les deux parties séparément :

```powershell
.\.venv\Scripts\python -m uvicorn api:app --port 8000     # API + collecteur
.\.venv\Scripts\python -m streamlit run ui.py             # tableau de bord
```

Pour lancer les tests :

```powershell
.\.venv\Scripts\python -m pytest -q                       # l'application
.\.venv\Scripts\python -m pytest -q validation_mrv        # la validation du CO₂
```

---

## 🔌 Sources (toutes ouvertes et gratuites)

| Source | Ce qu'elle apporte | Licence |
|---|---|---|
| [Digitraffic](https://www.digitraffic.fi/en/marine-traffic/) (Fintraffic, Finlande) | positions AIS en direct et fiches des navires (type, dimensions, IMO) | CC BY 4.0 : « Source : Fintraffic / digitraffic.fi, licence CC 4.0 BY » |
| [Wikidata](https://query.wikidata.org/) | année de mise en service et chantier, retrouvés par le numéro IMO | CC0 |
| [IMF PortWatch](https://portwatch.imf.org/) (FMI et université d'Oxford) | passages quotidiens dans les détroits et escales dans les ports, par type de navire, calculés à partir de l'AIS. Méthode : Arslanalp, Koepke et Verschuur (2021), IMF Working Paper 21/225 | [conditions du FMI](https://www.imf.org/external/terms.htm) |
| OMI, quatrième étude sur les gaz à effet de serre (2020) | méthode bottom-up, consommations spécifiques, facteurs CO₂ | public |
| OMI, SOLAS règle II-1/3-5 | interdiction de l'amiante (2002, sans exception en 2011) | public |
| Jain, Pruyn et Hopman (2017), *Ocean Engineering* | composition d'un navire, part des matières dangereuses | accès libre |
| worldsteel (2025) | CO₂ de l'acier neuf et de l'acier recyclé | public |
| ONG Shipbreaking Platform (2025) | part du tonnage démantelé par échouage | public |
| UIT, table des codes MID | pavillon, lu dans les 3 premiers chiffres du MMSI | public |
| Règlement (UE) n° 1257/2013 | règles de recyclage selon le pavillon, inventaire des matières dangereuses | EUR-Lex |

**Pourquoi la Finlande ?** C'est la seule source AIS en direct, ouverte et sans compte que j'ai trouvée. aisstream.io a fermé ses inscriptions et s'arrêtera le 31/12/2026, et il n'existe pas de flux AIS gratuit en direct pour la France. J'ai aussi regardé deux sources norvégiennes. Le flux ouvert de Kystverket (licence NLOD) n'a pas répondu depuis mon réseau. Je n'ai pas encore vérifié les conditions de BarentsWatch.

Les images et vidéos de ce README sont des captures du prototype, faites le 18 décembre 2026, avant la validation du CO₂ : certaines montrent encore l'ancienne fourchette de ±30 %. Données : Fintraffic / digitraffic.fi (CC BY 4.0) et IMF PortWatch. Fond de carte © OpenStreetMap, © CARTO.

---

## ⚖️ Limites, en toute transparence

- **Le direct ne couvre que les eaux finlandaises.** Ailleurs, il faudrait de l'AIS satellite, qui est payant.
- **Les émissions sont des estimations, non calibrées.** En transit, l'erreur médiane est de 25 % et les ferries sont environ 2 fois trop hauts. La mesure ne porte que sur un jour, en Baltique.
- **Le filtre des sauts GPS est prudent.** Avec une position toutes les 10 minutes, il écarte aussi quelques départs de quai : ces minutes ne sont pas comptées.
- **Les chiffres « sur toute la vie » sont des projections.** Ils prolongent quelques heures d'observation sur des décennies : ce sont des ordres de grandeur, signalés « corrélé ».
- **Les totaux « 24 h » couvrent les heures déjà collectées.** Tant qu'il y a moins de 24 h de collecte, la carte écrit « depuis HH:MM UTC ».
- **Le trafic des zones stratégiques est quotidien.** Il arrive avec environ 5 jours de retard.
  - PortWatch ne suit pas les Dardanelles : le Bosphore sert d'indicateur pour les détroits turcs.
  - À Macao, les chiffres sont des escales de navires de commerce ; les ferries de passagers ne sont pas comptés.
- **Les chiffres sont montrés tels quels, sans en expliquer la cause.** Par exemple, le trafic d'Ormuz passe d'environ 60 navires par jour à moins de 10 depuis mars 2026.
- **Le score éco est indicatif.** La fin de vie n'est connue qu'après le démantèlement.

## 🛡️ Principes

- Les navires militaires sont exclus par principe.
- Pour la plaisance, le type est affiché, pas le nom.
- Les navires de pêche sont filtrés par Digitraffic à la source.
- Un navire garde sa fiche, avec son cycle de vie, même quand son signal disparaît.
- Les positions sont gardées 24 h puis effacées. L'archive (un bilan par navire et par jour) est gardée sans limite de durée. Un jour déjà archivé n'est jamais remplacé par un bilan plus court.
- La base est un simple fichier local, `data/maritime_watch.sqlite`. Elle n'est pas versionnée.

## 🗺️ Feuille de route

- Corriger le modèle avec EU THETIS-MRV (la comparaison est faite, le modèle n'est pas encore modifié), sur plusieurs jours et plusieurs saisons.
- Suivre l'historique des pavillons et des propriétaires, notamment avec le Paris MoU.
- Importer la liste de l'ONG Shipbreaking Platform et la liste européenne des chantiers agréés, pour un vrai statut de fin de vie.
- Alerter quand un vieux navire change de pavillon ou met le cap sur une plage de démantèlement.
- Suivre les navires un par un dans les zones stratégiques, avec de l'AIS satellite.
- Passer à Airflow et MySQL, puis déployer en ligne.

---

## 🗂️ Arborescence

```
maritime-watch/
├── run.py                     ← lance l'API (et le collecteur) puis le tableau de bord
├── api.py                     ← API FastAPI : /ships/live, /ships/tracks, /ships/at, /eco/summary, /eco/timeline,
│                                 /ships, /ships/{mmsi}/eco, /track, /archive, /map/icons, /zones, /zones/{id},
│                                 /references, /status, /carte, /validation
├── ui.py                      ← tableau de bord Streamlit (4 onglets, thème sombre)
├── static/carte.html          ← la carte en direct (MapLibre + deck.gl), en local comme en ligne
├── static/validation.html     ← gabarit de la page de validation du CO₂
├── build_site.py              ← construit la version en ligne (fichiers JSON + carte)
├── .github/workflows/pages.yml ← collecte et publication sur GitHub Pages, toutes les 10 minutes
├── maritime_watch/
│   ├── references.py          ← tous les coefficients, leurs sources, les catégories de navires
│   ├── sources.py             ← Digitraffic (positions, fiches) et Wikidata (année, chantier)
│   ├── zones.py               ← zones stratégiques et trafic quotidien IMF PortWatch
│   ├── store.py               ← base SQLite
│   ├── collector.py           ← collecte chaque minute ; fiches et Wikidata toutes les 15 min ;
│   │                             archive toutes les 5 min ; zones toutes les 6 h
│   ├── eco.py                 ← phases, carburant, CO₂, SOx, par navire et par jour
│   ├── precision.py           ← erreur mesurée du CO₂ en transit, par catégorie
│   ├── validation_page.py     ← remplit la page de validation avec les résultats
│   ├── lifecycle.py           ← fiche cycle de vie, chiffres clés et score éco
│   ├── flags.py               ← pavillon lu dans le MMSI, règles européennes
│   └── icons.py               ← pictogrammes des catégories (dessinés avec Pillow)
├── validation_mrv/            ← comparaison avec EU THETIS-MRV : scripts, tests, résultats
├── Calcul_Maritime_Watch.pdf  ← le calcul de l'erreur, à la main
├── docs/media/                ← captures et mini-vidéos de ce README
└── tests/                     ← 37 tests, sans réseau
```
