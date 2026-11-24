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
| `grid.py` → `results.json` | les 21 résolutions de la page et du notebook : scan des 30 WS, leviers sur les 3 WS publiés et sur la pire année |
| `figures.py` → `figures/` | `pire_semaine_par_ws_{fr,en}.png`, `pire_semaine_horaire_{fr,en}.png` |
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
France, +2 GW sur chaque frontière française, et « sans stockage » (batteries et STEP à zéro).

## Reproduire

```bash
python G_mix_100_enr/model.py            # bilan du parc ~100 % EnR + une résolution (3 WS publiés, ≈ 45 s)
python G_mix_100_enr/grid.py --rapide    # contrôle d'installation : 3 résolutions, ≈ 90 s
python G_mix_100_enr/grid.py             # la grille complète : 21 résolutions, ≈ 18 min (1 106 s au total, 982 s de solveur)
python G_mix_100_enr/figures.py
python G_mix_100_enr/build_page.py        # results.json → page.html
python G_mix_100_enr/make_notebook.py     # puis : jupyter nbconvert --to notebook --execute --inplace G_mix_100_enr/notebook.ipynb
python tests/test_cases.py                # dont test_mix_100_enr_* (facteur d'échelle, détection, délestage analytique)
```

La grille a été lancée dans un worktree au commit du code (`git worktree add ../pcs-run-G <commit>`), `results.json`
recopié ensuite : son `meta.commit` (`ced2f9b`) est l'arbre propre. La page est reconstruite sur l'arbre propre et
committée à part. Tout tourne hors ligne depuis un clone (données gelées dans `data/`, empreintes contrôlées).

## Résultats (grille du 24/11/2026, 21 résolutions, commit `ddb51c6`)

Parc de base, 3 WS publiés pondérés : **107,7 TWh/an délestés** (médiane du scan des 30 WS : 124 TWh/an ; toutes les
années délestent). Pire année **WS076, semaine 1** (du 8 au 14 janvier) : résidu détecté 22,2 TWh, **20,4 TWh
délestés cette semaine** quand cette année est résolue seule (20,6 dans le balayage des 30 années, résolues par dix),
122 TWh sur l'année, 141 GW au pire dans un seul pays (251 GW à la fois sur les quatre), prix moyen FR 1 072 €/MWh.
La pire semaine détectée sur les profils est celle du délestage du modèle dans 20 des 30 WS (22 dans la grille du
18/11) : les totaux annuels sont uniques, mais lacs et stockages peuvent déplacer le délestage d'une heure ou d'une
semaine à l'autre à coût égal, si bien que la semaine délestée et la puissance maximale délestée changent d'une
résolution à l'autre, à quelques GW et quelques années près.

Leviers (délesté, 3 WS pondérés, TWh/an ; entre parenthèses sur WS076) : EnR ×2 **11,2** (35,4) ; turbine H₂ 5 GW/pays
**54,5** (79,4) ; nucléaire FR +10 GW 83,5 (103,5) ; batteries ×4 77,3 (90,8) ; STEP ×4 97,2 (112,3) ; +2 GW FR 97,9
(113,5) ; sans stockage 210,6 (225,2). **Verdict** : une semaine sans vent ne se couvre pas avec des batteries ni de
l'interconnexion (les voisins n'ont pas de vent non plus) ; il faut du surdimensionnement EnR ou du pilotable.

## Limites

- Quatre pays modélisés ; le reste de l'Europe (BE, CH, GB) garde ses flux du TYNDP : il ne subit pas la semaine sans
  vent en même temps.
- Pour les 27 WS non publiés : demande, flux et lacs en moyenne horaire des 3 WS publiés — seuls les profils vent et
  soleil suivent l'année (les voisins ne « prennent pas froid » avec la France).
- Parc fixé, pas dimensionné : le facteur d'échelle est calé sur l'énergie annuelle d'une année moyenne ; le
  dimensionnement (combien de GW de quoi) est une piste de mini-projet.
- Stockages = ceux du TYNDP (petites batteries, STEP), multipliés dans les leviers ; pas de stockage long terme d'H₂
  (seule une turbine de secours dont le combustible est acheté à prix fixe).
- Pas de réseau intérieur, ni réserves, ni aléas ; prévision parfaite ; délestage à 3 000 €/MWh.

## Tranché

- 24/11/2026 — Levier « stockage de 100 h » (fer-air), mini-projet décidé dans
  `Thematic_analysis/Production/Batteries_technologies/BRIEF.md` (tâche 43a2580c) : une technologie `fer_air` dans
  la brique europe ; les GW se répartissent entre les quatre pays au prorata de la demande nette annuelle moyenne ;
  « P GW, 100 h » = P GW électriques en charge comme en décharge et P × 100 h d'énergie rendue ; la grille fer-air
  est une quatrième famille de `results.json`, plafond du cas relevé à 45 résolutions dans les tests.
