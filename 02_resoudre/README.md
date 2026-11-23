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
| `grid.py` → `results.json`, `results.csv`, `residu_3_annees.csv` | les 30 résolutions, l'une après l'autre dans un seul processus ; une relance reprend où la grille s'était arrêtée ; `results.csv` s'ouvre dans un tableur (séparateur `;`, virgule décimale) |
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
monolithe sur les trois années, au futur A : avec un budget par semaine, le coût monte de 3,3 % (15 123,0 M€ au lieu de
14 632,8 M€), la turbine passe de 2,83 à 2,53 GW et les batteries de 1,79 GW / 3,58 GWh à 2,57 GW / 7,72 GWh. La
turbine reste dans la bande des décisions presque optimales du futur A (ci-dessous) ; le coût, lui, bouge bien plus que
l'écart entre les méthodes exactes.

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
pip install openpyxl==3.1.5                    # absent de requirements.txt ; methode_graphique.xlsx est versionné
python 02_resoudre/methode_graphique_xlsx.py   # la feuille Excel de la méthode graphique
python 02_resoudre/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace 02_resoudre/notebook.ipynb
python tests/test_cas_2.py                     # huit contrôles
```

**Temps mesurés** le 23/11/2026 (HiGHS 1.15.1, pommes 0.11.0, MacBook Pro M3 Max partagé avec d'autres calculs, grille
au commit `84ed6f3`) : `model.py`, 7,6 s ; l'essai, 1 min 56 s ; la grille, 24 min 42 s au mur, avec une mémoire de
1,72 Go au plus (l'empreinte physique du processus, celle du Moniteur d'activité ; sa mémoire résidente est montée à
6,1 Go, des pages libérées que macOS reprend à la demande) ; le Benders maison, 24 s ; la feuille Excel, 0,8 s ; le
notebook, 36 s ; le test, 59 s. `results.json` est versionné : le notebook n'a pas besoin de la grille.

**La grille tourne dans un seul processus**, une résolution après l'autre, et **reprend où elle s'était arrêtée** :
après chaque résolution, `.grid_brut.json` (hors git) garde ce qui est fait et le commit du code ; une relance sur le
même commit, sans fichier du cas modifié, ne calcule que ce qui manque (`--neuf` recommence tout, `--tables` refait les
tables sans rien résoudre). Chaque résolution donne son temps (à partir du jeu de paramètres pommes déjà construit,
médiane de trois lancers pour le monolithe et Benders 1e-4 au futur A) et le pic de mémoire du processus pendant
qu'elle tourne (`memoire_go`), dont ce qu'il occupait déjà au départ (`memoire_depart_go`).

## Ce que dit le cas

Trois années météo (WS032, WS037, WS059) ; « coût de la méthode » : le coût que la méthode annonce, comparé à l'optimum
(négatif pour les blocs : une borne inférieure) ; « surcoût rejoué » : le coût de sa décision rejouée au pas horaire,
comparé à l'optimum. En gras : dans la bande (moins de 0,1 %).

**Futur A, une coupure à 3 000 €/MWh** (optimum : 14 632,8 M€ sur les trois années)

| méthode | turbine (GW) | batteries (GW / GWh) | coût de la méthode | surcoût rejoué | temps |
|---|---|---|---|---|---|
| monolithe | 2,83 | 1,79 / 3,58 | optimum | **0** | 17,8 s |
| Benders, écart 1e-4 (15 itérations) | 2,86 | 1,81 / 4,04 | +0,0018 % | **+0,0018 %** | 26,1 s |
| Benders, écart 1e-3 (12 itérations) | 2,95 | 2,11 / 4,90 | +0,018 % | **+0,018 %** | 23,6 s |
| multi-fidélité, écart 1e-4 (17 itérations) | 2,72 | 1,82 / 3,70 | +0,0025 % | **+0,0025 %** | 24,8 s |
| blocs de 2 h | 2,72 | 1,12 / 2,25 | −0,58 % | **+0,049 %** | 6,8 s |
| blocs de 3 h | 2,44 | 0,77 / 2,32 | −1,42 % | +0,142 % | 4,4 s |
| blocs de 6 h | 1,85 | 0 | −3,50 % | +0,666 % | 2,1 s |
| blocs de 24 h | 1,96 | 0 | −10,20 % | +0,602 % | 1,2 s |

**Futur B, une coupure à 20 000 €/MWh** (optimum : 15 626,2 M€)

| méthode | turbine (GW) | batteries (GW / GWh) | coût de la méthode | surcoût rejoué | temps |
|---|---|---|---|---|---|
| monolithe | 8,25 | 6,82 / 23,20 | optimum | **0** | 52,5 s (un lancer) |
| Benders, écart 1e-4 (16 itérations) | 8,33 | 6,49 / 22,11 | +0,0048 % | **+0,0048 %** | 26,7 s |
| multi-fidélité, écart 1e-4 (17 itérations) | 8,28 | 6,39 / 21,90 | +0,0054 % | **+0,0054 %** | 26,1 s |
| blocs de 2 h | 9,17 | 3,56 / 7,11 | −1,12 % | +0,710 % | 6,3 s |
| blocs de 3 h | 7,84 | 6,61 / 19,83 | −1,83 % | +0,329 % | 4,4 s |
| blocs de 6 h | 10,87 | 0 | −4,13 % | +0,970 % | 2,4 s |
| blocs de 24 h | 1,96 | 0 | −15,91 % | +24,05 % | 1,4 s |

- **Le verdict.** À 3 000 €/MWh, des blocs de 2 h suffisent : leur décision reste dans la bande, en 6,8 s au lieu de
  17,8 s pour le monolithe ; dès 3 h, elle en sort. À 20 000 €/MWh, aucun bloc ne suffit : la décision dépend de
  quelques heures d'une seule pointe, que les blocs lissent. Benders et la multi-fidélité restent dans la bande sous
  les deux futurs.
- **La borne inférieure descend avec la taille des blocs** (de −0,58 % à −10,20 %, puis de −1,12 % à −15,91 %), mais
  la qualité de la décision ne suit pas cet ordre. Avec des blocs de 24 h, la journée est lissée : il n'y a plus aucune
  coupure, et le problème relâché est le même dans les deux futurs (13 140,3 M€, 1,96 GW de turbine). Au futur B, sa
  décision coûte 24 % de plus que l'optimum.
- **Benders n'est pas plus rapide sur trois années** au futur A (26,1 s contre 17,8 s) ; il l'est au futur B (26,7 s
  contre 52,5 s), où le monolithe est plus lent. Le gain vient avec le nombre d'années (ci-dessous).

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

**L'explication, en une phrase** : dans les cinq décisions par blocs qui construisent des batteries, leur durée
(énergie divisée par puissance) est un multiple exact de la taille b du bloc, puisqu'une batterie s'y charge et s'y
décharge par blocs entiers (2,0 h ou 4,0 h pour des blocs de 2 h selon leur calage, 3,0 h pour des blocs de 3 h), alors
que l'optimum horaire du futur B en veut 3,4 h pour passer la longue pointe de WS037 : les blocs de 3 h en tombent
simplement le plus près. Au futur A, l'optimum veut des batteries de 2,0 h, et ce sont les blocs de 2 h qui le
rejoignent.

### La taille : 3, 10 et 30 années météo (futur A, écart 1e-4)

| méthode | années | variables | itérations | temps | mémoire (au départ) | turbine (GW) |
|---|---|---|---|---|---|---|
| monolithe | 3 | 552 030 | — | 17,8 s | 0,96 Go (0,37) | 2,83 |
| Benders | 3 | — | 15 | 26,1 s | 0,61 Go (0,47) | 2,86 |
| monolithe | 10 | 1 840 065 | — | 362,4 s | 1,72 Go (0,92) | 2,95 |
| Benders | 10 | — | 13 | 79,3 s | 0,87 Go (0,64) | 3,06 |
| Benders | 30 | — | 12 | 217,5 s | 1,56 Go (0,73) | 5,34 |

Le monolithe passe de 17,8 à 362,4 s quand on passe de 3 à 10 années ; Benders, de 26,1 à 79,3 s, avec moins
d'itérations. À 10 années, Benders va 4,6 fois plus vite et prend deux fois moins de mémoire. Sur 30 années, il tient
en 217,5 s. La mémoire est celle du processus qui enchaîne les résolutions : elle comprend ce qu'il occupait déjà (entre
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
- **Les temps dépendent de la machine et de sa charge** : ils ont été mesurés sur un portable partagé avec d'autres
  calculs, et les rapports entre méthodes sont plus sûrs que les valeurs. Le monolithe du futur B n'a eu qu'un lancer.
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

La turbine reste-t-elle dans la bande (1,97 à 3,94 GW au futur A) ? Pour le dire, rejouer la décision et comparer son
coût moyen à l'optimum du cœur. Les poids officiels entrent dans pommes (`operation_year_weight`), donc dans
`solve_benders` ; la pire année et la CVaR n'y entrent pas, car `solve_benders` minimise une somme pondérée. Seul le
problème maître change : un Benders écrit par le groupe les traite.

**Une étape laissée au groupe**, au choix :

- **écrire son propre Benders** (recommandé). Fournies dans `model.py` : `sous_problemes` (un programme pommes par
  année météo, la turbine et les batteries fixées par trois contraintes dont on change le second membre) et `evaluer`
  (le coût de l'année et ses pentes, les valeurs duales de ces contraintes). Le groupe écrit le problème maître en
  linopy (trois capacités, un coût par année, l'objectif) et la boucle : évaluer chaque année, ajouter une coupe par
  année, résoudre le maître, comparer les bornes, garder le meilleur plan évalué. Corrigé : `benders_maison.py` (une
  année, futur B : 17 itérations, 24 s). Changer de critère, c'est changer trois lignes du maître
  (`python 02_resoudre/benders_maison.py 3 A pire`) ;
- **acheter la turbine par tranches de 250 MW** : une variable entière. Telle quelle, la réponse est l'une des deux
  tranches qui encadrent l'optimum ; à durcir avec plusieurs tailles de tranche ou un minimum de marche.

**Liens avec les deux autres cas méthodologiques.**

- **Avec le cas 1 (économie), le revenu manquant.** Sur les prix du modèle, la turbine gagne exactement son coût
  annuel, mais surtout pendant les heures au coût d'une coupure (72 % au futur A). Combien d'heures de coupure
  faudrait-il dans un prix publié pour la payer, et en trouve-t-on dans les jeux de prix du dépôt ?
- **Avec le cas 3 (modélisation), une simplification compte-t-elle plus que la méthode ?** Les lacs gérés à la semaine
  déplacent déjà le coût de 3,3 % et la turbine de 0,31 GW (mesuré ci-dessus), bien plus que l'écart entre les méthodes
  exactes. Une rampe ou une production minimale du nucléaire (`crochet_nucleaire` du cas 3) la sortent-elles de la
  bande ? Attention : un crochet rend le modèle inaccessible à `solve_benders` ; on le mesure au monolithe, ou dans
  son propre Benders.
