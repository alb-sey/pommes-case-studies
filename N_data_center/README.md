# Cas N — Un data center sur le réseau : quelles flexibilités, quel raccordement, et que fait le n-ième GW au système ?

*Cas de vague 2 : un point de départ qui tourne, pas un cas fini. Les groupes construisent la suite pendant la semaine.*

Point d'entrée : le notebook [`notebook.ipynb`](notebook.ipynb) (le récit, en anglais) et la page « jouer »
[`page.html`](page.html). La note de fond [`note_data_centers.md`](note_data_centers.md) rassemble ce qu'on sait des
data centers et du système électrique (types et tailles, croissance, raccordement, règle irlandaise, Texas,
flexibilité, groupes de secours, mécanismes français), avec la source et le statut de chaque chiffre ; ses six volets
de recherche sont dans [`note_volets/`](note_volets/).

Les data centers sont les nouveaux gros consommateurs : 18 GW de demandes de raccordement signées chez RTE en mai 2026,
contre 5 GW fin 2024. Le cas pose trois questions : que peut offrir un site au système, et que lui rapporte chaque
levier ? Un raccordement limité aux heures tendues vaut-il le renforcement qu'il évite ? Et que fait au système le
n-ième GW de data centers ?

**Ce que le modèle voit, et ce qu'il ne voit pas.** POMMES voit l'**adéquation** : les heures de rareté, le délestage,
les prix, et ce qu'un gros bloc de demande rigide change à tout cela. C'est la « déstabilisation » que le cas mesure.
Il ne voit **ni la fréquence, ni l'inertie, ni les réserves, ni le réseau électrique** : une perte brutale de charge
(1 500 MW de data centers passés d'un coup sur leurs secours en Virginie, le 10/07/2024) ou les oscillations de
puissance d'un site d'entraînement IA relèvent d'études dynamiques, hors du cas. **Un cas d'école, pas une prévision.**

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le site et ses leviers (`Config`, `site`), le raccordement flexible (`crochet_site`, `heures_limitees`), la France de 2035 avec des data centers (`france`) |
| `grid.py` → `results.json` | la grille : 28 résolutions |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », FR/EN (`?lang=en`), hors ligne |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté |
| `note_data_centers.md`, `note_volets/` | la note de fond et ses six volets (sources, statuts) |

## Le modèle

**Le site** (`site`). Un data center de P = 100 MW de puissance raccordée demandée, qui consomme 85 MW en continu
(facteur de charge de 85 %, celui d'un site IA ; 50 % en variante, celui du parc mondial). Preneur de prix face à six
séries horaires françaises publiées, il ne revend rien : ses leviers servent à acheter moins aux heures chères. Chaque
configuration est une zone pommes (`pommes_cases.blocks.site_model`, comme les cas D et E) ; plusieurs tiennent dans
une résolution. Les leviers, de capacité imposée :

| levier | représentation | paramètres (`hypotheses.yaml`) |
|---|---|---|
| groupes de secours | production au coût de marche, plafond d'heures pleine puissance (crochet) | 360 €/MWh (carburant et CO₂), 0,8 t CO₂/MWh, ≤ 500 h/an (ICPE 2910) ou ≤ 50 h/an (règle américaine) |
| onduleurs | stockage de 5 min à pleine charge | rendement 91 % |
| batterie dédiée (variante) | stockage de 25 MW / 50 MWh, chiffré à part en annuités | coûts du TYNDP 2024 (cas A), 8 %, 25 ans |
| report du calcul | batterie virtuelle sans pertes, 3 % de la charge, 12 h | Ember 2026 ; Google 2021 |
| bridage | production virtuelle au coût du calcul perdu, ≤ 30 % de la charge | 620 €/MWh (borne haute de l'AIE) ; 150 et 350 en variante |
| arrêt | au-delà du bridage, au coût de la défaillance | 3 000 €/MWh |

Gain d'un levier = coût du site rigide − coût du site avec le levier (achats, carburant, calcul perdu compris).

**Le raccordement flexible.** Le crochet borne l'import du site à P toute l'année, et à C (60 à 100 % de P) pendant les
N heures de plus forte demande résiduelle française de la même année météo (demande + VE − PV − éolien du TYNDP 2026
NT+) : un proxy des heures où le réseau est contraint. N = 85, 177 ou 366 h/an : les heures limitées de l'étude de Duke
(2025) pour 0,25, 0,5 et 1 % de l'énergie annuelle. Le surcoût se compare au même site raccordé à 100 % ; l'économie,
à l'annuité du renforcement évité (300 k€/MW, valeur du cas M, statut `mémoire`) plus la part puissance du TURPE 7
HTB2 en pointe (11,28 €/kW/an).

**Le système** (`france`). La France de 2035 du cas L (`pommes_cases.systeme_fr` : parc fixé du TYNDP 2026 NT+, trois
années météo publiées empilées, voisins au prix horaire, défaillance à 3 000 €/MWh), à laquelle on ajoute 2 à 10 GW
moyens de data centers : en ruban (`rigide`) ; avec des groupes qui couvrent toute leur charge au-dessus de leur coût
de marche, sous le plafond d'heures (`groupes`) ; avec 3 % de calcul reporté dans la journée et 30 % de bridage au coût
du calcul perdu (`flexible`). On lit le coût du système, le prix moyen, les heures au-dessus de 300 €/MWh, le délestage
et la **profondeur** demandée : la plus forte baisse horaire (leviers plus délestage) rapportée à la charge des data
centers, et le nombre d'heures où elle dépasse 90 % (le critère de l'EPRI, 2026).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python N_data_center/model.py                # un point de chaque étage, ≈ 15 s
python N_data_center/grid.py --rapide        # contrôle d'installation : 5 résolutions, ≈ 1 min
python N_data_center/grid.py                 # la grille : 28 résolutions, ≈ 5 min
python N_data_center/build_page.py           # → page.html, à ouvrir dans un navigateur
python N_data_center/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace N_data_center/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille (le notebook refait en direct une
résolution du site, ≈ 5 s). Temps et mémoire mesurés (MacBook Pro M3 Max, pommes 0.11.0 / pommes_craft 0.6.0, HiGHS,
22/11/2026) : une résolution d'ordre de mérite (11 sites, 1,35 M variables) ≈ 5 s et ≈ 3,3 Go ; une résolution du
raccordement (7 à 15 sites, 0,9 à 1,7 M variables) 10 à 20 s ; une résolution du système (trois années météo, 1,05 M
variables) ≈ 7 s et 2,6 Go ; la grille entière ≈ 5 min dans un seul processus, dont la mémoire monte jusqu’à ≈ 7 Go
(les résolutions successives ne la rendent pas toute). 16 Go de mémoire vive suffisent largement ; avec 8 Go, lancer
les étages un par un.

## Ce que dit le point de départ

**1. Les flexibilités du site, sur l'énergie seule** (gain en k€/an, `results.json`, table `merite`) :

| levier | tyndp2026 2030 | tyndp2026 2035 | tyndp2026 2040 | tyndp2024 2030 | PPE g30 +7,5 % 2035 | fos-sur-mer 2030 |
|---|---|---|---|---|---|---|
| onduleurs (5 min) | 94 | 90 | 132 | 123 | 114 | 202 |
| report du calcul (3 %) | 271 | 241 | 364 | 304 | 291 | 482 |
| bridage à 620 €/MWh | 0 | 0 | 431 | 121 | 339 | 885 |
| groupes ≤ 500 h | 0 | 52 | 4 127 | 449 | 1 336 | 3 281 |
| tous les leviers existants | 365 | 382 | 4 514 | 845 | 1 673 | 3 798 |
| batterie dédiée 2 h (brut) | 623 | 589 | 893 | 806 | 725 | 1 350 |

Les groupes ne tournent que si le prix dépasse leur coût de marche : 0 h en 2030 et 6 h en 2035 (série centrale), 2 à
27 h dans les séries qui ont des heures au plafond, 213 h sur la série 2040 du TYNDP 2026 (14 kt de CO₂). Les leviers
de type stockage (onduleurs, report du calcul) gagnent sur l'écart de prix entre heures, peu mais tous les jours. Pour
comparaison, hors modèle : 85 MW de groupes certifiés au mécanisme de capacité rapporteraient 2,4 M€/an (28 183 €/MW,
CRE 2026-147) ; la batterie de 25 MW, 2,3 M€/an en réserve primaire (≈ 92 k€/MW/an), pour une annuité de 1,25 M€/an,
que l'arbitrage seul (0,6 à 1,4 M€/an) ne paie pas toujours. **Sur l'énergie seule, la flexibilité d'un data center
rapporte peu ; la capacité et les réserves rapportent un ordre de grandeur de plus.**

**2. Le raccordement flexible** (surcoût en k€/an face au même site raccordé à 100 %, série tyndp2026 2035, leviers
existants) :

| C | 85 h limitées | 177 h | 366 h | renforcement et TURPE évités |
|---|---|---|---|---|
| 90 % | 0 | 0 | 0 | 364 |
| 80 % | 34 | 86 | 170 | 729 |
| 70 % | 162 | 421 | 969 | 1 093 |
| 60 % | 294 | 767 | 1 785 | 1 458 |

À 90 %, le site qui consomme 85 MW n'a rien à couvrir : la puissance demandée dépasse la puissance consommée (le
premier constat de la note). En dessous, les groupes couvrent presque tout l'écart (à C = 60 % et 366 h, 8 400 MWh,
99 h pleine puissance, 6,7 kt de CO₂). Plafonnés à 50 h (règle américaine), ils laissent le bridage prendre le
relais au-delà ; sans groupes, le même raccordement à 60 % coûte 0,8 à 3,9 M€/an de calcul bridé. Avec la batterie
dédiée, le surcoût baisse d'un quart à un tiers. Les séries 2030 et 2040 donnent le même ordre de grandeur (en 2040,
les groupes tournent déjà pour le prix aux heures limitées, le surcoût est plus faible).

**3. Le système français de 2035** (moyenne des trois années météo) :

| | 0 GW | 2 GW | 4 GW | 6 GW | 8 GW | 10 GW |
|---|---|---|---|---|---|---|
| prix moyen (€/MWh) | 49,7 | 50,3 | 50,9 | 51,7 | 52,6 | 53,3 |
| heures ≥ 300 €/MWh | 5,0 | 5,3 | 6,7 | 7,7 | 10,7 | 16,3 |
| délestage (GWh/an) | 0 | 0 | 0,2 | 1,2 | 4,0 | 8,0 |
| exports (TWh) | 65,8 | 55,7 | 46,3 | 37,8 | 30,3 | 23,8 |
| profondeur demandée (max des 3 années) | — | 0 % | 13 % | 42 % | 56 % | 65 % |

Chaque tranche de 2 GW rigides coûte au système 50 à 53 €/MWh consommé : le parc fixé du TYNDP a un fort excédent, et
les data centers prennent surtout sur les exports. Le délestage n'apparaît que dans une année météo (WS037), jusqu'à
6,5 GW à 10 GW de data centers. Avec des groupes, il disparaît (les groupes tournent 9 h dans cette année, jusqu'à
78 % de la charge) ; avec du calcul flexible, il baisse. Le système gagne 21 M€/an avec des groupes et 47 M€/an avec du
calcul flexible à 10 GW, soit 2 à 5 k€ par MW et par an : bien moins que la capacité. **À parc fixé, la France de 2035
ne demande jamais aux data centers plus de 90 % de baisse ; la plus forte est de 65 à 78 %.** C'est la question de
l'EPRI posée à la France, avec un parc qui ne vieillit pas et ne ferme rien : la piste 3 la rend plus dure.

## Limites

- Adéquation seulement : ni fréquence, ni inertie, ni réserves, ni réseau ; le raccordement flexible est un proxy.
- Les heures limitées sont celles de la demande résiduelle française du TYNDP ; pour les séries tyndp2024, etage1 et
  fos-sur-mer, l'étage raccordement n'est pas calculé (leurs années météo ne correspondent pas).
- Charge plate : aucune source primaire trouvée sur le profil horaire d'un centre classique.
- Coût du renforcement sans source relue (`mémoire`) ; coût du calcul perdu en paramètre ; coût de marche des groupes
  recalculé (300 à 400 €/MWh dans la note).
- Système à parc fixé, voisins qui ne réagissent que par la pente, prévision parfaite ; les leviers des data centers
  et les groupes sont imposés, aucun investissement.
- Revenus de capacité, de réserve et d'interruptibilité comptés hors modèle, pour comparaison.

## Pistes de mini-projet

Voir `card.yaml` : règle irlandaise (production ou stockage pilotable ≥ puissance d'import, vendu sur le marché, comme
la variante réglementaire du cas D) ; loi texane SB 6 (groupes mobilisables par le gestionnaire) ; profondeur
d'effacement avec un parc qui n'est pas figé (cas C) ; chaleur fatale (cas E) ; pays d'implantation ; hypothèses d'un
site réel.
