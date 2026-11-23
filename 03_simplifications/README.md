# Cas 3 — Ce que le modèle ne voit pas : quelle simplification change la réponse ?

Point d'entrée : le notebook [`notebook.ipynb`](notebook.ipynb) (le récit, en anglais). Pas de page « jouer » avant le
cours.

Le prix horaire de l'électricité que calcule notre modèle de la France en 2035 n'est pas celui que publie, pour la
même année météo, un modèle de toute l'Europe. D'où vient l'écart : des voisins, du nucléaire qui peut descendre à
zéro sans coût, des lacs ? Et cet écart suffit-il à changer la réponse d'un autre cas : une batterie de 2 h se
paie-t-elle ?

**Un cas méthodologique.** La question part d'une méthode, pas d'une technologie : retirer une simplification à la
fois et mesurer, sur une seule grandeur, quelle part de l'écart à la référence elle comble. La grandeur est le revenu
d'une batterie de 2 h (méthode du cas A) : une **sonde**, c'est-à-dire un instrument de mesure, choisie parce qu'elle
dépend presque entièrement de la forme des prix dans la journée.

**Périmètre.** La France de 2035 du TYNDP 2026 NT+ (parc fixé ; dispatch horaire, c'est-à-dire que le modèle choisit,
heure par heure, quelles centrales produisent pour servir la demande au moindre coût ; voisins résumés par leur prix
horaire et une pente), sur les trois années météo publiées (WS032, WS037, WS059), comparée au prix français publié
par deux modèles de toute l'Europe : le TYNDP 2026 (le plan décennal du réseau européen, ENTSO-E, version provisoire
de juin 2026) et POMMES « étage 1 » (notre modèle de l'Europe sur les hypothèses du TYNDP 2026). Ni réseau intérieur, ni
réserves, ni aléas ; prévision parfaite ; prix bornés entre 0 €/MWh et le coût de la défaillance. **Un cas d'école,
pas une prévision.**

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `resoudre` (une résolution, les années météo empilées, quatre interrupteurs), `reference`, `prix_voisins`, `crochet_nucleaire`, `crochet_lacs`, `sonde_batterie`, `sondes`, `part_ecart`, `ecart_lisible` |
| `grid.py` → `results.json`, `results.csv` | les 27 résolutions : 24 de la France, 3 de la sonde batterie ; `results.csv` s'ouvre dans un tableur (séparateur `;`, virgule décimale) |
| `gabarit_crochet.py` | comment essayer soi-même une cinquième simplification : un crochet commenté, des modifications de données, un contrôle |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties (deux points résolus en direct) |
| `page_modele.html` | le squelette du gabarit, gardé pour les contrôles du dépôt : la page n'est pas construite |

## Le modèle

**Le système** vient de la brique commune `pommes_cases.systeme_fr`, comme dans les cas C et L : parc, demande et
recharge des voitures du TYNDP 2026 NT+ de 2035, facteurs de charge du PECD 2026 de chaque année météo, lacs bornés
semaine par semaine (`lake_hook`), 8 GW d'électrolyseurs qui achètent sous 42 €/MWh, délestage à 3 000 €/MWh. Les
voisins vendent et achètent à leur prix horaire, celui du jeu de prix choisi, avec une pente de 0,25 €/MWh par GW
échangé (calée sur le TYNDP 2026), dans la limite des capacités d'échange. Le cas ne change ni le parc ni les
hypothèses.

**La référence** est le prix français publié par le même jeu de prix, pour la même année météo. Chaque jeu sert donc
deux fois : prix des voisins, et référence. Deux jeux sur trois années météo font six futurs.

**Les quatre interrupteurs** (`model.resoudre`) retirent chacun une simplification :

| interrupteur | valeurs de la grille | ce qu'il change |
|---|---|---|
| `pente` | 0,25 (base), 1, 2, 4 €/MWh par GW ; `math.inf` : France isolée | combien le prix des voisins s'impose au prix français |
| `plancher_nucleaire` | 0 (base), 50 %, 70 % de la puissance disponible | une production minimale du nucléaire (`crochet_nucleaire`) |
| `rampe` | aucune (base), 5 %, 20 % de la capacité par heure | une limite à la vitesse de variation du nucléaire (`crochet_nucleaire`) |
| `lacs` | `jour`, `semaine` (base, `lacs_base` de `hypotheses.yaml`), `annee` | l'eau des lacs passe ou non d'un jour, d'une semaine à l'autre ; à l'année, un budget annuel, sans calendrier des apports ni taille de réservoir (`crochet_lacs`) |

Production minimale et rampe sont des « choix du cas », balayés sans valeur sourcée unique : les sourcer fait partie du
mini-projet. La grille ajoute une combinaison de deux interrupteurs (production minimale 70 % et pente 2). La France
isolée ne dépend pas du jeu de prix : deux résolutions, avec et sans production minimale.

**Les sondes.** `sonde_batterie` : le revenu d'une batterie de 2 h et 1 GW preneuse de prix (`A_batteries.arbitrage`),
en €/kW/an, face à son coût annuel : 34,8 €/kW/an au coût du capital du TYNDP, 25,1 au prix européen de 2025 (cas A).
`sondes`, sans résolution : la forme du prix (moyenne, écart-type, heures sous 5 €/MWh), un électrolyseur qui produit
sous 42 €/MWh (sa marge), une turbine de pointe (sa rente au-dessus de son coût variable, 170,2 €/MWh), le prix capté du
solaire et son facteur de valeur. Toutes sont calculées pour chaque prix de la grille. Le prix du modèle de base vaut
exactement 42 €/MWh pendant 249 à 332 heures (voisins du TYNDP ; `electrolyseur_heures_au_seuil`) : ses 8 GW
d'électrolyseurs achètent au même seuil que la sonde, et fixent alors le prix.

**La part de l'écart comblée** (`part_ecart`) vaut `(sonde avec l'interrupteur − base) / (référence − base)` : 0 pour la
base, 1 à la référence. Elle n'a de sens que si l'écart à la référence est net. **Le seuil** (`seuil_ecart` dans
`hypotheses.yaml`, fonction `ecart_lisible`) : la part n'est pas calculée, et vaut NaN (case vide dans `results.csv`),
quand l'écart de la base est inférieur à 10 % de la sonde de base, ou quand il change de signe d'une année météo à
l'autre. On lit alors l'écart lui-même, dans l'unité de la sonde : `ecart_*`, l'écart de la base (référence − base),
et `ecart_net_*`, l'écart qui reste sur la ligne (référence − sonde). Dans la grille, la part est calculée partout
pour la batterie, la turbine de pointe et les heures sous 5 €/MWh. Elle ne l'est pas pour l'électrolyseur à l'étage
1, dont l'écart change de signe d'une année à l'autre, ni pour le prix capté du solaire, dont l'écart reste sous
10 % sous les deux jeux de prix.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python 03_simplifications/model.py               # la base sur WS037 et sa référence (≈ 5 s)
python 03_simplifications/grid.py --rapide       # contrôle d'installation : WS037, deux résolutions (≈ 12 s)
python 03_simplifications/grid.py                # la grille : 27 résolutions → results.json, results.csv
python 03_simplifications/gabarit_crochet.py     # l'exemple de crochet, son contrôle et la sonde (≈ 10 s)
python 03_simplifications/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace 03_simplifications/notebook.ipynb
python tests/test_cas_3.py                       # ≈ 9 s
```

Temps mesurés le 23/11/2026 (HiGHS, MacBook Pro M3 Max partagé avec d'autres calculs, pommes 0.11.0, grille au commit
`d4d56f3`) : une résolution de la France sur trois années météo, 1,05 million de variables, de 7,1 à 8,4 s (la
France isolée, 0,53 million de variables, 3,8 s) ; la sonde batterie, 28 séries par résolution, de 17,9 à 18,2 s ;
la grille, 235,1 s de construction et de résolution (4 min 26 au mur), avec 8,7 Go de mémoire au plus (9,4 Go au
passage précédent, pour le même calcul) ; le notebook, 28 s (deux points en direct, trois années chacun).
`results.json` est versionné : le notebook n'a pas besoin de la grille. Il garde le commit, les versions des
bibliothèques, l'empreinte (sha256) des fichiers dont dépendent les résultats, et la licence de chaque jeu de prix.

**Sur un portable de 8 Go.** Une seule année météo par essai (`model.resoudre(["WS037"])` : 1,17 Go de mémoire
après une résolution). Relancer le noyau entre deux essais : la mémoire monte d'une résolution à l'autre (2,23 Go
après une résolution de trois années, 3,51 Go après la deuxième, dans le même processus). Ne pas lancer `grid.py`,
qui monte à 8,7 à 9,4 Go selon le passage. Le notebook, avec ses deux points de trois années, monte à 3,36 Go au
plus.

**Données et licences.** Les deux jeux de prix sont sous licence CC BY 4.0 (`data/prix/datapackage.json`) :
`tyndp2026`, « TYNDP 2026 Scenarios », ENTSO-E et ENTSOG (version provisoire de juin 2026) ; `etage1_tyndp2026`, prix
de l'électricité et de l'hydrogène du modèle POMMES sur les scénarios TYNDP 2026 NT+ (Robin Girard, MINES Paris – PSL,
version 2026.10.1-draft). Le parc, la demande et la recharge des voitures viennent du TYNDP 2026 (`data/systeme`,
CC BY 4.0). Les facteurs de charge viennent du PECD 2026, la base de données climatique paneuropéenne du TYNDP 2026
(`data/meteo`, jeu `pecd2026` : ENTSO-E et ENTSOG ; Copernicus Climate Change Service, Pan-European Climate Database
v4.2 ; CC BY 4.0).

## Ce que dit le cas

Le README ne donne pas la part de l'écart comblée par chaque interrupteur : la construire, sous les deux jeux de prix,
est le travail du mini-projet. Le point de départ (`results.json`, grille au commit `d4d56f3`) :

| revenu de la batterie (€/kW/an), WS032 / WS037 / WS059 | TYNDP 2026 | étage 1 |
|---|---|---|
| référence : prix français publié | 35,65 / 24,44 / 33,32 | 22,00 / 16,03 / 18,67 |
| prix des voisins seul | 29,14 / 18,95 / 25,24 | 17,15 / 12,50 / 14,73 |
| modèle de base | 28,40 / 18,64 / 24,56 | 17,61 / 13,46 / 14,68 |

- **Le modèle est sous la référence** : de 20 à 26 % sous celle du TYNDP, de 16 à 21 % sous celle de l'étage 1. La
  batterie gagne presque autant sur le seul prix des voisins que sur le prix du modèle.
- **Le prix du modèle a moins d'heures presque nulles** : 217 / 329 / 218 heures sous 5 €/MWh, contre 542 / 673 / 722
  dans la référence du TYNDP ; 141 / 234 / 145 contre 357 / 426 / 388 avec l'étage 1.
- **Le verdict n'est pas le même** : sur le prix publié du TYNDP, la batterie paie 34,8 €/kW/an une année sur trois et
  25,1 deux années sur trois ; sur le modèle de base, jamais 34,8 et 25,1 une seule fois. Avec l'étage 1, elle ne paie
  25,1 ni sur la référence ni sur le modèle. **Ce verdict est sur le fil.** Sur la référence du TYNDP, WS032 passe
  34,8 de peu (35,65 contre 34,83) et WS037 manque 25,1 de peu (24,44 contre 25,10) ; sur le modèle de base, WS059
  manque 25,1 de peu (24,56 contre 25,10). Or l'année des euros des jeux de prix n'est pas vérifiée : une erreur de
  ±5 % sur le revenu suffit à faire passer ces trois années de l'autre côté.
- **La France isolée est un autre système**, pas une simplification retirée : il y manque de la puissance même sans
  pompes à chaleur (de 50,8 à 270,5 GWh délestés). Sans production minimale du nucléaire, la batterie y gagne de 62,7
  à 96,5 €/kW/an, surtout aux 25 à 66 heures payées au coût de la défaillance ; hors de ces heures, de 22,6 à 39,2.

## Limites

- **La référence est un autre modèle, pas la réalité.** Ce que mesure « l'écart à la référence » dépend de ce que ce
  modèle représente lui-même ; les deux références ne représentent pas les mêmes choses.
- **Le coût de la défaillance (3 000 €/MWh) est un choix du cas.** Il fixe presque tout le revenu de la batterie en
  France isolée : lire ce revenu hors des heures au plafond (`batterie_revenu_hors_plafond`).
- **Une part de l'écart se lit avec l'écart lui-même.** Sous le seuil (un écart de moins de 10 % de la base, ou qui
  change de signe d'une année à l'autre), la part n'est pas calculée : lire `ecart_*` et `ecart_net_*`. Au-dessus du
  seuil, une part reste fragile quand l'écart est petit en valeur absolue : à l'étage 1, en WS059, l'écart de la
  turbine de pointe n'est que de 0,21 €/kW/an, pour une rente de base de 0,92.
- **Production minimale et rampe** sont balayées sans valeur sourcée ; une rampe ou un minimum agrégés sur tout le
  parc ne disent pas comment chaque réacteur module.
- **Trois années météo seulement** : les seules où la demande et le prix publiés existent. Les lacs de la base ont
  l'énergie hebdomadaire moyenne de ces trois années : ils ne connaissent pas l'hiver de l'année.
- **Les lacs à l'année n'ont qu'un budget annuel** : ni calendrier des apports, ni taille de réservoir. Leur eau peut
  être turbinée n'importe quand dans l'année, dans la limite de la puissance des turbines.
- **La batterie de la sonde ne fait pas bouger les prix** (preneuse de prix) ; une flotte de plusieurs GW les ferait
  bouger (la profondeur du marché du cas A).
- **Le TYNDP 2026 est une version provisoire** (juin 2026) : ses prix peuvent changer dans la version finale.

## Pour les groupes qui vont vite

- **Le classement des simplifications dépend-il de la question posée ?** Refaire la mesure avec les autres sondes
  (`sondes`, déjà calculées pour chaque prix de `results.json`) : un électrolyseur, une turbine de pointe, le prix
  capté du solaire. Le classement est-il le même que pour la batterie ? (La part de l'écart n'est pas calculée pour
  toutes : voir le seuil plus haut.)
- **Une cinquième simplification, au choix du groupe** : voir l'annexe et `gabarit_crochet.py`.
- **Relier aux deux autres cas méthodologiques** (en construction) : le verdict du contrat pour différence du cas 1
  tient-il quand on le calcule sur le prix de notre modèle simplifié plutôt que sur le prix publié ? Une production
  minimale du nucléaire (`crochet_nucleaire`) déplace-t-elle la turbine choisie par le cas 2 plus que l'écart toléré
  entre deux méthodes de résolution ?

## Annexe : des cinquièmes simplifications

Quatre exemples, chacun en quelques lignes passées à `model.resoudre` (le code est dans `gabarit_crochet.py`). Deux
retirent une simplification. Les deux autres en ajoutent une, plus grossière que le modèle : mesurer ce qu'elle coûte
répond aussi à la question. À chaque fois : vérifier que la modification agit, mesurer la sonde, la comparer à la base
et à la référence.

| ce que fait le modèle | l'essai : retirer ou ajouter une simplification | ce qu'on écrit |
|---|---|---|
| les STEP (stations de pompage) gèrent leur stock sur toute l'année, en connaissant l'avenir | **la retirer** : elles ne voient que la journée, stock du soir égal à celui de la veille | un crochet de cinq lignes, `crochet=step_jour` |
| la disponibilité du nucléaire suit le calendrier des arrêts | **l'ajouter** : une disponibilité constante, sa moyenne annuelle | deux lignes, `transformer=disponibilite_sans_saison` |
| le pas de temps est l'heure | **l'ajouter** : un pas de 3 heures, chaque série moyennée par blocs de 3 heures | huit lignes, `transformer=pas_de_3h` |
| aucune demande ne se déplace | **la retirer** : 5 GW de demande déplaçable, écrits comme un stockage sans pertes de 5 GW et 20 GWh | deux paramètres, `systeme=DEMANDE_FLEXIBLE` |

Ce stockage de 5 GW et 20 GWh n'est pas limité à la journée : il peut reporter de la consommation d'un jour à l'autre,
ce que beaucoup de demandes déplaçables ne font pas. Pour le garder dans la journée, il faut un crochet de plus, qui
ramène son stock chaque soir au même niveau (comme `step_jour` pour les STEP).

Un crochet peut mordre sans rien changer à la sonde : c'est aussi une réponse. Le piège à éviter (le gabarit le
rappelle) : pour relier deux heures, utiliser `shift` et un masque, jamais la sélection d'une heure isolée, que linopy
aligne mal sans autre signal qu'un avertissement. Un exploitant myope en horizon glissant (l'année résolue semaine
après semaine, avec une valeur de l'eau en fin de fenêtre, `pommes.solver.build_operation_window`) ne tient pas en une
après-midi.
