# Cas E — Vapeur à 180 °C : tout électrifier, garder le gaz, ou les deux ?

La chaudière à gaz d'une usine arrive en fin de vie. Par quoi la remplacer : une chaudière électrique, une chaudière
électrique et un stockage de chaleur, ou les deux chaudières côte à côte, chacune aux heures où elle est la moins
chère ? Et le verdict tient-il d'un futur des prix à l'autre ?

**Périmètre.** Une usine archétype, aucun site réel : vapeur saturée à 180 °C (10 bar), 7 300 MWh/an en deux postes
de 8 h tous les jours (1,25 MW). Électricité au prix horaire de gros d'un jeu de prix, sans tarif d'acheminement
(TURPE), taxes ni puissance souscrite ; gaz au prix du scénario qui a produit ces prix, plus le CO₂ au prix de
l'ETS2 (45 €/t ; en variante, celui du scénario ou rien). Prévision
parfaite de l'année. Ni pompe à chaleur, ni récupération de chaleur, ni panneaux solaires. Un cas d'école, pas une
prévision. Repart du notebook `industry_heat_electrification` de tp-pommes (2025), qui comparait les mêmes
configurations sur les prix historiques de 2020 et 2023, avec des coûts non sourcés.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `resoudre(sites)` (plusieurs configurations et séries de prix dans une résolution), `demande`, `central` |
| `grid.py` → `results.json` | les 19 résolutions (346 sites) de la page et du notebook |
| `figures.py` → `figures/` | `verdict_{fr,en}.png`, `gaz_{fr,en}.png` |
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
| `electrique_stockage` | chaudière électrique + stockage de chaleur (61 €/kWh, 86 % aller-retour), chargé par la chaudière |
| `hybride` | les deux chaudières |
| `hybride_stockage` | les deux chaudières + le stockage |

**Le gaz va avec les prix** (`pommes_cases.combustibles.gaz_et_co2`) : hypothèses du TYNDP 2024 pour les jeux
TYNDP 2024 et fos-sur-mer (22,6 €/MWh en 2030), du TYNDP 2026 NT+ pour les jeux TYNDP 2026 et POMMES (33,2 €/MWh),
et le gaz du contexte pour les contextes « gXX » du jeu POMMES. **Le CO₂ est celui de l'ETS2** (décision du
11/11/2026) : une chaudière de 1,25 MW n'est pas au SEQE (plus de 20 MW thermiques, annexe I de la directive
2003/87/CE) mais relève, à partir de 2027, de l'ETS2 (annexe III, combustion dans l'industrie manufacturière, ajoutée
par la directive (UE) 2023/959), dont le mécanisme de stabilité libère 20 millions de quotas quand le prix dépasse 45 € (de 2020) deux mois de suite
(art. 30 nonies) : un seuil de déclenchement, ni un plafond ni une prévision. En
variante : le CO₂ du scénario, comme si le site était au SEQE (TYNDP 2024 : 113,4 €/t en 2030 ; TYNDP 2026 : 97,5 et
297,5 €/t en 2030 et 2040), ou rien. Coûts des chaudières : Danish Energy Agency, *Technology Data for Industrial Process Heat* (datasheet
de janvier 2026) ; stockage : ATEE/ADEME 2023 (PEPS5), variante basse SINTEF/AIT 2019. Sources et statuts :
`hypotheses.yaml`.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python E_vapeur/grid.py --rapide          # contrôle d'installation : séries centrales 2030, 1 résolution, ≈ 40 s
python E_vapeur/grid.py                   # la grille : 19 résolutions, ≈ 9 min (MacBook Pro M3 Max)
python E_vapeur/figures.py
python E_vapeur/build_page.py             # → page.html, à ouvrir dans un navigateur
python E_vapeur/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace E_vapeur/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille pour tourner (le notebook refait
en direct deux résolutions, ≈ 15 s). Temps mesurés (pommes 0.11.0, 17/11/2026) : 5 sites ≈ 5 s de résolution HiGHS
(0,48 M variables), 20 sites ≈ 20 à 30 s (1,9 M variables).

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

## Limites

Sans tarif d'acheminement : une chaudière électrique surdimensionnée paierait une puissance souscrite, qui pèse sur
l'électrique + stockage et sur l'hybride. Sans accises ni tarifs de réseau du gaz et de l'électricité : en France, les
prélèvements hors TVA pèsent environ 10 €/MWh de plus sur l'électricité que sur le gaz pour un client de cette taille
(Eurostat 2025), un écart qui dépasse les « jeu égal » de 2030 et une partie des victoires de l'électrique en 2040 ;
un raccordement de 1,25 MW se fait en HTA (poste de livraison), alors que la fiche DEA 5.1a décrit une chaudière en
basse tension. Les prix de modèle n'ont ni prix négatifs ni volatilité infra-horaire. Les
prix fos-sur-mer et TYNDP 2024 n'ont pas la météo du TYNDP 2026 (sans effet ici : le cas n'utilise aucun profil
météo). Un seul archétype de demande (deux postes, 7 jours sur 7).
