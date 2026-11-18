# Cas E — Vapeur à 180 °C : tout électrifier, garder le gaz, ou les deux ?

La chaudière à gaz d'une usine arrive en fin de vie. Par quoi la remplacer : une chaudière électrique, une chaudière
électrique et un stockage de chaleur, ou les deux chaudières côte à côte, chacune aux heures où elle est la moins
chère ? Et le verdict tient-il d'un futur des prix à l'autre ?

**Périmètre.** Une usine archétype, aucun site réel : vapeur saturée à 180 °C (10 bar), 7 300 MWh/an en deux postes
de 8 h tous les jours (1,25 MW). Électricité au prix horaire de gros d'un jeu de prix ; gaz au prix du scénario qui
a produit ces prix, plus le CO₂ au prix de l'ETS2 (45 €/t ; en variante, celui du scénario ou rien). En variante
« réseau et taxes », le site paie en plus le tarif de réseau HTA (TURPE 7), le réseau du gaz et les taxes hors TVA
(Eurostat 2025). Prévision parfaite d'une année type. Ni pompe à chaleur, ni récupération de chaleur, ni biomasse, ni
panneaux solaires. Un cas d'école, pas une prévision. Repart du notebook `industry_heat_electrification` de tp-pommes (2025), qui comparait les mêmes
configurations sur les prix historiques de 2020 et 2023, avec des coûts non sourcés.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `resoudre(sites)` (plusieurs configurations et séries de prix dans une résolution), `demande`, `central` |
| `grid.py` → `results.json` | les 23 résolutions (418 sites) de la page et du notebook ; versions de pommes et pommes_craft dans `meta`, lues par le pied de la page |
| `figures.py` → `figures/` | `verdict_{fr,en}.png`, `gaz_{fr,en}.png`, `reseau_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

Chaque configuration est un site pommes indépendant (`pommes_cases.blocks.site_model`) : une `Area` qui achète
l'électricité au prix horaire (`NetImport`) et le gaz à prix fixe, avec une demande de vapeur, sans délestage ni
écrêtement. Plusieurs sites tiennent dans une même résolution. pommes dimensionne chaque composant au moindre coût
annuel (annuités au taux de 8 % + exploitation + énergie) :

| configuration | composants |
|---|---|
| `gaz` | chaudière à gaz (94 %, 90 k€/MW) |
| `electrique` | chaudière électrique (99 %, 220 k€/MW) |
| `electrique_stockage` | chaudière électrique + stockage de chaleur (61 €/kWh, 86 % aller-retour, 4 h de décharge), chargé par la chaudière |
| `hybride` | les deux chaudières |
| `hybride_stockage` | les deux chaudières + le stockage |

**Le gaz va avec les prix** (`pommes_cases.combustibles.gaz_et_co2`) : hypothèses du TYNDP 2024 pour les jeux
TYNDP 2024 et fos-sur-mer (22,6 €/MWh en 2030), du TYNDP 2026 NT+ pour les jeux TYNDP 2026 et POMMES (33,2 €/MWh),
et le gaz du contexte pour les contextes « gXX » du jeu POMMES. **Le CO₂ est celui de l'ETS2** (décision du
11/11/2026) : une chaudière de 1,25 MW n'est pas au SEQE (plus de 20 MW thermiques, annexe I de la directive
2003/87/CE, qui ne compte même pas les unités de moins de 3 MW dans ce seuil) mais relève, à partir du 1er janvier
2028 (report d'un an adopté par le Conseil le 5 mars 2026), de l'ETS2 (annexe III, combustion dans l'industrie manufacturière, ajoutée
par la directive (UE) 2023/959), dont le mécanisme de stabilité libère 20 millions de quotas quand le prix dépasse 45 € (de 2020) deux mois de suite
(art. 30 nonies) : un seuil de déclenchement, ni un plafond ni une prévision. En
variante : le CO₂ du scénario, comme si le site était au SEQE (TYNDP 2024 : 113,4 €/t en 2030 ; TYNDP 2026 : 97,5 et
297,5 €/t en 2030 et 2040), ou rien. Coûts des chaudières : Danish Energy Agency, *Technology Data for Industrial Process Heat* (datasheet
de janvier 2026) ; stockage : ATEE/ADEME 2023 (PEPS5), 4 h de décharge comme son système de référence, variante basse
SINTEF/AIT 2019 (le stockage seul, une borne basse). Chaque coût reste dans les euros de sa source. Sources et
statuts : `hypotheses.yaml`, lu par le modèle, le notebook, la page et les figures.

**Réseau et taxes** (famille `reseau` de `grid.py`, séries centrales, CO₂ de l'ETS2) : l'électricité paie en plus
les taxes hors TVA (13,8 €/MWh, Eurostat `nrg_pc_205_c`, France 2025, tranche 2-20 GWh/an de la chaudière) et le
TURPE 7 HTA à pointe fixe (CRE, délibération 2025-78) : une part énergie par plage horaire (pointe, heures pleines et
creuses d'hiver et d'été ; de 6,9 à 57,4 €/MWh) et une part puissance sur la puissance de la chaudière électrique
(14,41 €/kW/an en courte utilisation, 35,33 en longue), la même dans les 5 plages ; le gaz paie son réseau (9,7) et
ses taxes hors TVA (11,5 €/MWh PCS, `nrg_pc_203_c`, tranche 10-100 TJ), × 1,11 pour le PCI. Les deux options du TURPE
sont calculées, la page garde la moins chère pour chaque configuration.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python E_vapeur/grid.py --rapide          # contrôle d'installation : séries centrales 2030, 1 résolution, ≈ 40 s
python E_vapeur/grid.py                   # la grille : 23 résolutions, ≈ 20 min (MacBook Pro M3 Max chargé)
python E_vapeur/figures.py
python E_vapeur/build_page.py             # → page.html, à ouvrir dans un navigateur
python E_vapeur/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace E_vapeur/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille pour tourner (le notebook refait
en direct deux résolutions, ≈ 20 s). Temps mesurés (pommes 0.11.0, 18/11/2026, machine chargée par d'autres calculs) :
5 sites ≈ 17 s de résolution HiGHS (0,48 M variables), 13 à 24 sites 26 à 105 s ; grille au commit `b90675d`, sur un
arbre propre.

## Ce que dit le cas

Coût de la vapeur (€/MWh), série centrale de chaque jeu, CO₂ de l'ETS2 (`results.json`, tableaux du notebook) :

| jeu de prix | année | gaz seul | électrique seul | électrique + stockage | hybride | part électrique de l'hybride |
|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | 2030 | 36,7 | 62,2 | 60,4 | **36,7** | 0 % |
| TYNDP 2026 NT+ | 2030 | 48,0 | 59,4 | 58,8 | **41,4** | 48 % |
| POMMES sur le TYNDP 2026 | 2030 | 48,0 | 58,3 | 58,3 | **43,0** | 46 % |
| fos-sur-mer | 2030 | 36,7 | 62,9 | 49,8 | **29,9** | 35 % |
| TYNDP 2024 (NT) | 2040 | 34,3 | 71,8 | 61,1 | **32,8** | 41 % |
| TYNDP 2026 NT+ | 2040 | 52,4 | 66,2 | 62,1 | **35,1** | 58 % |
| POMMES sur le TYNDP 2026 | 2040 | 52,4 | 46,6 | 46,6 | **33,1** | 67 % |
| fos-sur-mer | 2040 | 34,3 | 58,0 | 50,3 | **24,2** | 46 % |

- **L'hybride est le moins cher partout** (24 à 43 €/MWh), avec 0 à 67 % de la vapeur produite à l'électricité. C'est
  vrai par construction : il contient les deux chaudières aux mêmes coûts, sans surcoût de raccordement, et ne peut pas
  perdre ; la question est de combien il gagne sur le gaz seul : 0 à 141 k€/an, soit 9 à 113 €/kW/an de chaudière
  électrique (30 à 40 en 2030), le seuil que la part puissance du tarif de réseau et le raccordement devraient dépasser
  pour l'effacer ;
  sous le TYNDP 2024 en 2030, la chaudière électrique ne vaut même pas d'être construite. Le stockage ne lui ajoute
  rien : la chaudière à gaz couvre les heures chères pour moins cher que la chaleur stockée.
- **Au CO₂ de l'ETS2, le gaz bat le tout électrique en 2030 sous les quatre jeux** ; en 2040, l'électrique gagne sous
  le jeu POMMES et perd sous les trois autres. Sur toutes les séries de chaque jeu, l'électrique gagne dans 2 séries
  sur 22 en 2030 et dans 13 sur 28 en 2040 : le verdict s'inverse d'une série à l'autre.
- **Le prix du CO₂ payé par le site décide d'abord.** Au CO₂ du scénario (site supposé au SEQE), le tout électrique
  fait jeu égal avec le gaz en 2030 sous le TYNDP 2026 et le jeu POMMES, et coûte 38 à 56 % de moins en 2040 (le gaz
  y paie 297,5 €/t). Sans CO₂, le gaz gagne partout.
- **Le gaz et l'électricité bougent ensemble.** Dans le jeu POMMES, chaque €/MWh de gaz renchérit la vapeur au gaz de
  1,06 €/MWh et la vapeur électrique de 0,8 €/MWh en 2030 (0,4 en 2040) : en 2030, l'électrique ne rattrape le gaz
  qu'à ≈ 60 €/MWh de gaz.
- Au coût bas du stockage (24 €/kWh), l'électrique + stockage gagne 1 à 6 €/MWh mais reste derrière l'hybride.
- Des 28 séries de 2040, 12 sont le jeu POMMES à 12 prix du gaz (les 11 contextes de 15 à 65 €/MWh et le gaz du
  TYNDP) : une sensibilité, pas des futurs ; elles portent 10 des 13 victoires de l'électrique.

**Avec le réseau et les taxes** (`results.json`, famille `reseau` ; option du TURPE la moins chère) :

| jeu de prix | année | gaz seul | électrique seul | électrique + stockage | hybride | gain de l'hybride sur le gaz |
|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | 2030 | 61,8 | 96,8 | 96,8 | **61,8** | 0 (pas de chaudière électrique) |
| TYNDP 2026 NT+ | 2030 | 73,0 | 93,9 | 93,9 | **70,6** | 2,4 (6,6 au prix de gros) |
| POMMES sur le TYNDP 2026 | 2030 | 73,0 | 92,8 | 92,8 | **71,9** | 1,2 (5,0) |
| fos-sur-mer | 2030 | 61,8 | 97,4 | 91,1 | **59,6** | 2,2 (6,8) |
| TYNDP 2024 (NT) | 2040 | 59,3 | 106,3 | 101,9 | **59,3** | 0 (1,5) |
| TYNDP 2026 NT+ | 2040 | 77,4 | 100,8 | 100,5 | **66,6** | 10,8 (17,2) |
| POMMES sur le TYNDP 2026 | 2040 | 77,4 | 81,1 | 81,1 | **64,8** | 12,6 (19,3) |
| fos-sur-mer | 2040 | 59,3 | 92,6 | 89,2 | **54,5** | 4,8 (10,1) |

- Réseau et taxes ajoutent 34,6 €/MWh de vapeur au tout électrique et 25,0 au gaz, quelle que soit la série : 9,5 €/MWh
  contre l'électricité. Les taxes hors TVA sont voisines (13,8 €/MWh d'électricité, 12,8 de gaz au PCI) ; l'écart
  vient du réseau, le TURPE coûtant plus à la chaudière électrique que le réseau du gaz à la chaudière à gaz.
- **Le « jeu égal » de 2030 ne tient pas** : au CO₂ du scénario, le tout électrique coûtait 0,9 et 1,7 % de moins que le
  gaz (TYNDP 2026, POMMES) ; avec réseau et taxes, 11 et 10 % de plus (le coût du gaz seul est linéaire dans le prix du
  CO₂ : ce cas se déduit exactement de la grille). Au CO₂ de l'ETS2, le gaz gagne partout, de 20 à 35 €/MWh.
- **En 2040, seules les grandes victoires de l'électrique tiennent** : 6 des 13 (calcul exact pour la chaudière
  électrique sans stockage) ; la série centrale POMMES bascule (81,1 contre 77,4 €/MWh). Au CO₂ du scénario
  (297,5 €/t), l'électrique gagne encore sous le TYNDP 2026 et POMMES, de 24 et 38 % au lieu de 42 et 56 %.
- **L'hybride garde une avance, plus petite** : 0 à 18 k€/an en 2030 (0 à 50 au prix de gros), jusqu'à 92 k€/an en
  2040 (141) ; il prend l'option courte utilisation, l'électrique seul la longue ; sous le TYNDP 2024, la chaudière
  électrique n'est plus construite.

## Limites

- **Une année type pour un actif de 25 ans**, en prévision parfaite ; **une demande sans week-end ni saison** (deux
  postes, 7 jours sur 7).
- **Prix de modèle** : ni prix négatifs (plancher à 0 €/MWh), ni volatilité infra-horaire, et des heures de défaillance
  jusqu'à 3 000 €/MWh. Les heures à 1 000 €/MWh ou plus font 12 à 14 % du coût du tout électrique sous le TYNDP 2024
  en 2040 et sous fos-sur-mer (6,5 à 12 % à 3 000 €/MWh) ; prix écrêtés à 300 €/MWh, le tout électrique gagnerait au
  plus 9,2 €/MWh de vapeur, sans renverser aucun verdict central (notebook, section 9).
- **Ni pompe à chaleur, ni récupération de chaleur, ni chaudière biomasse ou biométhane, ni panneaux solaires.**
- **Réseau et taxes**, seulement dans leur variante : moyennes d'une tranche de consommation (Eurostat) et grille du
  régulateur (relevée depuis la délibération, non relue ici), pas un devis ; même puissance souscrite dans les 5 plages
  (un majorant pour l'hybride) ; heures exactes de pointe et heures creuses fixées localement (celles du cas sont un
  choix) ; composantes de gestion et de comptage et travaux de raccordement omis. La fiche DEA 5.1a décrit une
  chaudière en basse tension, quand 1,25 MW se raccorde en HTA.
- **Le CO₂** : l'ETS2 démarre en 2028 ; 45 € (de 2020) est le seuil de son mécanisme de stabilité, pas une prévision.
  Chaque coût est dans les euros de sa source (quelques % d'écart).
- Les prix fos-sur-mer et TYNDP 2024 n'ont pas la météo du TYNDP 2026 (sans effet ici : le cas n'utilise aucun profil
  météo) ; le TYNDP 2026 est un brouillon (juin 2026).
