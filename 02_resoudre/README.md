# Cas 2 — Résoudre plus vite sans changer la décision : un parc à dimensionner sur plusieurs années météo

Point d'entrée : le notebook [`notebook.ipynb`](notebook.ipynb) (le récit, en anglais). Pas de page « jouer » avant le
cours.

Pour décider quelle puissance de turbines de pointe et de batteries ajouter au parc français de 2035, le modèle doit
voir plusieurs années météo à la fois, et il devient lourd. Quelle méthode donne une décision presque aussi bonne, plus
vite : regrouper les heures, découper le problème par année météo (la décomposition de Benders), ou les deux ? Jusqu'où
peut-on simplifier le problème avant que la décision change ?

**Un cas méthodologique.** Ce qu'on juge, ce sont les méthodes de résolution, pas le parc. Le même problème est résolu
de cinq façons :

- le **monolithe** : le programme linéaire entier, toutes les heures de toutes les années météo, résolu d'un seul coup
  par HiGHS ;
- les **blocs d'heures** (`relax_hours` de pommes) : chaque bloc de 2, 3, 6 ou 24 heures consécutives devient un seul
  pas de temps. Le problème devient plus permissif : son coût est une **borne inférieure** du vrai coût (le vrai coût ne
  peut pas descendre en dessous), mais sa décision peut être mauvaise ;
- **Benders** (`solve_benders`) : un problème maître choisit les capacités ; un sous-problème par année météo joue
  l'exploitation heure par heure à capacités fixées et lui renvoie une coupe, faite du coût de l'année et de la valeur
  d'un MW de plus ;
- **Benders multi-fidélité** (`solve_benders_multi_fidelity`) : Benders sur des blocs de 24 h, puis de 6 h, puis au pas
  horaire, chaque étage partant des coupes du précédent ;
- la **méthode graphique**, sous Excel : la monotone de la demande résiduelle (ses heures classées de la plus forte à
  la plus faible), lue au nombre d'heures par an au-delà duquel un MW de turbine se paie.

**Périmètre.** La France de 2035 seule, sans échanges avec ses voisins (les représenter est la question du cas 3), avec
le parc du TYNDP 2026 NT+ (le plan décennal du réseau européen, scénario National Trends+) fixé, sauf deux capacités que
le modèle choisit : une turbine de pointe au gaz et des batteries. Trois années météo du PECD 2026 (la base climatique
européenne) partagent ces capacités. Prévision parfaite. **Un cas d'école, pas une prévision.**

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle et la grille les lisent |
| `model.py` | `modele` (le modèle pommes_craft d'une liste d'années météo), `resoudre` (une résolution par l'une des quatre méthodes), `cout_decision` (une décision rejouée au pas horaire), `point_bande` (la turbine imposée, les batteries réoptimisées), `duales_turbine`, `revenu_turbine`, `residu`, et pour l'ouverture `sous_problemes` et `evaluer` |
| `grid.py` → `results.json`, `results.csv`, `residu_3_annees.csv` | les 30 résolutions, l'une après l'autre dans un seul processus ; une relance reprend où la grille s'était arrêtée ; les deux CSV s'ouvrent dans un tableur réglé en français (séparateur `;`, virgule décimale) |
| `methode_graphique_xlsx.py` → `methode_graphique.xlsx` | la méthode graphique sous Excel : la monotone et la lecture de la turbine, par formules, pour les deux futurs |
| `benders_maison.py` | le corrigé de l'ouverture : son propre Benders, en une trentaine de lignes |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties (une année météo résolue en direct) |
| `page_modele.html` | le squelette du gabarit, gardé pour les contrôles du dépôt : la page n'est pas construite |

## Le modèle

**Le système** vient de la brique commune `pommes_cases.systeme_fr`, comme dans les cas C, L et 3 : parc et demande du
TYNDP 2026 NT+ de 2035 (nucléaire 63,0 GW, solaire 72 GW, éolien 37,6 GW à terre et 10,8 GW en mer, cycles combinés
6,55 GW, turbines au gaz 0,64 GW, fioul 1,33 GW, lacs 9,85 GW, STEP 4,2 GW, effacements 6,6 GW à 350 €/MWh), facteurs de
charge du PECD 2026 de chaque année météo. La France est seule : aucun échange avec les voisins. Une coupure coûte
3 000 €/MWh (futur A) ou 20 000 €/MWh (futur B) ; l'écrêtement est gratuit. Le modèle est **natif** : aucun crochet,
pour que `solve_benders` de pommes le prenne tel quel.

**Ce que les années météo changent, et ce qu'elles ne changent pas.** Une année météo change le vent, le soleil et la
température, donc la demande. L'hydraulique (fil de l'eau, eau des lacs), les autres productions et la disponibilité du
nucléaire sont **les mêmes dans toutes** : la moyenne des trois années publiées (`systeme_fr.communs` ; pour le
nucléaire, l'enveloppe semaine par semaine de sa production dans le TYNDP, qui porte le calendrier des arrêts).

**La demande** est la demande native que le TYNDP 2026 publie pour ses trois années de 2035 (WS032, WS037, WS059). Les
27 autres années du PECD, qui ne servent qu'à mesurer la taille du problème (10 et 30 années), n'ont pas de demande
publiée : elle est reconstruite sur leur température par la régression du cas C (une part fixe et une part
thermosensible). Dans les deux cas s'y ajoute la recharge des véhicules électriques du TYNDP.

**Les lacs** ont un budget d'eau annuel (`max_yearly_production` de pommes_craft) : la somme des 53 budgets
hebdomadaires du TYNDP, utilisable à tout moment de l'année. C'est natif, donc accepté par Benders ; le budget semaine
par semaine des cas C, L et 3 est un crochet, que `solve_benders` ne prend pas. **Ce que coûte ce choix**, mesuré au
monolithe sur les trois années, au futur A. Avec un budget par semaine, le coût monte de 3,3 % (15 123,0 M€ au lieu de
14 632,8 M€) : c'est le niveau du coût qui bouge, parce que le modèle à la semaine a moins de latitude ; ce n'est pas
une erreur de décision. La décision optimale change peu : la turbine passe de 2,83 à 2,53 GW et les batteries de
1,79 GW / 3,58 GWh à 2,57 GW / 7,72 GWh. Pour juger le choix du budget annuel avec le critère du cas (la bande
ci-dessous), on rejoue la décision du cœur dans le modèle à la semaine : elle y coûte 15 136,7 M€, soit +0,091 % de
plus que la meilleure décision à la semaine. Elle reste dans la bande, de peu.

**Les deux capacités que le modèle choisit**, chacune avec son coût annuel (une annuité, pas un investissement) :

- la **turbine de pointe** au gaz : 54 698 €/MW/an (annuité de 600 000 €/MW sur 30 ans à 4 %, plus 20 000 €/MW/an de
  coût fixe, repris du cas C) et 170,2 €/MWh de gaz et de CO₂ (prix du TYNDP 2026 de 2035, rendement d'une turbine neuve
  de 42 %) ;
- les **batteries**, puissance et énergie choisies à part : 12 940 €/MW/an et 10 946 €/MWh/an (coûts du cas A, TYNDP
  2024), soit 34,8 €/kW/an pour une batterie de 2 h ; rendement aller-retour de 91 %.

Une seule année d'investissement ; chaque année météo est une année d'exploitation, et toutes partagent les mêmes
capacités. Le coût total est la somme des coûts des années, capacités comprises (une fois par année).

## Juger une décision

**Rejouer au pas horaire.** Une méthode rend une décision : une turbine et des batteries. Son coût vrai est celui de
l'exploitation heure par heure avec ces capacités imposées (`cout_decision`) ; à capacités fixées, le problème se sépare
en un programme par année météo. Les blocs d'heures ne donnent pas ce coût (le leur est une borne inférieure) ; Benders
le donne (sa borne supérieure), et le rejeu le confirme. Toutes les décisions du cœur sont rejouées, celle du monolithe
comprise : la rejouer redonne l'optimum, ce qui contrôle la façon de rejouer.

**La bande des décisions presque optimales, avec deux décisions.** Une décision est dans la bande si son coût rejoué
dépasse l'optimum de moins de 0,1 % (l'écart toléré large de Benders). Pour dessiner la bande, on suit la turbine : à
chaque turbine imposée, les batteries sont réoptimisées sur les trois années à la fois (`point_bande`), et la courbe
donne le surcoût du meilleur choix de batteries pour cette turbine. La bande est l'intervalle de turbines où cette
courbe reste sous 0,1 %. Une méthode se place à sa turbine et au coût rejoué de sa décision entière, turbine **et**
batteries : un point au-dessus de la courbe veut dire que ses batteries coûtent aussi. Turbine et batteries se
remplacent en partie le long de la courbe : au futur A, imposer 0 GW de turbine fait choisir 3,51 GW / 10,24 GWh de
batteries, imposer 5 GW n'en laisse que 0,33 GW / 0,65 GWh.

| turbine imposée (GW), futur A | 0 | 1,5 | 2,25 | **2,83** (optimum) | 4,0 | 5,0 |
|---|---|---|---|---|---|---|
| surcoût, batteries réoptimisées | +1,42 % | +0,202 % | +0,039 % | 0 | +0,105 % | +0,364 % |

| turbine imposée (GW), futur B | 0 | 6,5 | 7,5 | **8,25** (optimum) | 9,0 | 10,5 |
|---|---|---|---|---|---|---|
| surcoût, batteries réoptimisées | +13,63 % | +0,508 % | +0,156 % | 0 | +0,043 % | +0,231 % |

Lue sur les cordes entre ces points, la bande va de **1,97 à 3,94 GW** au futur A et de **7,77 à 9,46 GW** au futur B.
Le coût est convexe : la vraie bande est un peu plus large.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python 02_resoudre/model.py                    # une année météo, d'un bloc, sous les deux futurs
python 02_resoudre/grid.py --essai             # contrôle de la chaîne : une année, 15 travaux ; n'écrit rien
python 02_resoudre/grid.py                     # la grille : 30 résolutions → results.json, results.csv
python 02_resoudre/benders_maison.py 1 B       # l'ouverture : son propre Benders, une année, futur B
pip install openpyxl==3.1.5                    # absent de requirements.txt (un venv à part suffit) ; le .xlsx est versionné
python 02_resoudre/methode_graphique_xlsx.py   # la feuille Excel de la méthode graphique (recalculée par LibreOffice s'il est là)
python 02_resoudre/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace 02_resoudre/notebook.ipynb
python tests/test_cas_2.py                     # dix contrôles
```

**Temps et mémoire mesurés** le 23/11/2026 (HiGHS 1.15.1, pommes 0.11.0, MacBook Pro M3 Max partagé avec d'autres
calculs, grille au commit `91268a1`) : la grille, 23 min 11 s de calcul, avec une mémoire de 2,41 Go au plus
(l'empreinte physique du processus, celle du Moniteur d'activité, atteinte par le monolithe sur 10 années). Tous les
temps de ce README viennent de cette même grille, et ses trois lancers répétés varient de moins de 2 %. D'une grille à
l'autre, en revanche, un même calcul peut varier d'un facteur 4 : sur le même modèle, le monolithe du futur B a pris
52,5 s dans la grille précédente (`results.json` du commit `9be3537`) et 13,3 s dans celle-ci. Les rapports entre
méthodes d'une même grille se comparent ; une seule mesure de temps ne fait pas un classement. `results.json` est
versionné : le notebook n'a pas besoin de la grille. Il garde le commit, les versions des bibliothèques, l'empreinte
(sha256) des fichiers dont dépendent les résultats, et la licence de chaque jeu de données.

**Sur un portable de 8 Go.** Une année météo à la fois, comme le notebook : environ 0,7 Go d'empreinte et 2,3 à 2,8 Go
de mémoire résidente pour une suite de résolutions d'une année dans un même processus (le test : 0,70 Go et 2,35 Go,
puis 0,72 Go et 2,77 Go avec un contrôle de plus). Trois années, enchaînées dans un même processus (monolithe, blocs et
rejeux) : 1,0 Go d'empreinte et 3,1 Go de mémoire résidente ; relancer le noyau entre deux essais de trois années. Ne
pas lancer `grid.py` : selon le passage, sa mémoire résidente monte à 5,3 ou 6,1 Go et son empreinte à 1,7 ou 2,4 Go
(macOS ne reprend qu'à la demande les pages que le processus a libérées).

**Données et licences.** Le parc, la demande et la recharge des voitures viennent du TYNDP 2026 (`data/systeme` :
« TYNDP 2026 Scenarios », ENTSO-E et ENTSOG, version provisoire de juin 2026, CC BY 4.0). Les facteurs de charge et la
température viennent du PECD 2026, la base de données climatique paneuropéenne du TYNDP 2026 (`data/meteo`, jeu
`pecd2026` : « TYNDP 2026 Scenarios », ENTSO-E et ENTSOG ; Copernicus Climate Change Service (C3S), Pan-European
Climate Database v4.2 ; CC BY 4.0). `residu_3_annees.csv` et la feuille « résidu » de `methode_graphique.xlsx`
redistribuent des données dérivées de ces deux sources : la demande résiduelle, calculée par le cas. Pour les
réutiliser, citer ces deux attributions. `results.json` garde le titre, la licence, l'attribution et l'empreinte de
chaque jeu lu.

**La grille tourne dans un seul processus**, une résolution après l'autre, et **reprend où elle s'était arrêtée** :
après chaque résolution, `.grid_brut.json` (hors git) garde ce qui est fait et le commit du code ; une relance sur le
même commit, sans fichier du cas modifié, ne calcule que ce qui manque (`--neuf` recommence tout, `--tables` refait les
tables sans rien résoudre). Chaque résolution donne son temps (à partir du jeu de paramètres pommes déjà construit,
médiane de trois lancers pour le monolithe et Benders 1e-4 au futur A) et le pic de mémoire du processus pendant
qu'elle tourne (`memoire_go`), dont ce qu'il occupait déjà au départ (`memoire_depart_go`).

## Ce que dit le cas

Trois années météo (WS032, WS037, WS059) ; « coût de la méthode » : le coût que la méthode annonce, comparé à l'optimum
(négatif pour les blocs : une borne inférieure) ; « surcoût rejoué » : le coût de sa décision rejouée au pas horaire,
comparé à l'optimum. En gras : dans la bande (moins de 0,1 %). Les blocs de 2 h sont aussi résolus décalés d'une heure,
pour voir si leur décision dépend du calage des blocs sur les pointes.

**Futur A, une coupure à 3 000 €/MWh** (optimum : 14 632,8 M€ sur les trois années)

| méthode | turbine (GW) | batteries (GW / GWh) | coût de la méthode | surcoût rejoué | temps |
|---|---|---|---|---|---|
| monolithe | 2,83 | 1,79 / 3,58 | optimum | **0** | 21,6 s |
| Benders, écart 1e-4 (15 itérations) | 2,93 | 1,61 / 3,76 | +0,0033 % | **+0,0033 %** | 26,2 s |
| multi-fidélité, écart 1e-4 (17 itérations) | 2,72 | 1,82 / 3,70 | +0,0025 % | **+0,0025 %** | 24,6 s |
| blocs de 2 h | 2,72 | 1,12 / 2,25 | −0,58 % | **+0,049 %** | 7,0 s |
| blocs de 2 h, décalés d'une heure | 2,73 | 0,79 / 2,06 | −0,87 % | **+0,092 %** | 6,9 s |
| blocs de 3 h | 2,44 | 0,77 / 2,32 | −1,42 % | +0,142 % | 4,2 s |
| blocs de 6 h | 1,85 | 0 | −3,50 % | +0,666 % | 2,3 s |
| blocs de 24 h | 1,96 | 0 | −10,20 % | +0,602 % | 1,4 s |

**Futur B, une coupure à 20 000 €/MWh** (optimum : 15 626,2 M€)

| méthode | turbine (GW) | batteries (GW / GWh) | coût de la méthode | surcoût rejoué | temps |
|---|---|---|---|---|---|
| monolithe | 8,25 | 6,82 / 23,20 | optimum | **0** | 13,3 s (un lancer) |
| Benders, écart 1e-4 (15 itérations) | 8,25 | 6,59 / 22,54 | +0,0026 % | **+0,0026 %** | 25,7 s |
| multi-fidélité, écart 1e-4 (17 itérations) | 8,28 | 6,39 / 21,89 | +0,0054 % | **+0,0054 %** | 26,9 s |
| blocs de 2 h | 9,17 | 3,56 / 7,11 | −1,12 % | +0,710 % | 6,3 s |
| blocs de 2 h, décalés d'une heure | 8,22 | 5,12 / 20,46 | −0,37 % | +0,386 % | 6,6 s |
| blocs de 3 h | 7,84 | 6,61 / 19,83 | −1,83 % | +0,329 % | 4,1 s |
| blocs de 6 h | 10,87 | 0 | −4,13 % | +0,970 % | 2,3 s |
| blocs de 24 h | 1,96 | 0 | −15,91 % | +24,05 % | 1,3 s |

- **Le verdict.** À 3 000 €/MWh, la décision des blocs de 2 h reste dans la bande de justesse, selon le calage des
  blocs : +0,049 % tels quels, +0,092 % décalés d'une heure. Sa marge passe de 51 % à 8 % du seuil. Elle vient en
  7,0 s au lieu de 21,6 s pour le monolithe ; dès 3 h, la décision sort de la bande. À 20 000 €/MWh, aucun bloc ne
  suffit : la décision dépend de quelques heures d'une seule pointe, que les blocs lissent.
- **Benders et la multi-fidélité restent dans la bande par construction.** Leur écart toléré (10⁻⁴) est sous le seuil
  de la bande (10⁻³), et leur décision, rejouée, coûte leur borne supérieure.
- **La bande ne se connaît que grâce aux méthodes exactes.** Le surcoût d'un bloc se mesure contre l'optimum du
  monolithe. Sans lui, les blocs n'ont que leur propre borne inférieure et le coût rejoué de leur décision : pour les
  blocs de 2 h du futur A, ces deux nombres ne garantissent qu'un écart de 0,63 %, six fois le seuil.
- **La borne inférieure descend avec la taille des blocs** (de −0,58 % à −10,20 %, puis de −1,12 % à −15,91 %), mais
  la qualité de la décision ne suit pas cet ordre. Avec des blocs de 24 h, la journée est lissée : il n'y a plus aucune
  coupure, et le problème relâché est le même dans les deux futurs (13 140,3 M€, 1,96 GW de turbine). Au futur B, sa
  décision coûte 24 % de plus que l'optimum.
- **Benders n'est pas plus rapide sur trois années** : 26,2 s contre 21,6 s pour le monolithe au futur A, 25,7 s contre
  13,3 s au futur B. Le gain vient avec le nombre d'années (ci-dessous).

### Pourquoi des blocs de 2 h font pire que des blocs de 3 h à 20 000 €/MWh

Ce n'est pas un défaut de la méthode de contrôle, deux vérifications le montrent.

- **La façon de rejouer.** Rejouée, la décision du monolithe redonne l'optimum, et celle de Benders sa borne
  supérieure (écart nul à 10⁻⁴ % près, `ecart_rejeu_pct`). Rejouée seule, batteries réoptimisées, la turbine des blocs
  de 2 h coûte +0,055 % et celle des blocs de 3 h +0,083 % : les deux turbines sont dans la bande, et l'ordre s'inverse.
  L'erreur est dans les batteries.
- **L'alignement des blocs sur la pointe de WS037.** Décalés d'une heure, les blocs de 2 h donnent une autre décision
  (8,22 GW de turbine, 5,12 GW / 20,46 GWh de batteries) et un surcoût de +0,386 %, toujours au-dessus des +0,329 % des
  blocs de 3 h. Année par année, la décision des blocs de 2 h perd 309,7 M€ sur WS037 et en regagne 86,2 sur WS032 et
  112,6 sur WS059 ; décalés, 142,0 M€ sur WS037.

**Une observation sur ces décisions, pas une loi.** Regardons la durée des batteries (énergie divisée par puissance).
Dans cinq des six décisions par blocs qui construisent des batteries, elle est un multiple exact de la taille du bloc :
2,0 h pour les blocs de 2 h sous les deux futurs, 4,0 h pour les blocs de 2 h décalés au futur B, 3,0 h pour les blocs
de 3 h. Dans le problème relâché, une batterie se charge et se décharge par blocs entiers, ce qui peut y pousser.
L'optimum horaire du futur B veut des batteries de 3,4 h pour passer la longue pointe de WS037, et les blocs de 3 h en
tombent le plus près ; au futur A, il en veut de 2,0 h, et les blocs de 2 h le rejoignent. Mais la sixième décision ne
suit pas : décalés d'une heure au futur A, les blocs de 2 h donnent des batteries de 2,62 h. Rien n'oblige donc la durée
à être un multiple du bloc ; c'est une piste pour lire ces décisions, pas une explication générale.

### La taille : 3, 10 et 30 années météo (futur A, écart 1e-4)

| méthode | années | variables | itérations | temps | mémoire (au départ) | turbine (GW) |
|---|---|---|---|---|---|---|
| monolithe | 3 | 552 030 | — | 21,6 s | 0,94 Go (0,38) | 2,83 |
| Benders | 3 | — | 15 | 26,2 s | 0,59 Go (0,48) | 2,93 |
| monolithe | 10 | 1 840 065 | — | 204,3 s | 2,41 Go (0,94) | 2,95 |
| Benders | 10 | — | 14 | 85,4 s | 0,95 Go (0,69) | 2,96 |
| Benders | 30 | — | 12 | 213,8 s | 1,64 Go (0,79) | 5,33 |

Le monolithe passe de 21,6 à 204,3 s quand on passe de 3 à 10 années ; Benders, de 26,2 à 85,4 s, avec moins
d'itérations. À 10 années, Benders va 2,4 fois plus vite et prend 2,5 fois moins de mémoire. Sur 30 années, il tient
en 213,8 s. La mémoire est celle du processus qui enchaîne les résolutions : elle comprend ce qu'il occupait déjà (entre
parenthèses), et les trois grosses résolutions passent en dernier, la plus grosse à la fin, pour que l'une ne compte
pas dans la suivante. La turbine change avec le nombre d'années : chaque année ajoutée apporte ses propres pointes,
avec une demande reconstruite par une régression. C'est une autre décision, pas une autre méthode.

### Les valeurs duales de la turbine, et ce qu'elle gagne

La pente d'une coupe de Benders est faite de valeurs duales : la valeur d'un MW de turbine de plus dans chaque année
météo, somme sur les heures de la valeur duale de sa contrainte de capacité (`duales_turbine`). **À l'optimum, leur
somme égale le coût annuel de la turbine multiplié par le nombre d'années** (son coût réduit est nul). Vérifié en
2035 :

| €/MW | WS032 | WS037 | WS059 | somme | coût annuel × 3 |
|---|---|---|---|---|---|
| futur A | 27 927 | 76 587 | 59 580 | 164 094 | 164 094 |
| futur B | 0 | 160 791 | 3 304 | 164 094 | 164 094 |

L'écart relatif est de l'ordre de 10⁻¹⁵ sous les deux futurs. Au futur A, WS037 porte 47 % de la valeur de la turbine ;
au futur B, 98 % : une seule pointe dimensionne, c'est elle que les blocs lissent. La même dualité dit que la turbine
gagne exactement son coût annuel (54 698 €/MW/an) sur les prix du modèle : au futur A, 72 % de cette somme vient des
14 heures par an payées au coût d'une coupure, et il lui reste 15 081 €/MW/an sans elles ; au futur B, 21 648 €/MW/an
sans les 1,7 heure par an au coût d'une coupure.

### La méthode graphique

Un MW de turbine se paie s'il évite au moins F / (V − c) heures de coupure par an (F : coût annuel, V : coût d'une
coupure, c : coût variable), soit 19,3 h par an au futur A et 2,8 h au futur B. On lit la monotone de la demande
résiduelle des trois années (pointe : 38,07 GW) à ce rang, puis on retire les flexibilités comptées à la pointe :

| | résidu lu sur la monotone | lacs, STEP et effacements à leur puissance | effacements seuls | programme linéaire : turbine + batteries |
|---|---|---|---|---|
| futur A | 22,23 GW | 1,58 GW | 15,63 GW | 2,83 + 1,79 GW |
| futur B | 30,39 GW | 9,74 GW | 23,79 GW | 8,25 + 6,82 GW |

L'encadrement est très large parce que les lacs et les stockages ont une énergie limitée, que seul le programme linéaire
voit. La méthode graphique ignore aussi les batteries nouvelles : au futur B, le programme linéaire choisit une turbine
(8,25 GW) **sous** la lecture la plus optimiste, parce qu'il construit en même temps 6,82 GW de batteries ; c'est la
somme des deux puissances, 15,07 GW, qui tombe dans l'encadrement. C'est ce qu'explique la personne du groupe qui tient
la feuille Excel.

## Limites

- **Un cas d'école, pas une prévision.** Le parc est celui d'un scénario (TYNDP 2026 NT+, version provisoire de juin
  2026) ; la turbine et les batteries choisies ici ne disent pas ce qu'il faudrait construire en France en 2035.
- **La France seule.** Sans voisins, la France couvre ses pointes seule : la turbine est plus grosse qu'avec des
  échanges. On compare des méthodes sur un même problème : la limite pèse sur la décision, pas sur le classement des
  méthodes.
- **Trois années météo** pour le cœur. Une seule pointe (WS037) porte presque toute la valeur de la turbine au futur
  B ; un autre jeu d'années donnerait une autre turbine (10 et 30 années le montrent). Les 27 autres années ont une
  demande reconstruite par une régression, qui extrapole sous −4,1 °C de température lissée (cas C).
- **L'hydraulique et le nucléaire sont les mêmes chaque année** : une année sèche, ou une faible disponibilité du
  nucléaire, ne sont pas représentées. Les lacs ont un budget annuel (son effet est chiffré plus haut).
- **Prévision parfaite**, ni réseau intérieur, ni réserves, ni pannes, ni contraintes dynamiques des centrales.
- **Les temps dépendent de la machine et de sa charge** : ils viennent d'une même grille, sur un portable partagé avec
  d'autres calculs. D'une grille à l'autre, un même calcul peut varier d'un facteur 4 (plus haut) : les rapports entre
  méthodes d'une même grille sont plus sûrs que les valeurs. Le monolithe du futur B n'a eu qu'un lancer.
- **La mémoire est mesurée dans un seul processus** : le pic comprend ce que le processus occupait déjà au départ.
  Mesurée processus par processus, elle serait un peu plus basse pour les résolutions de fin de grille.
- **La bande est lue sur des cordes** entre cinq points et l'optimum : la vraie bande est un peu plus large.

## Pour les groupes qui vont vite

Le cœur minimise le coût moyen des années météo, à poids égaux, sans discuter ce choix. L'ouverture lève cette
hypothèse, laisse au groupe une étape à écrire, et relie la turbine aux deux autres cas méthodologiques. Rien de long
n'est précalculé dans `results.json` : la réponse est au groupe.

**Second étage : décider pour l'année moyenne, ou contre la pire ?** On change l'objectif du monolithe par un crochet
sur le coût de chaque année (la variable `annualised_totex` de pommes), posé juste avant la résolution
(`pommes_cases.solve.solve_with_extra_constraints`) :

- les **poids officiels** des années météo (`pommes_cases.meteo.ws_poids(2035)` : 0,24 pour WS032, 0,43 pour WS037,
  0,33 pour WS059), au lieu d'un tiers chacune ;
- la **pire année** : une variable au-dessus du coût de chaque année, qu'on minimise (trois lignes de plus) ;
- la **moyenne des deux pires années** sur trois (une CVaR : quatre variables, trois lignes).

Le critère change-t-il la décision assez pour la faire sortir de la bande ? Pour le dire, la juger comme les méthodes :
rejouer au pas horaire sa turbine et ses batteries (`cout_decision`), puis comparer son coût moyen, à poids égaux, à
l'optimum du cœur. Regarder la turbine seule ne suffit pas : une turbine dans l'intervalle de la bande (1,97 à 3,94 GW
au futur A) peut venir avec des batteries qui coûtent. Puis retourner la question : que gagne chaque critère sur ce
qu'il vise (le coût de la pire année, la moyenne des deux pires), par rapport à la décision du cœur ? La réponse
serait-elle la même au futur B, où une seule année porte presque toute la valeur de la turbine ? Avec la pire année ou
la CVaR, le monolithe met plusieurs minutes : une résolution à la fois.

Les poids officiels entrent dans pommes (`operation_year_weight`), donc dans `solve_benders` ; la pire année et la CVaR
n'y entrent pas, car `solve_benders` minimise une somme pondérée. Seul le problème maître change : un Benders écrit par
le groupe les traite.

**Une étape laissée au groupe**, au choix :

- **écrire son propre Benders** (recommandé). Fournies dans `model.py` : `sous_problemes` (un programme pommes par
  année météo, la turbine et les batteries fixées par trois contraintes dont on change le second membre) et `evaluer`
  (le coût de l'année et ses pentes, les valeurs duales de ces contraintes). Le groupe écrit le problème maître en
  linopy (trois capacités, un coût par année, l'objectif) et la boucle : évaluer chaque année, ajouter une coupe par
  année, résoudre le maître, comparer les bornes, garder le meilleur plan évalué. Corrigé : `benders_maison.py`, que
  le notebook exécute sur une année au futur B. Changer de critère, c'est changer trois lignes du maître
  (`python 02_resoudre/benders_maison.py 3 A pire`) ;
- **acheter la turbine par tranches de 250 MW** : une variable entière. Telle quelle, la réponse est l'une des deux
  tranches qui encadrent l'optimum ; à durcir avec plusieurs tailles de tranche ou un minimum de marche.

**Liens avec les deux autres cas méthodologiques.**

- **Avec le cas 1 (économie), le revenu manquant.** Sur les prix du modèle, la turbine gagne exactement son coût
  annuel, mais surtout pendant les heures au coût d'une coupure (72 % au futur A). Combien d'heures de coupure
  faudrait-il dans un prix publié pour la payer, et en trouve-t-on dans les jeux de prix du dépôt ?
- **Avec le cas 3 (modélisation), une simplification compte-t-elle plus que la méthode ?** Pour le dire, il faut la
  juger avec le critère du cas, pas sur le niveau du coût. Les lacs gérés à la semaine relèvent le coût de 3,3 % (mesuré
  plus haut), mais c'est le niveau du coût qui bouge : la décision du cœur, rejouée avec ce budget, ne coûte que
  0,091 % de plus que la meilleure décision à la semaine. Elle reste dans la bande, de peu, comme les blocs de 2 h.
  Une rampe ou une production minimale du nucléaire (`crochet_nucleaire` du cas 3) font-elles sortir la décision du
  cœur de la bande, rejouée dans le modèle qui les contient ? Attention : un crochet rend le modèle inaccessible à
  `solve_benders` ; on le mesure au monolithe, ou dans son propre Benders.
