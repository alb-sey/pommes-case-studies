# Jeux de prix horaires de l'électricité

Prix horaires (€/MWh, 8 760 heures) pour la France et ses voisins utiles aux cas (DE, BE, ES, IT, CH, GB),
gelés pour que chaque cas tourne hors ligne (le Parquet du jeu `papier_tyndp` est téléchargé une fois, au premier
appel ; ensuite tout marche hors ligne). Un fichier Parquet par jeu, au format long :

| colonne | contenu |
|---|---|
| `jeu` | nom du jeu (ci-dessous) |
| `scenario` | scénario du jeu (`scenarios.csv` les décrit) |
| `zone` | FR, DE, BE, ES, IT, CH, GB |
| `annee` | année cible (2030…), ou année observée |
| `meteo` | année climatique ou scénario météo (`CY2009`, `WS003`…) |
| `hour` | 0 à 8 759 ; l'heure 0 est la première de l'année (fuseau : champ `heure_0` du datapackage) |
| `price` | €/MWh, arrondi au centime |

`datapackage.json` donne pour chaque jeu sa source, sa licence (pour les jeux du TYNDP : la page qui la donne,
`licence_url`, et la phrase relue, `licence_releve`), l'attribution à reproduire, son empreinte SHA-256, l'année
météo par défaut, les poids des années météo quand ils existent, l'heure 0 et son fuseau quand la source le dit, les
traitements et les artefacts connus. Le lecteur `pommes_cases/prices.py` refuse un fichier dont l'empreinte diffère.

```python
from pommes_cases.prices import load_prices, net_import_prices
p = load_prices("tyndp2026", "NT+", "FR", 2030)            # année météo de plus grand poids
NetImport(name="reseau", resource="electricity", **net_import_prices(p))
```

## Les jeux

| jeu | source | contenu | licence |
|---|---|---|---|
| `tyndp2024` | ENTSO-E & ENTSOG, TYNDP 2024, sorties du modèle de marché (PLEXOS), feuille *Hourly Market Data*, *Marginal Cost* | NT 2030 et 2040 (CY 2009) ; DE et GA 2035, 2040, 2050 (CY 1995, 2008, 2009) ; 7 zones | CC BY 4.0 — « TYNDP 2024 Scenarios » |
| `tyndp2026` | ENTSO-E & ENTSOG, TYNDP 2026, version provisoire du 10/06/2026, *NT+ Time Series Dashboard*, séries `<nœud>_Mgl_Cost` | NT+ 2030, 2035, 2040, 2050, 3 scénarios météo pondérés chacun ; 7 zones | CC BY 4.0 — « TYNDP 2026 Scenarios » |
| `etage1_tyndp2026` | jeu energycommons `etage1-tyndp2026`, version 2026.10.1-draft : modèle POMMES (16 zones) sur les hypothèses du TYNDP 2026 NT+ | 2030, 2035, 2040 ; FR : 2 jeux d'hypothèses × 17 contextes gaz × demande × 3 météos, et 30 années météo au gaz du TYNDP ; voisins : gaz 15, 30, 65 €/MWh et gaz du TYNDP | CC BY 4.0 — R. Girard, MINES Paris – PSL |
| `papier_tyndp` | calculs POMMES de Girard et al. 2026 (article en préparation) : modèle POMMES (16 zones) sur les hypothèses du TYNDP 2026 NT+ | 2030, 2035, 2040 ; base sur 30 années météo (gaz du TYNDP, gaz à 30 €/MWh) ; 22 calculs de leviers d'exploitation imposés au rythme du TYNDP (combinaisons et contrôles, décrits dans `scenarios.csv`) ; 9 variantes de demande à 3 années météo pondérées ; 7 zones ; 1 897 séries | CC BY 4.0 — « Girard et al. 2026 » |
| `fos_sur_mer` | étude POMMES fos-sur-mer (Jodry et al., Energy Policy 2026, [10.1016/j.enpol.2026.115258](https://doi.org/10.1016/j.enpol.2026.115258)), `data/import_hourly*.csv` | FR, 2020, 2030, 2040, 2050, 6 variantes | MIT |
| `historique_stats.csv` | prix day-ahead observés (ENTSO-E Transparency Platform, trous comblés par Energy-Charts) | statistiques annuelles 2019-2025 et monotone en 101 points, FR, DE-LU, BE, ES, IT Nord, CH ; **sans les séries horaires** | statistiques dérivées |

Correspondance des zones : Italie = zone Nord (`ITN1`) dans les jeux TYNDP 2024 et 2026 (nœud unique `IT` en
2050), zone agrégée dans POMMES ; GB = `UK00` (Grande-Bretagne, sans l'Irlande du Nord).

## Artefacts à connaître

Un prix de modèle n'est pas un prix de marché. Ces jeux sont des coûts marginaux (PLEXOS) ou des prix duaux
d'équilibre offre-demande (POMMES) :

- **paliers** : le prix prend peu de valeurs, les coûts variables des filières marginales ;
- **plancher à 0 €/MWh** : quand une énergie fatale est écrêtée, le prix tombe à 0 ; jamais de prix négatif (à un
  artefact numérique près : −0,01 €/MWh en Suisse dans le TYNDP 2026) ;
- **plafond** : une heure où la demande n'est pas servie prend le coût de l'énergie non servie (3 000 €/MWh dans le
  TYNDP 2024, le jeu POMMES et fos-sur-mer ; le TYNDP 2026 n'a pas de plafond fixe : ses heures de défaillance vont
  de 1 000 à 2 864 €/MWh, et le TYNDP 2024 NT 2040 en a 25 à ≈ 2 130 et 17 à 3 000) ;
- **TYNDP 2024** : 364 jours publiés (8 736 h) ; le 31 décembre recopie le 30 ;
- **papier_tyndp** : les variantes résolvent trois années météo pondérées dans un même modèle ; leur dual est
  divisé par le poids de l'année pour revenir en €/MWh ;
- **fos-sur-mer** : l'année météo et le modèle d'origine ne sont pas documentés par l'étude source.

Le cas [`00_prix`](../../00_prix/) les compte et les imprime pour chaque jeu.

## Refaire les jeux

`data/construire_prix.py` refait les jeux depuis leurs sources et met à jour `datapackage.json` et
`scenarios.csv` (dépendances en plus : `pyxlsb`, `openpyxl` ; le paquet
[`tyndp2026`](https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026) pour convertir les tableaux
horaires du TYNDP 2026). Ce qui se refait vraiment depuis une source publique :

| jeu | depuis le clone et le web | ce qui manque |
|---|---|---|
| `tyndp2024` | oui : `--telecharger` lit les classeurs d'ENTSO-E | — |
| `tyndp2026` | à moitié : la version provisoire de juin 2026 peut changer ou disparaître, et les empreintes de ses tableaux sources ne sont pas gardées | les tableaux horaires du brouillon, convertis par `tyndp2026 hourly` |
| `etage1_tyndp2026` | oui : le jeu energycommons est publié, empreinte de chaque fichier source dans le datapackage (`sha256_sources`) | — |
| `fos_sur_mer` | oui, depuis le dépôt de l'étude (adresse et commit dans le datapackage) | — |
| `papier_tyndp` | non : extrait hors du dépôt, des sorties de calcul de l'article (en préparation) | les sorties de calcul |
| `historique_stats.csv` | non : construit depuis une table horaire nettoyée qu'on ne publie pas | chacun refait les séries avec `data/telecharger_historique.py` et son jeton, sans garantie d'obtenir les mêmes heures comblées |


```bash
python data/construire_prix.py tyndp2024 --telecharger      # ≈ 2 Go depuis ENTSO-E, ≈ 15 min de lecture
python data/construire_prix.py tyndp2026 --source <sortie de `tyndp2026 hourly`>
python data/construire_prix.py etage1 --source <etage1-tyndp2026/2026.10.1-draft>
python data/construire_prix.py fos --source <clone de fos-sur-mer>
python data/construire_prix.py historique --source <historique horaire nettoyé>
```

**Lire les scénarios de `papier_tyndp`** (`scenarios.csv`). `base_gtyndp-d1000` et `base_g30-d1000` : le modèle POMMES
sur les hypothèses du TYNDP 2026 NT+, 30 années météo, au gaz du TYNDP ou à 30 €/MWh. Les `levier_*` rapprochent, un à
un, le fonctionnement du modèle de celui du TYNDP : **A** l'eau (lacs et STEP) au rythme hebdomadaire du TYNDP, **C**
les stockages d'hydrogène au rythme hebdomadaire, **T** les turbines à hydrogène plafonnées heure par heure, **S** les
stockages courts de l'Allemagne au rythme journalier, **B** l'électrolyse plafonnée ; les lettres se combinent (`ACT` :
A + C + T). Les lignes « contrôle numérique » (`Dv*`, `*x`) vérifient la méthode de l'article et n'ont pas d'intérêt pour
les cas. Les `variante_*` changent la demande (électricité ± 15 %, variantes High et Low Economy du TYNDP, hydrogène en
retard) sur trois années météo pondérées. Chaque série dit ainsi *quelle* hypothèse de fonctionnement la sépare du TYNDP.

`papier_tyndp` s'extrait hors du dépôt, des sorties des calculs de l'article, et passe par la même fonction
d'écriture (`ecrire_jeu`). Son Parquet (11 Mo) n'est pas dans git : il est hébergé sur le cloud des Mines (partage
energycommons), et le lecteur le télécharge au premier appel (champ `telechargement` du datapackage) dans
`data/prix/`, puis contrôle son empreinte comme pour les autres jeux. Ensuite, tout marche hors ligne. Attribution à reproduire : « Girard et al. 2026 », article en préparation ; sa référence
remplacera cette mention une fois l'article publié.

Sources : TYNDP 2024 https://2024.entsos-tyndp-scenarios.eu/download/ ; TYNDP 2026
https://2026.entsos-tyndp-scenarios.eu/download/ ; jeu POMMES
https://www.energy-alternatives.eu/cas/etage1-tyndp2026.html.

`data/prix_locaux/` (ignoré par git) reçoit les jeux qu'on ne redistribue pas : les séries horaires observées.
Les prix day-ahead ne sont pas dans la liste des données d'ENTSO-E réutilisables librement, et les bourses (EPEX SPOT,
GME) en réservent la diffusion ; seules les statistiques dérivées (`historique_stats.csv`) sont publiées.
Le lecteur les lit s'ils sont présents ; le cas 0 publié ne les montre pas.

**Avoir les séries horaires observées chez soi.** Chacun les télécharge avec son propre jeton de l'API ENTSO-E, pour
son usage, sans les republier :

```bash
export ENTSOE_API_KEY=<votre jeton>
python data/telecharger_historique.py                 # FR, DE-LU, BE, ES, IT Nord, CH, 2019-2025
```

```python
load_prices("historique", "day-ahead", "FR", 2024)   # heure de Paris, 29 février retiré
```

Le jeton : créer un compte sur la [plateforme de transparence](https://transparency.entsoe.eu/), demander l'accès à
l'API (courriel à transparency@entsoe.eu, objet « Restful API access »), puis générer le jeton dans les réglages du
compte. Le script garde les réponses de l'API dans `data/brut/entsoe/` (ignoré par git) et ne retélécharge que ce
qui manque ; il ramène le pas de 15 min (depuis le 1er octobre 2025) à l'heure par moyenne et comble par
interpolation les trous de 6 h au plus, qu'il compte dans le datapackage.
