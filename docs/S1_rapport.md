# Socle de l'environnement : rapport de la session S1 (05/11/2026)

Ce que la session a fait : un environnement épinglé, testé dans un venv neuf ; les neuf notebooks de tp-pommes
(édition 2025) copiés dans [`legacy_tp2025/`](../legacy_tp2025/) et exécutés sous HiGHS ; le relevé de ce qui
casse, des temps et des tailles de modèle ; les erreurs de fond à corriger dans les cas.

Machine de mesure : MacBook Pro M3 Max (14 cœurs, 36 Go), macOS, Python 3.12.8 (python.org), HiGHS 1.15.1 avec
ses réglages par défaut (simplexe dual, tous les cœurs). Un portable d'étudiant ira sans doute 2 à 3 fois moins
vite ; aucune mesure n'a été faite ailleurs.

## 1. pommes 0.7.0 → 0.9.0 : ce qui touche craft et les cas

PyPI publie pommes 0.9.0 (29/10/2026) ; craft 0.5.1 demande `pommes>=0.6.0` et `linopy>=0.8`, donc **0.9.0 est
retenue**. Elle installe et fait tourner les huit notebooks exécutables. Ce qui change entre 0.7.0 et 0.9.0
(CHANGELOG), pour ce qui nous concerne :

- **Demande flexible** (`FlexibleDemand`, notebooks VE et thermosensibilité, cas B et C) : la ligne de coût
  `operation_flexibility_costs_def` est corrigée en 0.9.0. Elle était quadratique en nombre d'heures (une ligne
  par heure, un terme par heure) : 2 Gio au lieu de plus de 60 Gio à 8 760 h sur 13 zones. Le résultat ne change
  pas quand le coût et le pas de temps sont constants dans l'année, ce qui est le cas des notebooks ; il était
  faux avec un coût horaire variable. **Raison suffisante pour ne pas rester en 0.7.0.**
- `hdf5plugin` est enfin déclaré comme dépendance (`import pommes` échouait sans lui) ; `linopy>=0.9` est exigé.
- `pommes.pre_analysis` (nouveau) : bornes calculées sans construire le modèle, qui nomment la cause d'une
  infaisabilité (capacités contradictoires, demande contre offre maximale par heure, sortie des fossiles
  impossible). Utile aux étudiants qui modifient un cas.
- `pommes.utils.model_solve(model, solver, **options)` accepte des options de solveur.
- Tout le reste (l'essentiel des deux versions) concerne la décomposition de Benders, que les cas n'utilisent pas.
- Après 0.9.0, sur `main` et pas encore publié : la journalisation (`pommes.configure_logging`), Benders
  multi-fidélité et par sous-périodes, et une correction du coût de la demande flexible et des émissions des
  importations quand le pas de temps n'est pas d'une heure (#93, #147). Sans effet sur des cas au pas horaire.

Le clone local de pommes est resté sur son `main` 0.7.0 (137 commits de retard, fichiers non suivis) : `git fetch`
seulement, aucun `pull`.

## 2. L'environnement

**Choix : `requirements.txt` (pip + venv), pas `environment.yaml`.** Tous les paquets sont sur PyPI en roues
binaires (HiGHS compris, par `highspy`) ; conda n'apporte rien et ajoute une installation aux participants Exed,
qui n'ont souvent ni conda ni droits d'administrateur. Un `requirements.txt` sert aussi tel quel sur Colab ou
Binder. Le fichier épingle les paquets directs et les briques dont l'API bouge (numpy, pandas, polars, xarray) ;
le relevé complet du venv de test est dans `requirements-lock.txt` (macOS arm64, Python 3.12), pour reproduire
à l'identique.

| paquet | version | | paquet | version |
|---|---|---|---|---|
| pommes | 0.9.0 | | pandas | 3.1.1 |
| pommes-craft | 0.5.1 | | polars | 2.1.0 |
| linopy | 0.9.1 | | numpy | 2.5.4 |
| highspy | 1.15.1 | | xarray | 2026.9.0 |
| supplyforge | 0.1.5 | | pyarrow | 26.0.1 |
| demandforge | 0.2.3 | | hdf5plugin | 7.1.0 |

**Vérifié** : dans un venv neuf (Python 3.12.8), `pip install --no-cache-dir -r requirements.txt` réussit en
86 s, `pip check` ne trouve aucun conflit, et les imports `pommes, pommes_craft, supplyforge, demandforge,
linopy, highspy, hdf5plugin` passent. Le `pip freeze` de ce venv est identique à celui d'une installation sans
contrainte des mêmes paquets faite le même jour.

**Piège macOS** : le Python de python.org n'a pas de magasin de certificats tant qu'on n'a pas lancé
`Install Certificates.command`. Les téléchargements de supplyforge et demandforge échouent alors en
`CERTIFICATE_VERIFY_FAILED`. Correctif pour l'étudiant : lancer ce script une fois, ou
`export SSL_CERT_FILE=$(python -m certifi)`. `run_notebooks.py` le fait de lui-même.

## 3. Les neuf notebooks

Exécutés un par un avec `legacy_tp2025/run_notebooks.py` (`nbclient`, une heure au plus par cellule). Tailles et
temps lus dans le journal HiGHS de chaque noyau. *Durée totale* : tout le notebook, téléchargements, construction
des modèles et figures compris. *Σ HiGHS* : le temps de résolution seul.

| notebook | cas 2026 | état | durée totale (s) | résolutions | Σ HiGHS (s) | la plus longue (s) | plus gros LP (lignes × colonnes) |
|---|---|---|---|---|---|---|---|
| `thermosensitive_load` | C | tourne tel quel | 230 (216 hors réseau) | 8 | 74 | 14 | 2,94 M × 2,82 M |
| `electric_vehicle_flexibility` | B | tourne tel quel | 227 | 5 | 125 | 54 | 2,96 M × 2,83 M |
| `battery_storage_value_…` | A | tourne tel quel | 147 | 4 | 92 | 63 | 1,75 M × 1,63 M |
| `Interconnections` | F | tourne tel quel | 106 | 3 | 33 | 12 | 2,17 M × 1,82 M |
| `value_of_hybridation_…` | D | tourne tel quel | 360 | 6 | 326 | 165 | 0,76 M × 0,74 M |
| `industry_heat_electrification` | E | **1 correctif** | 182 | 7 | 123 | 39 | 0,63 M × 0,74 M |
| `e_fuels_pathways` | I | tourne tel quel | 384 | 3 | 316 | 216 | 2,89 M × 3,24 M |
| `100_renewable_energy` | G | **2 correctifs** | 439 | 2 | 396 | 271 | 1,87 M × 1,80 M |
| `H2_production_location` | J | **tourne depuis le 11/11** (socle météo, 3 correctifs) | 194 | 1 | 184 | 184 | 0,53 M × 0,42 M |

Toutes les résolutions finissent `Optimal`. Les huit notebooks exécutables prennent ≈ 35 min de bout en bout.

**Hors réseau** (critère de sortie) : `thermosensitive_load` a tourné dans un bac à sable macOS qui coupe toute
connexion sortante sauf localhost (`sandbox-exec`, vérifié par un `curl` refusé), avec le venv épinglé et les
données déjà en cache dans `legacy_tp2025/data/` : 8 résolutions `Optimal`, 216 s.

### Correctifs appliqués (mécaniques, marqués `# S1 (2026)` dans le code)

1. `100_renewable_energy`, cellule 4 : les fichiers `installed_capacities` de supplyforge n'ont plus de colonne
   pour une filière absente (pas d'éolien en mer en France avant 2022) → `ColumnNotFoundError: "Wind Offshore"`.
   La colonne manquante compte pour 0.
2. `100_renewable_energy`, cellule 5 : seaborn 0.13 ne lit plus un DataFrame polars 2 (`TypeError: Data source
   must be a DataFrame or Mapping`) → `.to_pandas()`.
3. `industry_heat_electrification`, cellule 11 : polars 2 ne diffuse plus une colonne dans un DataFrame vide
   (`pl.DataFrame().with_columns(pl.datetime_range(...))` → `ShapeError`) → `pl.DataFrame({"datetime": ...})`.

Aucune casse ne vient de l'API de pommes_craft 0.5.1 ni de pommes 0.9.0 : les trois correctifs tiennent à
polars 2 et à un changement des données de supplyforge.

### Ce qui reste (non mécanique)

- **`H2_production_location` (cas J)** : il interrogeait l'API renewables.ninja, qui exige un jeton (`NINJA_TOKEN`).
  Sans jeton, la réponse n'est pas du JSON (`JSONDecodeError`). *Réglé le 11/11/2026 par le socle météo*
  ([`socle_meteo.md`](socle_meteo.md)) :
  - les facteurs de charge viennent d'ERA5 (2015-2024, `data/meteo/sites_era5.parquet`), lus par `load_site` ;
  - trois correctifs mécaniques, marqués `# socle météo (2026)`, étaient aussi nécessaires :
    - seaborn 0.13 et polars 2 : `.to_pandas()` ;
    - une figure neuve avant le premier `barplot` ;
    - la colonne `component_class` de pommes_craft 0.5, retirée du tableau des coûts.

  Le notebook tourne hors réseau dans un bac à sable : 1 résolution `Optimal`, 184 s de HiGHS, 194 s en tout.
- **Dépendances réseau à chaque exécution**, contraires à la règle « aucun téléchargement à l'exécution » des
  futurs cas :
  - supplyforge et demandforge (seaux GCS publics) : mis en cache au premier passage, puis plus de réseau ;
  - `100_renewable_energy` : télécharge en plus l'archive ERAA 2024 d'ENTSO-E (≈ 14 Mo une fois décompressée),
    elle aussi mise en cache ;
  - `industry_heat_electrification` et `value_of_hybridation_…` appellent `pvlib.iotools.get_pvgis_tmy` à
    **chaque** exécution, sans cache : ces deux notebooks ne tournent pas hors réseau. Pour les cas D et E, figer
    l'année type PVGIS dans `data/`.
- **Prix de l'électricité des notebooks « site »** (e-fuels, chaleur, hybridation) : prix day-ahead historiques
  FR (2020, 2021, 2023) de supplyforge, écrêtés à 0 (`clip(0.)`). S2 les remplace par `load_prices(...)`.
- **Avertissements HiGHS « excessively large row bounds »** (bornes jusqu'à 1e7) dans les notebooks à l'échelle
  d'un pays (thermosensibilité, VE, batteries, Interconnections, 100 % EnR) : MWh non mis à l'échelle. Sans
  effet sur le statut ici ; à garder en tête si un cas devient numériquement fragile.

### Temps : ce qu'il faut en retenir pour les cas

- **Un pays, 8 760 h, une année** (thermosensibilité, VE, batteries) : 2 à 3 M de lignes, 7 à 15 s de HiGHS,
  mais 20 à 30 s de construction par modèle (craft puis linopy). Une grille de 30 points tient en un quart
  d'heure environ sur cette machine.
- **Ajouter un stockage à dimensionner** fait passer la résolution de ≈ 8 s à 40-63 s (VE, batteries).
- **Les modèles de site sur plusieurs années d'investissement** (hybridation : 2030-2050, pas de 10 ans) sont
  petits (0,5 à 0,8 M de lignes) mais lents : 69 à 165 s dès qu'il y a un stockage d'hydrogène. **Le point
  intérieur ne les accélère pas** : avec `solver_options={"solver": "ipm"}`, 121, 143 et 193 s au lieu de 88, 69
  et 165 s. Pour le cas D, réduire plutôt les années ou les heures.
- **Multi-pays** : 4 pays « 2050 renouvelable » à 271 s, 4 pays « actuel » à 10-12 s.
- Aucun calcul n'a eu besoin d'un serveur ; Gurobi n'a pas été utilisé.

## 4. Erreurs de fond relevées dans tp-pommes, à corriger dans les cas (S3 à S6)

Vérifiées dans le code des copies ; laissées en place dans `legacy_tp2025/` (archive) et à corriger dans les cas.

| notebook | erreur | ce que dit le code | pour |
|---|---|---|---|
| `electric_vehicle_flexibility`, cellules 30-31 | Le texte annonce le scénario **N03** de RTE (Futurs énergétiques 2050) ; les capacités fixées ne sont pas celles de N03. | Nucléaire **39 GW**, solaire 70 GW, éolien terrestre **88 GW**, éolien en mer 0 (« pas assez d'historique »), biomasse 7 GW, gaz, fioul et charbon à 0. N03 compte ≈ 51 GW de nucléaire et de l'éolien en mer ; 88 GW de terrestre ne correspond pas à N03. Les valeurs de N03 sont à relire dans FE2050, chapitre 5, avant d'écrire le cas. | S5, cas B |
| idem, cellule 31 | Les deux modèles 2050 portent le même nom : `model_with_ev_flex.copy("model_with_ev_load_2050")`. | Sans effet visible sur les résultats affichés, mais à nommer proprement. | S5, cas B |
| `battery_storage_value_…` | Le cas porte sur l'**Espagne** (`country_code = "ES"`) alors que le texte parle de la France (« We obtain the load curve for France »). Les chiffres du texte (234 → 337 TWh, pointe 38,5 → 55,3 GW) sont espagnols. | Tout le notebook est en ES, jusqu'à la variable `components_FR`. | S3, cas A (passer en FR) |
| `thermosensitive_load`, cellules 17-18 | Le texte annonce **68 TWh** de charge supplémentaire (169 TWh de chauffage fioul et gaz, PAC de COP saisonnier 3) ; le code utilise **56 TWh**. | 169 / 3 = 56,3 TWh : le code suit le calcul ; 68 TWh correspond à un COP de 2,5. Le texte est donc incohérent avec lui-même. La charge thermosensible d'hiver de référence (2023, demandforge) vaut bien 69,6 TWh, comme le texte le dit. | S5, cas C (choisir et sourcer le COP, aligner texte et code) |
| `Interconnections`, cellule 13 | Le renforcement FR-ES est forcé à `3.6e6` MW, soit **3,6 TW** ; le renforcement FR-DE juste au-dessus est à `11e3` MW (11 GW). | Faute d'unité probable (3,6 GW voulu). Le résultat « interco ES+ » est donc celui d'une interconnexion illimitée. | S6, cas F |
