# Cas A — Batteries : que rapporte l'arbitrage au n-ième GW ?

Une batterie achète l'électricité quand elle est bon marché et la revend quand elle est chère. Combien gagne-t-elle
par kW et par an en France, selon le futur des prix qu'on retient, et que reste-t-il au 10ᵉ ou au 20ᵉ GW, quand
toutes les batteries font la même chose ?

**Périmètre : l'énergie seule.** Arbitrage sur le prix horaire d'un jeu de prix, sans services système (FCR, aFRR),
sans mécanisme de capacité, sans tarif de réseau (TURPE) ni usure des cellules, en prévision parfaite (la batterie
connaît d'avance les 8 760 prix de l'année). Un cas d'école, pas une prévision. Repart du notebook batteries de tp-pommes (2025), qui portait sur l'Espagne et
dimensionnait le stockage d'un système entier ; ici, la France, face aux prix exogènes des quatre jeux publiés du
dépôt.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `arbitrage` (revenu par kW, une ou plusieurs séries par résolution), `optimal_fleet` (pommes choisit la taille de la flotte), `cout_annuel` |
| `grid.py` → `results.json` | les 30 résolutions de la page et du notebook (versions de pommes et de pommes_craft dans `meta`) |
| `calibration.py` → `calibration.json` | calcul préalable : la pente `s` du marché français, calée sur la France du TYNDP 2026 avec et sans voisins modélisés (≈ 1 h ; commit, versions et empreintes des fichiers dans `meta`) |
| `figures.py` → `figures/` | `verdict_{fr,en}.png`, `nieme_{fr,en}.png`, `calibration_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

Une zone, l'électricité achetée et vendue au prix horaire du jeu (`NetImport`), une batterie (`StorageTechnology`,
rendement aller-retour 0,91, durée 1, 2 ou 4 h). Le revenu par kW est lu dans la solution (injection nette × prix).

- **Preneur de prix** : la batterie ne déplace pas le prix ; le revenu par kW ne dépend pas de la taille de la flotte.
  Plusieurs séries tiennent dans une même résolution (une année d'exploitation pommes par série), et plusieurs
  durées aussi (des batteries preneuses de prix ne se gênent pas).
- **Le n-ième GW** : un crochet ajouté avant le solve (`pommes_cases.blocks.price_depth_hook`) donne au marché une
  profondeur finie : le prix baisse de `s` €/MWh par GW injecté (et monte d'autant au soutirage), en 10 paliers. Le
  programme reste linéaire et maximise le surplus : c'est une flotte concurrentielle, chaque kW payé au prix
  d'équilibre `p − s·x`. Le revenu par kW ne dépend alors que de `σ = s × taille` (vérifié par
  `tests/test_cases.py`) : quatre valeurs de σ donnent la courbe pour toutes les tailles et toutes les pentes.
  La pente `s` du marché français est **calibrée** (ci-dessous) : 1,8 €/MWh par GW ; la page garde le curseur
  (0 à 4) et dit la fourchette.
- **Sans les heures au plafond** : les heures à 1 000 €/MWh ou plus (`plafond`, défaillance du modèle de prix)
  prennent le plus haut prix hors plafond de l'année, et la batterie est réoptimisée. Pour le verdict comme pour le
  n-ième GW : une heure à 3 000 €/MWh ne baisse que de σ quand la flotte décharge (18 €/MWh pour 10 GW), elle paie
  toute la flotte presque au plafond, alors que la pente `s` est calée sur des années sans défaillance (les 33 points
  multi-nœuds de la calibration n'ont aucune heure au plafond). Les deux versions de chaque série centrale tiennent
  dans la même résolution.

Contrôles (`python tests/test_cases.py`) : sur un prix à deux niveaux (0 €/MWh la nuit, 100 €/MWh le jour), le
revenu est exactement `365 × 0,2 × 0,91 = 66,4 €/kW/an` avec 365 cycles ; σ fixé, 2 GW et 10 GW gagnent la même
chose par kW.

## La pente `s` : calibration

`calibration.py` (calcul préalable, ≈ 1 h, hors des 30 résolutions de la grille ; prix et injections horaires de
chaque point dans `calibration_cache/`, hors git) ajoute `x` = 2 à 20 GW de batteries de 2 h (rendement du cas) à la
France du TYNDP 2026 NT+ de 2030, 2035 et 2040, sur les 3 WS publiés de chaque année, dans deux modèles :

- **la France et ses six voisins modélisés** (`pommes_cases.europe`, cas F), dont les prix bougent aussi et dont les
  batteries (≈ 90 GW en 2035 en Allemagne, Grande-Bretagne, Espagne et Belgique) réagissent ;
- **la France seule** (`pommes_cases.systeme_fr`, cas B et C), voisins à leur prix horaire du TYNDP, pente des
  échanges calée à 0,25 €/MWh par GW ; en 2035 aussi sur les 30 WS (demande reconstruite du cas C).

Estimateur retenu, `s_rev` : la pente qui, dans le modèle du cas A (la flotte face au prix du système sans elle,
marché de pente `s`), rend le revenu par kW que la flotte touche dans le système. Le cas ne se sert de `s` que pour
ce revenu. `calibration.json` donne aussi la baisse moyenne du prix aux heures de décharge, la hausse aux heures de
charge et la pente ajustée heure par heure (`s_reg`).

| modèle | 2030 | 2035 | 2040 |
|---|---|---|---|
| France et six voisins (médiane de `s_rev`, étendue) | 1,91 (1,70 – 2,35) | 1,74 (1,33 – 2,74) | 1,59 (1,41 – 1,95) |
| France seule, 3 WS | 0,30 (0,25 – 0,44) | 0,34 (0,29 – 0,56) | 0,57 (0,45 – 1,22) |
| France seule, 30 WS | — | 0,47 (0,32 – 2,88) | — |

- **Valeur retenue : s = 1,8 €/MWh par GW** (médiane des 33 points multi-nœuds, 1,79), fourchette **1,3 – 2,7**.
  La profondeur du marché français est surtout celle de ses voisins : la France seule, dont les voisins gardent leur
  prix, est 3 à 6 fois trop profonde (borne basse). Les 30 WS de la France seule n'élargissent la fourchette que par
  les hivers à heures de défaillance (jusqu'à 2,9).
- **Pas tout à fait linéaire** : `s_rev` baisse quand la flotte grandit (multi-nœuds 2035 : 2,5 à 2 GW, 2,2 à 5 GW,
  1,75 à 10 GW, 1,4 à 20 GW) ; une pente unique résume 5 à 20 GW à ± 20 % près. Batteries de 4 h (10 GW, 2035) :
  1,47 contre 1,75.
- **La pente lue heure par heure est plus faible** (`s_reg` 0,6 à 0,9) : le prix du système répond en marches (il ne
  bouge pas dans un tiers à deux tiers des heures de décharge, il tombe de 4 à 7 €/MWh par GW ou plus dans un
  dixième, quand la flotte fait passer le prix sous un palier) ; la flotte y perd plus de revenu que sur une droite
  de même pente moyenne.
- Relancée en entier le 18/11/2026 (61 min, 31 Go de mémoire au plus ; 46 résolutions, 2 reprises au cours du même
  calcul) : valeurs identiques à la précédente. `calibration.json` porte le commit `a137157 + modifs` : le seul fichier
  modifié du dossier était le `results.json` de la grille, écrit juste avant dans le même arbre ; les empreintes des
  sept fichiers de code (`meta.empreintes`) sont celles de `a137157`.
- Limites : parc fixé (le TYNDP n'a pas de batteries en France avant 2040) ; le multi-nœuds reproduit mal les heures
  de rareté de 2040 (cas F) ; prévision parfaite. Les trois entrées du modèle « France seule » (défaillance 3 000 €/MWh,
  pente des échanges 0,25 €/MWh par GW, hydrogène 60 €/MWh) sont des lignes de `hypotheses.yaml` (`cal_*`).

## Le coût d'une batterie

Central : TYNDP 2024, millésime 2030, repris par pommes-tyndp (PERSEE, Mines Paris – PSL : les données du TYNDP 2024
au format de pommes) : 192 €/kW + 171 €/kWh, 25 ans, 4 %, 650 €/MW/an, soit 23,9 / 34,8 / 56,7 €/kW/an pour 1 / 2 / 4 h.

**Relu à la source.** Le document du TYNDP 2024 (*Final Supply Inputs for TYNDP 2024 Scenarios*, 03/11/2023, feuille
2.1, « Utility-Scale Battery Storage - 4Hr », <https://2024.entsos-tyndp-scenarios.eu/download/>) ne donne pas ces
chiffres : un seul investissement de 716 €/kW pour 4 h en 2030, 30 ans, et 17 912 €/MW/an d'exploitation (2,5 % de
l'investissement), pas 650 (saisi au premier dépôt de pommes-tyndp, sans source). Le coût annuel varie peu : aux
valeurs du document, ramenées à 1 / 2 / 4 h sur la décomposition de pommes-tyndp, 24,6 / 36,2 / 59,3 €/kW/an (+4 %
pour 2 h). Le cas garde le coût central de pommes-tyndp (question ouverte).

**4 % est un taux de planificateur.** À 7 % sur 25 ans, une batterie de 2 h coûte 46,5 €/kW/an ; sur 15 ans à 4 %
(la durée du NREL ; avec ≈ 360 à 460 cycles par an, l'usure peut l'imposer), 48,7 : au-dessus de tous les revenus des
séries centrales de 2030 sauf fos-sur-mer avec ses heures au plafond.

Variantes, appliquées à la décomposition puissance / énergie du TYNDP (facteurs calculés par `facteur_cout` à partir
des lignes de `hypotheses.yaml`) :

- **source ouverte** : NREL, *Cost Projections for Utility-Scale Battery Storage: 2025 Update* (Cole, Ramasamy et
  Turan, juin 2025, NREL/TP-6A40-93281, tableau 2, <https://www.nrel.gov/docs/fy25osti/93281.pdf>) : système 4 h
  complet, **279 $₂₀₂₄/kWh en 2030** (projection moyenne ; 334 en 2024), soit 1 031 €/kW au change moyen de 2024
  (1,0824 $/€), facteur 1,18 : 28,0 / 40,9 / 66,6 €/kW/an, **annualisés aux paramètres du TYNDP** (25 ans, 4 %, coût
  fixe 0,65 €/kW/an) ; aux paramètres de finance du NREL (15 ans, coût fixe en part de l'investissement), la même
  batterie de 2 h coûterait ≈ 70 à 80 €/kW/an. Coûts américains ;
- **prix observés en 2025** par BloombergNEF pour un système 4 h clés en main (177 $/kWh en Europe, 73 $/kWh en
  Chine), facteurs 0,72 et 0,30. Statut « repris » : le rapport est payant, les chiffres sont lus dans
  Energy-Storage.News (gardés, à côté de la source ouverte) ; l'article ne dit pas si « clés en main » comprend le
  raccordement et l'ingénierie (EPC).

Sources et statuts : `hypotheses.yaml`.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python A_batteries/grid.py --rapide          # contrôle d'installation : séries centrales, 10 résolutions, ≈ 1 min
python A_batteries/grid.py                   # la grille : 30 résolutions, 16 min, 20 Go de mémoire au plus (MacBook Pro M3 Max)
python A_batteries/calibration.py            # facultatif : la pente s, ≈ 1 h (le résultat, calibration.json, est versionné)
python A_batteries/figures.py
python A_batteries/build_page.py             # → page.html, à ouvrir dans un navigateur
python A_batteries/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace A_batteries/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille pour tourner (le notebook
refait en direct quelques résolutions, ≈ 1 min en tout).

## Ce que dit le cas

Batterie de 2 h, preneuse de prix, prix français de 2030 ; revenu d'arbitrage en €/kW/an (`results.json`,
tableaux du notebook). Coût annuel : 34,8 €/kW/an (TYNDP, millésime 2030), 40,9 (investissement NREL 2030, finance TYNDP), 25,1 (prix Europe 2025).

| jeu de prix | séries 2030 | série centrale | dont heures au plafond | sans elles | étendue du jeu | séries ≥ 34,8 | séries ≥ 25,1 |
|---|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | 1 | 33,5 | 5,5 (2 h) | 28,7 | — | 0 | 1 |
| TYNDP 2026 NT+ | 3 | 25,7 | 0 | 25,7 | 25,7 – 32,7 | 0 | 3 |
| POMMES sur le TYNDP 2026 | 132 | 18,8 | 0 | 18,8 | 4,7 – 48,2 | 6 % | 25 % |
| fos-sur-mer | 6 | 54,8 | 20,9 (15 h) | 34,8 | 50,9 – 58,3 | 6 | 6 |

Les deux dernières colonnes comptent des **séries du plan d'expérience** (scénarios × années météo, contextes de gaz
et de demande pour le jeu POMMES), pas des probabilités : 25 % veut dire « un quart des séries calculées ».

- **Le verdict dépend du jeu de prix.** Au coût TYNDP 2030, seule la série centrale de fos-sur-mer couvre le coût, et
  par ses 15 heures au plafond (38 % du revenu) : sans elles, elle est juste à l'équilibre. Au prix observé des
  systèmes européens en 2025, les deux jeux TYNDP passent (de justesse pour le TYNDP 2026), le jeu POMMES pour un
  quart de ses séries. Dans le jeu POMMES, le prix du gaz et l'année météo font varier le revenu de 5 à 48 €/kW/an.
- **En 2040**, les écarts se creusent : TYNDP 2026 NT+ 36,3 (33,0 sans ses 3 heures au plafond), TYNDP 2024 NT 44,7
  dont 15,2 gagnés en 42 heures au plafond, ses scénarios DE et GA 11 à 23 ; POMMES 16,6 ; fos-sur-mer 42,4 (25,1
  sans ses 24 heures au plafond). Ces revenus de 2040 sont comparés au coût d'une batterie de 2030.
- **Le n-ième GW**, séries centrales de 2030 seulement. Avec la pente calibrée, 1,8 €/MWh par GW déchargé, une flotte
  de 10 GW gagne 29 à 36 % de moins par kW qu'une batterie seule (TYNDP 2026 : 25,7 → 16,9 €/kW/an ; 14 % seulement
  pour fos-sur-mer, aux écarts plus larges). Taille de flotte rentable, batterie de 2 h, **avec / sans les heures au
  plafond** (fourchette sur s = 1,3 – 2,7) :

| coût | TYNDP 2024 | TYNDP 2026 NT+ | POMMES sur le TYNDP 2026 | fos-sur-mer |
|---|---|---|---|---|
| TYNDP 2030 (34,8 €/kW/an) | 0 / 0 | 0 / 0 | 0 / 0 | > 33 GW / ≈ 0 |
| NREL 2030 (40,9) | 0 / 0 | 0 / 0 | 0 / 0 | 24 GW (16 – 33) / 0 |
| Europe 2025 (25,1) | **8 GW (5 – 11) / 3 GW (2 – 4)** | 0,5 / 0,5 GW | 0 / 0 | > 33 GW / 14 GW (9 – 20) |
| Chine 2025 (10,7) | > 33 GW / 28 GW (19 – 39) | 24 GW (16 – 34) | 13 GW (9 – 18) | > 33 GW |

  Les heures au plafond portent l'essentiel des flottes rentables là où elles existent : au coût Europe 2025, la flotte
  rentable du TYNDP 2024 passe de 8 à 3 GW sans ses 2 heures au plafond ; au coût NREL, celle de fos-sur-mer de 24 GW à
  rien. Contrôle : laissé libre de dimensionner, pommes construit 8,2 GW pour le TYNDP 2024 au coût Europe 2025 (la
  courbe en donne 8,1), et 3,0 GW sans ses heures au plafond (la courbe : 3,0). Ces tailles sont inversement proportionnelles à `s`.

## Limites

- **Une seule année de prix** : le revenu de 2030 (ou de 2040) est tenu sur les 25 ans de la batterie ; 2040 est comparé
  au coût d'une batterie du millésime 2030.
- **L'usure** : 360 à 460 cycles complets par an (séries centrales de 2030, 2 h), sans coût par cycle ni durée de vie
  raccourcie.
- **Le coût du capital** : 4 % est un taux de planificateur (7 % : 46,5 €/kW/an ; 15 ans : 48,7, contre 34,8).
- **Le coût central** est celui de pommes-tyndp, pas celui du document du TYNDP 2024 (36,2 €/kW/an pour 2 h).
- **Prévision parfaite**, pas horaire, prix de modèle : plancher à 0 €/MWh (jamais de prix négatif), plafond de
  défaillance (3 000 €/MWh ; 1 000 à 2 864 dans le TYNDP 2026).
- **Le n-ième GW** n'est calculé que sur les séries centrales de 2030, avec une pente unique (elle baisse quand la
  flotte grandit : voir la calibration).
- Pas de services système, de mécanisme de capacité ni de tarif de réseau.
