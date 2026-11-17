# Cas C — Thermosensibilité : que coûte la pointe d'hiver, selon la météo ?

Remplacer les chaudières au gaz et au fioul par des pompes à chaleur ajoute de l'électricité surtout quand il fait
froid, et d'autant plus que le COP baisse par grand froid. Que coûte cette pointe au système électrique français de
2035, et de combien la réponse change-t-elle d'un hiver à l'autre ?

**Périmètre.** La France seule en 2035, parc du TYNDP 2026 NT+ fixé (pas d'investissement), dispatch horaire d'une
année, rejoué sur les 30 années météo (WS031 à WS060) du TYNDP 2026. Demande séparée en une part fixe et une part
thermosensible ; le chauffage est décrit par sa thermosensibilité, pas bâtiment par bâtiment. Voisins résumés par un
prix horaire qui ne suit pas la météo française, ou France isolée. Ni réseau intérieur, ni contraintes dynamiques des
centrales, ni réserves, ni aléas ; prévision parfaite. Un cas d'école, pas une prévision. Repart du notebook
`thermosensitive_load` de tp-pommes (2025), qui faisait le même exercice sur l'année 2023 et une seule météo.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `decomposition` (régression de la demande sur la température), `demande`, `cop`, `pac`, `resoudre` (plusieurs années météo dans une résolution) |
| `grid.py` → `results.json` | les 18 résolutions (180 années de dispatch) de la page et du notebook, le coût de la pointe, les contrôles |
| `figures.py` → `figures/` | `pointe_{fr,en}.png`, `hiver_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

**Le système** vient de la brique commune `pommes_cases.systeme_fr`, lue dans `data/systeme/` (TYNDP 2026 NT+,
CC BY 4.0 ; `data/construire_systeme.py`) : nucléaire 63 GW (disponibilité hebdomadaire tirée de la production du
TYNDP), PV 72 GW, éolien 37,6 + 10,8 GW aux facteurs de charge de chaque WS (`data/meteo`), fil de l'eau et autres
productions du TYNDP, lacs (énergie hebdomadaire du TYNDP), STEP 4,2 GW, gaz et fioul 8,5 GW au gaz et au CO₂ du TYNDP
2035, effacements 6,6 GW à 350 €/MWh, électrolyseurs 8 GW qui consomment sous la valeur de l'hydrogène, recharge des
VE du TYNDP, délestage à 3 000 €/MWh. Les échanges : le prix horaire des six voisins (jeu `tyndp2026`), moyenné sur les
3 WS publiés, et une pente de 0,25 €/MWh par GW échangé, dans la limite des capacités d'échange (22,0 GW en import,
27,6 GW en export). La pente et la valeur de l'hydrogène (60 €/MWh) sont calées sur le TYNDP : avec ses propres voisins,
le prix français du modèle suit celui du TYNDP heure par heure (corrélation 0,95, moyenne 49,6 contre 51,5 €/MWh),
l'électrolyse aussi (34,7 contre 33,7 TWh) ; le solde exportateur est plus fort (41 contre 28 TWh).

**La demande de chaque WS.** Le TYNDP ne publie la demande que pour WS032, WS037 et WS059. Une régression sur ces 3 ans
(R² = 0,951, écart-type des résidus 2,5 GW) la sépare en une part calendaire (heure de la semaine, mois), une part
chauffage (degrés-heures sous 15 °C d'une température lissée sur 12 h, gradient par heure du jour, pentes en plus sous
5 et 0 °C) et une part climatisation (au-dessus de 20 °C). La demande d'un autre WS : la part fixe plus la part
thermosensible recalculée sur sa température. Reconstruite, la demande des 3 WS publiés retrouve leur énergie à
0,4 TWh près et leur pointe à 1,6 GW près.

**Le levier.** 25, 50 ou 100 % du chauffage au gaz, au fioul et au GPL de 2023 (113,6 TWh dans les logements, SDES
d'après le Ceren ; 56 TWh dans le tertiaire) passe aux PAC : 158 TWh de chaleur (rendement des chaudières 0,93), au
profil horaire de la part chauffage, divisés par le COP horaire du TYNDP 2026 (2,3 à −10 °C, 3,3 à 15 °C). Pour une
année moyenne, tout le fossile en PAC fait ≈ 54 TWh d'électricité ; de 44 à 81 TWh selon l'hiver.

**Le coût de la pointe** d'une année météo, par rapport à la même année sans PAC : le coût d'exploitation en plus,
plus la puissance qui manque (délestage maximal) payée au prix annuel d'une turbine à combustion (54,7 k€/MW/an,
TYNDP 2024), plus le gaz qu'elle brûlerait à la place du délestage (170 €/MWh au gaz et au CO₂ du TYNDP 2035).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python C_thermosensibilite/grid.py --rapide     # contrôle d'installation : 2 années météo, 2 résolutions, ≈ 20 s
python C_thermosensibilite/grid.py              # la grille : 18 résolutions, ≈ 9 min (MacBook Pro M3 Max)
python C_thermosensibilite/figures.py
python C_thermosensibilite/build_page.py        # → page.html, à ouvrir dans un navigateur
python C_thermosensibilite/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace C_thermosensibilite/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : la page et le notebook n'ont pas besoin de la grille (le notebook refait en direct
quatre années météo, ≈ 30 s). Temps mesurés (HiGHS, MacBook Pro M3 Max, pommes 0.11.0, 17/11/2026) : 10 années
météo empilées, 3,5 M variables, 30 s ; France isolée, 1,8 M variables, 12 s ; une année seule, 0,35 M variables,
≈ 2 s.

## Ce que dit le cas

Voisins au prix horaire moyen, 30 années météo (`results.json`) :

| part du chauffage fossile en PAC | électricité des PAC (TWh) | pointe des PAC (GW) | puissance manquante en plus (GW) | coût de la pointe (Md€/an) | €/MWh de PAC |
|---|---|---|---|---|---|
| 25 % | 11 à 20 | 7 à 16 | 0 à 16 | 0,7 à 2,6 (méd. 1,0) | 62 à 146 (méd. 69) |
| 50 % | 22 à 40 | 14 à 32 | 0 à 41 | 1,4 à 5,7 (méd. 2,6) | 63 à 164 (méd. 93) |
| 100 % | 44 à 81 | 28 à 63 | 0 à 73 | 2,9 à 13,1 (méd. 6,5) | 64 à 168 (méd. 117) |

- **Sans PAC, le système de 2035 passe 26 hivers sur 30 sans délester** ; les 4 autres (WS040, WS042, WS043, WS060, les
  plus froids) manquent de 2,5 à 7 GW quelques heures.
- **Le même choix coûte du simple au quadruple selon l'hiver** : tout le fossile en PAC coûte 2,9 Md€/an dans l'hiver
  le plus doux (WS045, jamais sous 0 °C) et 13,1 Md€/an dans le plus froid (WS042, −10,6 °C). Le coût suit le
  froid de l'hiver (corrélation −0,84 avec la température moyenne de décembre à février, −0,79 avec la plus basse) :
  c'est la puissance qui manque, plus que l'énergie, qui coûte.
- **Dimensionner sur l'hiver médian ne suffit pas** : la puissance qui manque en plus vaut 35 GW en médiane et 73 GW
  dans le pire hiver (pour 100 % du fossile).
- **Les voisins comptent autant que la météo.** France isolée, même sans PAC, le système déleste dans 29 hivers sur 30
  (16 GW manquants en médiane) ; avec PAC, 61 GW en médiane. La vérité est entre les deux : les voisins ont souvent froid
  en même temps.
- **Le prix du modèle suit le prix publié** pour les mêmes 30 années (corrélation 0,80 avec le jeu POMMES `etage1`), mais
  avec un écart plus étroit (47 à 52 €/MWh contre 30 à 79) : ses voisins ont le même prix toutes les années.

**L'erreur du notebook de 2025.** Son texte annonçait 68 TWh de PAC pour 169 TWh de chauffage fossile, son code 56 TWh.
169 / 3 = 56 : le code avait raison pour un COP de 3 (68 = 169 / 2,5). Mais les deux divisaient du *combustible* par un
COP : la chaleur vaut 0,93 × 169 ≈ 158 TWh, et le COP tombe à 2,3 par −10 °C. Ce cas donne 44 à 81 TWh selon l'hiver,
54 dans l'hiver médian, et surtout une pointe de 28 à 63 GW.

## Limites

Les voisins n'ont pas la météo française : un hiver froid en France n'est pas froid en Allemagne, ce qui rend les
imports trop faciles (borne optimiste) ; la France isolée est la borne pessimiste. Hydraulique, disponibilité du
nucléaire et recharge des VE sont celles du TYNDP (moyenne ou enveloppe des 3 WS publiés) pour les 30 années. La part
thermosensible du TYNDP 2035 contient déjà ses propres PAC : le levier s'y ajoute (25 % ≈ 14 TWh en plus). Le chauffage
fossile du tertiaire (56 TWh) est repris du notebook de 2025, la série Ceren du SDES s'arrêtant en 2020. Le coût de la
pointe paie la puissance manquante au prix d'une TAC neuve, sans chercher le parc de pointe optimal (piste de
mini-projet).
