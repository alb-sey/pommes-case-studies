# Cas G — Un mix ~100 % EnR passe-t-il une semaine sans vent ?

En hiver, une semaine froide, sombre et sans vent peut tomber sur plusieurs pays d'Europe à la fois. Un système
électrique presque entièrement renouvelable la passe-t-il, et avec quoi : stockages, interconnexions, combustible
pilotable ?

**Périmètre.** Quatre pays modélisés (France, Allemagne, Espagne, Italie) en 2040, parc du TYNDP 2026 NT+ rendu
« ~100 % EnR » : thermique, nucléaire et électrolyse à zéro, renouvelables recalés par pays pour couvrir la demande
annuelle moyenne + 10 %. Belgique, Suisse et Grande-Bretagne à leurs flux du TYNDP imposés. Dispatch horaire d'une
année, rejoué sur les 30 années météo (WS061 à WS090) de 2040 ; pour un WS hors des trois publiés, demande, flux et
lacs sont la moyenne horaire des WS publiés. Ni réseau intérieur, ni réserves, ni aléas ; prévision parfaite ; prix
bornés entre 0 €/MWh (écrêtement gratuit) et 3 000 €/MWh (coût de la défaillance). Un cas d'école, pas une prévision.
Repart du notebook `100_renewable_energy` de tp-pommes (2025, quatre pays) et de la détection de Dunkelflaute sur
profils PECD (méthode Morin et al. 2025).

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `facteur_echelle`, `capacites` (parc ~100 % EnR + variantes), `residu` / `pire_semaine` (détection sur les profils), `resoudre` (plusieurs années météo dans une résolution, extraits de la pire semaine), `bilan_mix` |
| `grid.py` → `results.json` | les 44 résolutions de la page et du notebook : scan des 30 WS, leviers sur les 3 WS publiés et sur la pire année, grille du stockage de 100 h (fer-air) |
| `couts.py` | le coût annuel des points de la grille fer-air, hors du modèle (aucune résolution) |
| `figures.py` → `figures/` | `pire_semaine_par_ws_{fr,en}.png`, `pire_semaine_horaire_{fr,en}.png`, `fer_air_delestage_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`), vérifiée à 390 px |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties (une année résolue en direct) |

## Le modèle

**Les quatre pays** viennent de la brique commune `pommes_cases/europe`, lue dans `data/europe/` (TYNDP 2026 NT+,
CC BY 4.0 ; `data/construire_europe.py`) : demande, VE, PAC et productions « fixes » du TYNDP, facteurs de charge du
PECD 2026 de chaque WS (`data/meteo`), lacs à budget hebdomadaire, STEP, batteries, effacements, délestage à
3 000 €/MWh, liaisons entre pays à capacité du TYNDP. Un WS hors des trois publiés : facteurs de charge du PECD de ce
WS, demande/flux/lacs en moyenne horaire des WS publiés (repli de la brique, noté dans `model.meta`).

**Le parc ~100 % EnR** (`model.capacites`) : `th:*:mw`, `capacite_nucleaire` et `capacite_electrolyse` à zéro ;
renouvelables × `facteur_echelle(zone)` = (demande annuelle moyenne des 3 WS publiés × (1 + `marge`) − lacs) /
(Σ capacités VRE du TYNDP × Σ facteurs de charge du WS central). Facteurs : FR 1,92 · DE 0,84 · ES 0,89 · IT 2,16
(un test vérifie l'égalité avec `hypotheses.yaml` et la couverture énergétique).

**La pire semaine** (`model.residu`, `model.pire_semaine`) : fenêtre de 168 h (une semaine, comme les budgets des
lacs) de plus fort résidu agrégé sur les quatre pays — demande nette − EnR − lacs — détectée sur les profils de chaque
WS (méthode des sécheresses d'énergie renouvelable, Morin et al. 2025, DOI 10.1016/j.renene.2025.123392). Elle est
relue dans le dispatch : `semaine_pire` (délestage par semaine du modèle) correspond à `semaine_detectee`.

**Les leviers** (`model.VARIANTES`), chacun rejoué sur les 3 WS publiés pondérés comme le TYNDP et sur la pire année
du scan : EnR ×2 (surdimensionnement), batteries ×2 / ×4, énergie STEP ×4, turbine de secours à H₂ (5 GW par pays,
combustible acheté à `valeur_h2` = 60 €/MWh H₂ via le paramètre `achat_h2` de la brique), +10 GW de nucléaire en
France, +2 GW sur chaque frontière française, « sans stockage » (batteries et STEP à zéro) et 100 GW de stockage de
100 h de type fer-air.

**Le stockage de 100 h (fer-air)** est une technologie de la brique (`capacite_fer_air`, `energie_fer_air`,
`RENDEMENT_FER_AIR` = 0,45, `DISSIPATION_FER_AIR` = 0). « P GW, 100 h » veut dire P GW électriques en charge comme en
décharge et P × 100 h d'énergie rendue : les capacités de pommes valent P/η et 100 P/η, et un crochet
(`fer_air_hook`) borne la charge à P. Les STEP et les batteries de la brique gardent leur convention (puissance en
unités internes, rendement à la sortie). Les GW se répartissent au prorata de la demande nette annuelle moyenne :
FR 30,4 % · DE 43,2 % · ES 20,2 % · IT 6,3 % (zone Nord). `grid.py` balaie EnR ×1,0 / 1,2 / 1,4 × fer-air 0 / 50 /
100 / 200 GW × turbine 0 / 20 GW (5 GW par pays) sur les 3 WS publiés. Le cas étant un dispatch à parc fixé, les
coûts se calculent après coup (`couts.py`) : annuité des EnR ajoutées (coûts RTE 2026 de 2040, lus dans le cas 01),
du stockage (six jeux de coût sourcés dans `hypotheses.yaml`, 20 ans, 1 %/an), de la turbine et de son hydrogène,
plus l'énergie non servie à 3 000 €/MWh. Mini-projet né de `Note_Batteries_fer_air.md` (§ 6.4, Thematic_analysis).

## Reproduire

```bash
python G_mix_100_enr/model.py            # bilan du parc ~100 % EnR + une résolution (3 WS publiés, ≈ 45 s)
python G_mix_100_enr/grid.py --rapide    # contrôle d'installation : 3 résolutions, ≈ 90 s
python G_mix_100_enr/grid.py             # la grille complète : 44 résolutions, ≈ 51 min (3 045 s au total)
python G_mix_100_enr/couts.py            # coûts annuels et meilleur point de la grille fer-air, à 4 % et 7 %
python G_mix_100_enr/figures.py
python G_mix_100_enr/build_page.py        # results.json → page.html
python G_mix_100_enr/make_notebook.py     # puis : jupyter nbconvert --to notebook --execute --inplace G_mix_100_enr/notebook.ipynb
python tests/test_cases.py                # dont test_mix_100_enr_* (facteur d'échelle, détection, délestage analytique)
```

La grille a été lancée dans un worktree au commit du code (`git worktree add ../pcs-run-G <commit>`), `results.json`
recopié ensuite : son `meta.commit` (`77e7ac6`) est l'arbre propre. La page est reconstruite sur l'arbre propre et
committée à part. Tout tourne hors ligne depuis un clone (données gelées dans `data/`, empreintes contrôlées).

## Résultats (grille du 24/11/2026, 44 résolutions, commit `77e7ac6`)

Les 21 résolutions de la grille précédente (commit `ddb51c6`) sont retrouvées au MWh près : la technologie fer-air
n'existe que si sa capacité est positive.

Parc de base, 3 WS publiés pondérés : **107,7 TWh/an délestés** (médiane du scan des 30 WS : 124 TWh/an ; toutes les
années délestent). Pire année **WS076, semaine 1** (du 8 au 14 janvier) : résidu détecté 22,2 TWh, **20,5 TWh
délestés cette semaine** quand cette année est résolue seule (20,4 dans le balayage des 30 années, résolues par dix),
122 TWh sur l'année, 141 GW au pire dans un seul pays (242 GW à la fois sur les quatre), prix moyen FR 1 072 €/MWh.
La pire semaine détectée sur les profils est celle du délestage du modèle dans 22 des 30 WS (20 dans la grille
précédente, 22 dans celle du 18/11) : les totaux annuels sont uniques, mais lacs et stockages peuvent déplacer le délestage d'une heure ou d'une
semaine à l'autre à coût égal, si bien que la semaine délestée et la puissance maximale délestée changent d'une
résolution à l'autre, à quelques GW et quelques années près.

Leviers (délesté, 3 WS pondérés, TWh/an ; entre parenthèses sur WS076) : EnR ×2 **11,2** (35,4) ; turbine H₂ 5 GW/pays
**54,5** (79,4) ; nucléaire FR +10 GW 83,5 (103,5) ; batteries ×4 77,3 (90,8) ; STEP ×4 97,2 (112,3) ; +2 GW FR 97,9
(113,5) ; sans stockage 210,6 (225,2) ; stockage de 100 h, 100 GW **50,5** (51,4). **Verdict** : une semaine sans vent
ne se couvre pas avec des batteries ni de l'interconnexion (les voisins n'ont pas de vent non plus) ; il faut du
surdimensionnement EnR, du pilotable, ou un stockage de plusieurs jours.

### Le stockage de 100 h (fer-air)

Délesté (TWh/an, 3 WS pondérés) :

| EnR ×, turbine | 0 GW | 50 GW | 100 GW | 200 GW |
|---|---|---|---|---|
| ×1,0 | 107,7 | 62,7 | 50,5 | 38,0 |
| ×1,0 + turbine 20 GW | 54,5 | 25,2 | 17,9 | 8,8 |
| ×1,2 | 54,6 | 20,0 | 12,0 | 5,5 |
| ×1,2 + turbine 20 GW | 24,8 | 7,3 | 3,6 | 0,1 |
| ×1,4 | 31,8 | 9,4 | 4,6 | 1,2 |
| ×1,4 + turbine 20 GW | 14,1 | 2,8 | 0,4 | 0,0 |

Le point le moins coûteux de la grille (`couts.py`, 4 %, Md€/an au-dessus du parc du cas) :

| Coût du stockage (€/kWh, puissance comprise) | Sans turbine | Avec turbine (≤ 20 GW) |
|---|---|---|
| pas de stockage de 100 h | 142,5 : ×1,4 | 93,0 : ×1,4 + 20 GW |
| Form Energy, 17,7 | **69,5** : ×1,2 + 200 GW | 51,7 : ×1,2 + 100 GW + 20 GW |
| cible DOE 2030, 18,6 | 71,0 : ×1,2 + 200 GW | 52,4 : ×1,2 + 100 GW + 20 GW |
| DOE 2023, 25,7 / 30,5 / 35,4 | 80,9 / 85,0 / 89,1 : ×1,2 + 100 GW | 58,3 / 61,9 / 63,9 : ×1,2 + 50-100 GW + 20 GW |
| Xcel-Google, 29,2 | 83,9 : ×1,2 + 100 GW | 61,3 : ×1,2 + 100 GW + 20 GW |

À 7 %, les mêmes points sont retenus, à un cran de stockage près. Le stockage de 100 h reste dans le meilleur point
tant qu'il coûte moins de 161 €/kWh sans turbine et 105 €/kWh avec (128 et 95 à 7 %). Aux coûts annoncés, il remplace
la moitié du surdimensionnement (×1,4 → ×1,2) et coûte 49 à 63 % de la solution « EnR seules ». **Ce que la grille ne
dit pas** : la turbine y plafonne à 20 GW. Le calcul de bord de la note trouvait qu'une turbine de 150 GW à
hydrogène à 60 €/MWh bat le fer-air au-dessus de 10 €/kWh ; le cas ne peut ni le confirmer ni l'infirmer sans
allonger l'axe de la turbine (piste de mini-projet).

### Face au calcul de bord de la note (modèle à une bulle)

`Note_Batteries_fer_air.md` (§ 6.2-6.3, `cas_g_fer_air.py`) avait estimé ce levier avec une **bulle** : les quatre pays
sans limite d'échange, une règle de dispatch gloutonne, pas d'effacements. Rejouée sur les mêmes points (et avec la
convention du modèle, 100 h d'énergie rendue), elle se trompe dans les deux sens, pour la même raison, le réseau :

| Point (délesté, TWh/an) | Modèle | Bulle |
|---|---|---|
| ×1,0, sans fer-air | 107,7 | 121,5 |
| ×1,0 + 100 GW | 50,5 | 78,6 |
| ×1,2, sans fer-air | 54,6 | 39,9 |
| ×1,2 + 100 GW | 12,0 | 8,3 |
| ×1,4, sans fer-air | 31,8 | 16,6 |
| ×1,4 + 100 GW | 4,6 | 0,2 |

- **Elle surestime le surdimensionnement.** Mettre les quatre pays en commun sans limite d'échange, c'est supposer
  que le surplus d'un pays sert toujours le déficit d'un autre : à ×1,4, la bulle déleste moitié moins que le modèle.
  Sans stockage de 100 h, le meilleur point sans turbine coûte 97 Md€/an dans la bulle, 142 dans le modèle.
- **Elle sous-estime le stockage.** Au parc de base, 100 GW de fer-air font baisser le délestage de 57 TWh dans le
  modèle, de 43 dans la bulle : là où le réseau ne peut pas transporter le surplus, un stockage local le garde. Ce
  n'est pas l'effet des effacements, que la bulle ignore : sans eux, le modèle passe de 160,0 à 94,0 TWh (−66).
- **Le verdict s'en trouve renforcé.** Le stockage de 100 h fait économiser 73 Md€/an au coût de Form Energy dans le
  modèle, 39 dans la bulle sur la même grille ; le coût seuil sans turbine monte de 97 à 161 €/kWh. La note jugeait
  ses seuils « prudents pour le stockage » : ils l'étaient d'un facteur 1,7 sur cette grille.

## Limites

- Quatre pays modélisés ; le reste de l'Europe (BE, CH, GB) garde ses flux du TYNDP : il ne subit pas la semaine sans
  vent en même temps.
- Pour les 27 WS non publiés : demande, flux et lacs en moyenne horaire des 3 WS publiés — seuls les profils vent et
  soleil suivent l'année (les voisins ne « prennent pas froid » avec la France).
- Parc fixé, pas dimensionné : le facteur d'échelle est calé sur l'énergie annuelle d'une année moyenne ; le
  dimensionnement (combien de GW de quoi) est une piste de mini-projet.
- Stockages = ceux du TYNDP (petites batteries, STEP), multipliés dans les leviers, plus un stockage de 100 h de type
  fer-air dans son levier ; pas de stockage long terme d'H₂ (seule une turbine de secours dont le combustible est
  acheté à prix fixe).
- Les effacements du TYNDP (13 GW sur les quatre pays, de 5 à 700 €/MWh) sont pris à capacité constante, sans le
  profil horaire ni la durée d'activation que donne le TYNDP (`dsr_profile`, colonnes `hours` et `units`) : ils
  produisent 53,6 TWh/an dans le parc de base (sans eux, 160,0 TWh délestés au lieu de 107,7). C'est dans
  l'enveloppe annuelle du profil du TYNDP (environ 90 TWh/an pour FR, DE et ES), mais la France y plafonne à 5,5 GW au
  lieu de 7,3.
- STEP et batteries de la brique : la puissance du TYNDP borne la décharge en unités internes, si bien qu'elles ne
  rendent que 0,75 et 0,9 fois leur puissance et leur énergie du TYNDP, et le pompage est borné par la puissance de
  turbinage. En convention électrique, le parc de base délesterait 92,9 TWh/an au lieu de 107,7 (essai du
  24/11/2026). Changement décidé pour après le cours du 30/11 (rubrique « Tranché »).
- Coûts du stockage de 100 h hors du modèle, sur une grille grossière (0 / 50 / 100 / 200 GW, turbine ≤ 20 GW) ; les
  débits de charge et de décharge ne sont pas uniques (l'écrêtement est gratuit), le délestage l'est.
- Pas de réseau intérieur, ni réserves, ni aléas ; prévision parfaite ; délestage à 3 000 €/MWh.

## Tranché

- 24/11/2026 — Levier « stockage de 100 h » (fer-air), mini-projet décidé dans
  `Thematic_analysis/Production/Batteries_technologies/BRIEF.md` (tâche 43a2580c) : une technologie `fer_air` dans
  la brique europe ; les GW se répartissent entre les quatre pays au prorata de la demande nette annuelle moyenne ;
  « P GW, 100 h » = P GW électriques en charge comme en décharge et P × 100 h d'énergie rendue ; la grille fer-air
  est une quatrième famille de `results.json`, plafond du cas relevé à 45 résolutions dans les tests.
- 24/11/2026 — Brique europe, après le cours du 30/11 (tâche c25b51ed) : STEP et batteries passent en convention
  électrique, comme le fer-air (puissances de turbinage et de pompage, réservoir et volume du TYNDP pris comme
  grandeurs électriques, après vérification dans la méthodologie du TYNDP) ; les effacements prennent les formes du
  TYNDP (profil horaire `dsr_profile`, puis `hours` et `units` une fois leur sens vérifié), sans plafond d'énergie
  inventé. Une seule session, puisque les deux relancent les mêmes cas (A avec sa calibration, B, F avec le calage
  2040, G, cas 1).
