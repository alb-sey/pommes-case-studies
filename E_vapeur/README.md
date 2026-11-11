# Cas E — Vapeur à 180 °C : tout électrifier, garder le gaz, ou les deux ?

La chaudière à gaz d'une usine arrive en fin de vie. Par quoi la remplacer : une chaudière électrique, une chaudière
électrique et un stockage de chaleur, ou les deux chaudières côte à côte, chacune aux heures où elle est la moins
chère ? Et le verdict tient-il d'un futur des prix à l'autre ?

**Périmètre.** Une usine archétype, aucun site réel : vapeur saturée à 180 °C (10 bar), 7 300 MWh/an en deux postes
de 8 h tous les jours (1,25 MW). Électricité au prix horaire de gros d'un jeu de prix, sans tarif d'acheminement
(TURPE), taxes ni puissance souscrite ; gaz au prix du scénario qui a produit ces prix, plus le CO₂. Prévision
parfaite de l'année. Ni pompe à chaleur, ni récupération de chaleur, ni panneaux solaires. Un cas d'école, pas une
prévision. Repart du notebook `industry_heat_electrification` de tp-pommes (2025), qui comparait les mêmes
configurations sur les prix historiques de 2020 et 2023, avec des coûts non sourcés.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `resoudre(sites)` (plusieurs configurations et séries de prix dans une résolution), `demande`, `central` |
| `grid.py` → `results.json` | les 17 résolutions (306 sites) de la page et du notebook |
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

**Le gaz et le CO₂ vont avec les prix** (`pommes_cases.combustibles.gaz_et_co2`) : hypothèses du TYNDP 2024 pour les
jeux TYNDP 2024 et fos-sur-mer (gaz 22,6 €/MWh, CO₂ 113,4 €/t en 2030), du TYNDP 2026 NT+ pour les jeux TYNDP 2026
et POMMES (gaz 33,2 €/MWh, CO₂ 97,5 €/t en 2030, 297,5 €/t en 2040), et le gaz du contexte pour les contextes « gXX »
du jeu POMMES. Coûts des chaudières : Danish Energy Agency, *Technology Data for Industrial Process Heat* (datasheet
de janvier 2026) ; stockage : ATEE/ADEME 2023 (PEPS5), variante basse SINTEF/AIT 2019. Sources et statuts :
`hypotheses.yaml`.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python E_vapeur/grid.py --rapide          # contrôle d'installation : séries centrales 2030, 1 résolution, ≈ 40 s
python E_vapeur/grid.py                   # la grille : 17 résolutions, ≈ 9 min (MacBook Pro M3 Max)
python E_vapeur/figures.py
python E_vapeur/build_page.py             # → page.html, à ouvrir dans un navigateur
python E_vapeur/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace E_vapeur/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille pour tourner (le notebook refait
en direct deux résolutions, ≈ 15 s). Temps mesurés : 5 sites ≈ 5 s de résolution HiGHS (0,9 M variables), 20 à 25
sites ≈ 20 à 40 s.

## Ce que dit le cas

Coût de la vapeur (€/MWh), série centrale de chaque jeu, CO₂ du scénario (`results.json`, tableaux du notebook) :

| jeu de prix | année | gaz seul | électrique seul | électrique + stockage | hybride | part électrique de l'hybride |
|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | 2030 | 51,4 | 62,2 | 60,4 | **45,8** | 49 % |
| TYNDP 2026 NT+ | 2030 | 59,3 | 59,4 | 58,8 | **46,8** | 58 % |
| POMMES sur le TYNDP 2026 | 2030 | 59,3 | 58,3 | 58,3 | **48,3** | 59 % |
| fos-sur-mer | 2030 | 51,4 | 62,9 | 49,8 | **39,3** | 38 % |
| TYNDP 2024 (NT) | 2040 | 56,2 | 71,8 | 61,1 | **44,1** | 53 % |
| TYNDP 2026 NT+ | 2040 | 106,6 | 66,2 | 62,1 | **48,7** | 81 % |
| POMMES sur le TYNDP 2026 | 2040 | 106,6 | 46,6 | 46,6 | **41,2** | 90 % |
| fos-sur-mer | 2040 | 56,2 | 58,0 | 50,3 | **35,1** | 54 % |

- **L'hybride gagne partout**, de 5 à 15 €/MWh devant la meilleure solution à une seule énergie, avec 38 à 90 % de la
  vapeur produite à l'électricité. Le stockage ne lui ajoute rien : la chaudière à gaz couvre les heures chères pour
  moins cher que la chaleur stockée.
- **« Tout électrifier ou garder le gaz » s'inverse d'un jeu à l'autre.** En 2030, le gaz gagne sous le TYNDP 2024,
  l'électrique + stockage sous fos-sur-mer, et les deux sont à égalité sous le TYNDP 2026 et le jeu POMMES. En 2040,
  le CO₂ du TYNDP 2026 (297,5 €/t) double le coût de la vapeur au gaz ; celui du TYNDP 2024 (147 €/t) le laisse devant
  l'électrique.
- **Le gaz et l'électricité bougent ensemble.** Dans le jeu POMMES 2030, chaque €/MWh de gaz renchérit la vapeur au
  gaz de 1,06 €/MWh et la vapeur électrique de 0,8 €/MWh : l'électrique ne passe devant qu'au-delà de ≈ 25 €/MWh de
  gaz.
- **Hors marché du carbone** (CO₂ à 0 : une chaudière de 1,3 MW n'y est que si elle fait partie d'une installation de
  plus de 20 MW), le gaz bat l'électrique sous tous les jeux et l'hybride ne le devance que de 0 à 13 €/MWh.
- Au coût bas du stockage (24 €/kWh), l'électrique + stockage gagne 1 à 6 €/MWh mais reste derrière l'hybride.

## Limites

Sans tarif d'acheminement : une chaudière électrique surdimensionnée paierait une puissance souscrite, qui pèse sur
l'électrique + stockage et sur l'hybride. Les prix de modèle n'ont ni prix négatifs ni volatilité infra-horaire. Les
prix fos-sur-mer et TYNDP 2024 n'ont pas la météo du TYNDP 2026 (sans effet ici : le cas n'utilise aucun profil
météo). Un seul archétype de demande (deux postes, 7 jours sur 7).
