# Cas C — Thermosensibilité : que coûte la pointe d'hiver, selon la météo ?

Remplacer les chaudières au gaz et au fioul par des pompes à chaleur ajoute de l'électricité surtout quand il fait
froid, et d'autant plus que le COP baisse par grand froid. Que coûtent ces PAC au système électrique français de
2035 (en énergie et en puissance), et de combien la réponse change-t-elle d'un hiver à l'autre ?

**Périmètre.** La France seule en 2035, parc du TYNDP 2026 NT+ fixé (pas d'investissement), dispatch horaire d'une
année, rejoué sur les 30 années météo (WS031 à WS060) du TYNDP 2026. Demande séparée en une part fixe et une part
thermosensible ; le chauffage est décrit par sa thermosensibilité, pas bâtiment par bâtiment. Voisins résumés par un
prix horaire qui ne suit pas la météo française, ou France isolée. Ni réseau intérieur, ni contraintes dynamiques des
centrales, ni réserves, ni aléas ; prévision parfaite ; prix bornés entre 0 €/MWh (écrêtement gratuit) et le coût de
la défaillance (3 000 €/MWh). Un cas d'école, pas une prévision. Repart du notebook
`thermosensitive_load` de tp-pommes (2025), qui faisait le même exercice sur l'année 2023 et une seule météo.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `decomposition` (régression de la demande sur la température), `validation_croisee`, `demande`, `thermosensibilite` et `facteur_chauffage` (le levier S), `cop`, `chaleur`, `pac`, `resoudre` (plusieurs années météo dans une résolution) |
| `grid.py` → `results.json` | les 63 résolutions (630 années de dispatch, dont 9 résolutions de sensibilités et 36 du levier S) de la page et du notebook, le surcoût pour le système électrique (énergie, puissance), le combustible évité, les pentes du surcoût en S, les contrôles |
| `figures.py` → `figures/` | `pointe_{fr,en}.png`, `hiver_{fr,en}.png`, `pente_{fr,en}.png` |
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
0,4 TWh près et leur pointe à 1,6 GW près. **Validation croisée** (régression refaite sur deux des trois années,
testée sur la troisième) : R² 0,960 à 0,973, écart horaire 1,8 à 2,3 GW, pointe à −1,2 / +4,0 GW près. **Mais les années
de calage ne descendent pas sous −4,1 °C** (température lissée), quand WS042 et WS060 vont à −8,1 et −7,5 °C : par grand
froid, la régression extrapole ses pentes.

**Ce que représentaient les pentes sous 5 et 0 °C.** Elles décrivent la demande *électrique* : par grand froid, elle
croît plus vite que les degrés-heures, parce que les PAC déjà comptées dans la demande du TYNDP 2035 perdent du COP et
que l'appoint résistif s'allume. Elles contiennent donc déjà une baisse de COP. Elles restent dans la demande native,
mais plus dans le profil de chaleur des PAC ajoutées : la version du 12/11 les y gardait puis divisait par COP(t), et
comptait deux fois la baisse du COP (pointe des PAC ≈ 20 % trop haute : 63,1 → 52,1 GW pour WS042, 60,5 → 49,2 pour
WS060).

**Le levier.** 25, 50 ou 100 % du chauffage au gaz, au fioul et au GPL de 2023 (113,6 TWh dans les logements, SDES
d'après le Ceren ; 56 TWh dans le tertiaire) passe aux PAC : 157,7 TWh de chaleur (rendement des chaudières 0,93), au
profil horaire des degrés-heures de la régression (sans les pentes sous 5 et 0 °C), normalisés pour qu'une année météo
moyenne des 30 fournisse toute la chaleur, divisés par le COP horaire du TYNDP 2026 (2,5 à −10 °C, 3,25 à 15 °C, tenu à 2,50 sous
−12,3 °C). Tout le fossile en PAC fait 55,7 TWh d'électricité en moyenne des 30 années (54,4 en médiane), de 45 à 75 TWh
selon l'hiver ; la pointe des PAC va de 26 à 49 GW.

**Le second levier : la thermosensibilité nationale S** (Tranché du 23/11/2026). C'est le lien avec l'outil « parc
bâti et thermosensibilité » du parcours (bloc bâtiment du Net Zero Game), qui donne S pour un scénario de parc :
rénovation, sobriété, résistances remplacées par des PAC, PAC hybrides. S est mesurée comme RTE et comme l'outil :
pente de la demande journalière sur la température journalière, jours sous 15 °C, sans correction de calendrier
(`model.thermosensibilite`). La demande TYNDP 2035 telle quelle a S = 2,2 GW/°C (médiane des 30 années météo, 2,0 à
2,3 ; RTE donnait 2,4 en 2020). La régression du cas, elle, a un gradient de 1,74 GW/°C : ses effets de mois absorbent
une partie de la pente, d'où l'intérêt de fixer la définition. Le levier multiplie la part chauffage de la demande
native (ses 26 coefficients, pentes sous 5 et 0 °C comprises ; pas la climatisation) par le facteur k qui donne S en
médiane des 30 années (`model.facteur_chauffage` : S est affine en k, S ≈ 0,48 + 1,74·k), sans PAC ajoutées. La grille
prend S = 1,5 ; 2,0 ; 2,6 ; 3,0 ; 3,85 ; 5,0 GW/°C (k = 0,59 à 2,65). 2,6, 3,0 et 3,85 sont les S des parts de PAC 25,
50 et 100 % : à même pente, la comparaison montre ce que S ne dit pas, la forme de la pointe.

**La puissance qui manque, rendue unique.** Le programme ne paie que l'énergie délestée : lacs (budget hebdomadaire) et
STEP déplacent le délestage d'une heure à l'autre à coût égal, et son maximum changeait de plusieurs GW d'un calcul à
l'autre (de plus de 13 GW pour un hiver froid, d'après la relecture). Le crochet `pommes_cases.systeme_fr.peak_hook`
ajoute, pour chaque année météo, une variable z ≥ délestage(h) pénalisée de 0,01 €/MW : parmi les dispatchs de coût
minimal, le solveur prend celui qui déleste le moins fort, et z est la **capacité ferme qui manque pour ne rien
délester**. Deux formulations ont été mesurées sur WS042 et WS060 (tout le fossile en PAC), chacune résolue quatre fois
(ordre des années, graine HiGHS, seule ou à deux), le 17/11, avant la correction du COP :

| formulation | délestage maximal WS042 / WS060 (GW) | coût, énergie délestée | temps |
|---|---|---|---|
| sans crochet (version du 12/11) | 68,0 / 66,5, puis 68,0 / 63,4 | identiques | 5 s |
| (a) z ≥ délestage, ε = 0,01 €/MW (retenue) | 55,0 / 53,5 les quatre fois | identiques à 1e-3 M€ | 6 s |
| (b) TAC à investir (54,7 k€/MW/an, 170 €/MWh) | capacité choisie 29,2 / 36,1 les quatre fois | autre programme | 10 s |

Les deux rendent la réponse unique. (a) est retenue : elle ne change ni le coût ni l'énergie délestée, ne dépend pas
du coût de la défaillance, et donne ce que le cas veut mesurer (la capacité ferme qui manque). (b) répond à une autre
question, le parc de pointe optimal : la TAC n'y couvre que les heures assez nombreuses (plus de 19 h par an) et, là
où elle est installée, remplace aussi le fioul et les effacements plus chers qu'elle (sans PAC, elle n'est pas
installée : WS037, WS042, WS060) ; c'est une piste de mini-projet. `tac_hook` reste dans `systeme_fr`, `resoudre(..., pointe="tac")` le prend.

**Le surcoût pour le système électrique** d'une année météo, par rapport à la même année sans PAC, en deux parts :
l'**énergie** (coût d'exploitation en plus, et le combustible d'une TAC, 170 €/MWh au gaz et au CO₂ du TYNDP 2035, pour
l'énergie qui serait délestée) et la **puissance** (la capacité ferme qui manque en plus, payée au prix annuel d'une
TAC neuve, 54,7 k€/MW/an, TYNDP 2024). **En regard**, le combustible évité : les chaudières ne brûlent plus 169,6 TWh
de gaz et de fioul (tout le fossile), 12,0 Md€/an au gaz et au CO₂ du TYNDP 2035 (70,8 €/MWh ; fioul compté au prix du
gaz, borne basse). Ni l'achat des PAC ni celui des chaudières évitées ne sont comptés.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python C_thermosensibilite/grid.py --rapide     # contrôle d'installation : 2 années météo, 2 résolutions, ≈ 20 s
python C_thermosensibilite/grid.py              # la grille : 63 résolutions, ≈ 30 min, jusqu'à 11 Go de mémoire (MacBook Pro M3 Max)
python C_thermosensibilite/figures.py
python C_thermosensibilite/build_page.py        # → page.html, à ouvrir dans un navigateur
python C_thermosensibilite/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace C_thermosensibilite/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : la page et le notebook n'ont pas besoin de la grille (le notebook refait en direct
quatre années météo, ≈ 30 s). Grille du 23/11/2026 au commit `4f326eb` : 63 résolutions, 29 min en tout (1 586 s de
calcul), 11,3 Go de mémoire résidente au plus. Temps mesurés (HiGHS, MacBook Pro M3 Max, pommes 0.11.0, 17/11/2026) : 10 années météo empilées, 3,5 M variables, ≈ 40 s ; France isolée, 1,8 M variables,
≈ 20 s ; deux années, 0,7 M variables, ≈ 6 s. Le terme de pointe (`peak_hook`) coûte ≈ 15 % de temps en plus.

## Ce que dit le cas

Voisins au prix horaire moyen, 30 années météo (`results.json`, grille au commit `4f326eb`). Surcoût pour le système
électrique par rapport à la même année sans PAC, min. à max. (médiane) :

| part du chauffage fossile en PAC | électricité des PAC (TWh) | pointe des PAC (GW) | puissance manquante en plus (GW) | énergie (Md€/an) | puissance (Md€/an) | surcoût (Md€/an) | €/MWh de PAC | combustible évité (Md€/an) |
|---|---|---|---|---|---|---|---|---|
| 25 % | 11 à 19 | 7 à 12 | 0 à 12 (méd. 0) | 0,7 à 1,5 | 0 à 0,7 | 0,7 à 2,2 (méd. 1,0) | 61 à 121 (méd. 67) | 3,0 |
| 50 % | 23 à 37 | 13 à 25 | 0 à 25 (méd. 8) | 1,5 à 3,3 | 0 à 1,4 | 1,5 à 4,7 (méd. 2,4) | 62 à 129 (méd. 83) | 6,0 |
| 100 % | 45 à 75 | 26 à 49 | 0 à 49 (méd. 25) | 3,0 à 7,9 | 0 à 2,7 | 3,0 à 10,6 (méd. 5,8) | 64 à 145 (méd. 104) | 12,0 |

La thermosensibilité nationale (définition RTE, ci-dessus) passe de 2,2 GW/°C sans PAC ajoutées à 2,6, 3,0 et 3,8 GW/°C
pour 25, 50 et 100 % du fossile en PAC (médianes des 30 années).

- **Sans PAC, le système de 2035 passe 26 hivers sur 30 sans délester** (borne optimiste : voisins au prix moyen) ; les
  4 autres (WS040, WS042, WS043, WS060) manquent de 2,5 à 7 GW pendant 2 ou 3 heures.
- **Le même choix coûte du simple au triple et demi selon l'hiver** : tout le fossile en PAC coûte au système
  électrique 3,0 Md€/an dans l'hiver le plus doux (WS045, jamais sous 0 °C) et 10,6 Md€/an dans celui qui a l'heure la
  plus froide (WS042, −10,6 °C). Le surcoût suit le froid de l'hiver (corrélation −0,86 avec la température moyenne de
  janvier, février et décembre, −0,77 avec la plus basse).
- **C'est surtout de l'énergie** : l'exploitation en plus (combustible, CO₂, imports, effacements, et la TAC qui sert
  l'énergie qui serait délestée) fait 76 % du surcoût sur les 30 hivers (63 à 100 % selon l'hiver), la capacité ferme
  le reste. La puissance compte davantage dans l'écart entre hivers (34 % de la variance du surcoût, l'énergie 66 %).
- **En regard, le combustible évité pèse plus** : les chaudières ne brûlent plus 169,6 TWh de gaz et de fioul, 12,0 Md€/an
  au gaz et au CO₂ du TYNDP 2035, plus que le surcoût du système électrique dans les 30 hivers. Ce n'est pas un bilan :
  ni l'achat des PAC ni celui des chaudières évitées ne sont comptés.
- **Dimensionner sur l'hiver médian ne suffit pas** : la capacité ferme qui manque en plus vaut 25 GW en médiane et
  49 GW dans le pire hiver (pour 100 % du fossile).
- **Les voisins comptent autant que la météo.** France isolée, même sans PAC, le système déleste dans les 30 hivers
  (13 GW manquants en médiane, jusqu'à 29) ; avec tout le fossile en PAC, 47 GW en médiane (jusqu'à 74), et un surcoût
  de 5,3 à 14,2 Md€/an. La vérité est entre les deux : les voisins ont souvent froid en même temps.
- **Le prix du modèle suit le prix publié** pour les mêmes 30 années (corrélation 0,80 avec le jeu POMMES `etage1`), mais
  avec un écart plus étroit (47 à 52 €/MWh contre 30 à 79) : ses voisins ont le même prix toutes les années.

**La thermosensibilité nationale S** (levier S, sans PAC ajoutées ; surcoût par rapport à la demande TYNDP 2035, S =
2,2 GW/°C ; 30 années météo, min. à max., médiane) :

| S (GW/°C) | facteur du chauffage | voisins moyens : surcoût (Md€/an) | dont énergie / puissance (méd.) | puissance manquante (GW) | France isolée : surcoût (Md€/an) |
|---|---|---|---|---|---|
| 1,5 | 0,59 | −2,3 à −1,1 (−1,5) | −1,5 / 0,0 | −7 à 0 (0) | −4,5 à −0,7 (−2,2) |
| 2,0 | 0,87 | −1,0 à −0,4 (−0,5) | −0,5 / 0,0 | −6 à 0 (0) | −1,6 à −0,3 (−0,8) |
| 2,2 (TYNDP 2035) | 1 | 0 | 0 | 0 | 0 |
| 2,6 | 1,22 | 0,6 à 2,1 (0,9) | 0,8 / 0,0 | 0 à 12 (0) | 0,8 à 3,2 (1,6) |
| 3,0 | 1,47 | 1,4 à 4,7 (2,2) | 1,8 / 0,4 | 0 à 25 (8) | 2,0 à 6,9 (3,5) |
| 3,85 | 1,98 | 2,9 à 11,4 (6,0) | 4,3 / 1,5 | 0 à 53 (27) | 5,2 à 14,9 (8,4) |
| 5,0 | 2,65 | 6,1 à 21,1 (11,5) | 8,5 / 2,9 | 14 à 90 (53) | 10,3 à 25,8 (15,5) |

- **Le surcoût est convexe en S.** Voisins au prix moyen, chaque GW/°C de plus coûte 2,0 à 2,4 Md€/an en médiane des
  hivers entre 1,5 et 2,6 GW/°C, puis 3,5 (de 2,6 à 3,0), 4,2 (de 3,0 à 3,85) et 4,8 Md€/an (de 3,85 à 5,0 ; 8,4 dans le
  pire hiver) ; France isolée, de 2,9 à 6,1 (9,5 au pire). Un parc rénové (S sous 2,2) est un gain : 1,5 Md€/an en
  médiane à S = 1,5, jusqu'à 2,3 selon l'hiver (2,2 et 4,5 France isolée).
- **Une fois que le système déleste, chaque GW/°C de plus demande 19 à 22 GW de capacité ferme** en médiane des hivers
  (jusqu'à 33) : la pente multipliée par la vingtaine de degrés entre 15 °C et les jours les plus froids.
- **À même pente, même coût, ici.** À S = 3,85, tout le fossile en PAC coûte 5,8 Md€/an en médiane (10,6 au pire), la
  demande mise à l'échelle 6,0 (11,4) : la pente porte l'essentiel de la réponse. Ce que S ne voit pas, c'est la forme
  de chaque technologie par grand froid : le COP abaissé à 1,9 à −10 °C relève de 27 % la pointe des PAC du pire hiver,
  et une PAC hybride ferait l'inverse. L'outil « parc bâti » donne S, ce cas en donne le coût.

**Sensibilités** (tout le fossile en PAC, voisins moyens, les 30 années météo refaites ; min. à max., médiane) :

| variante | pointe des PAC (GW) | puissance manquante (GW) | surcoût (Md€/an) | €/MWh de PAC |
|---|---|---|---|---|
| le cas | 26 à 49 | 0 à 49 (25) | 3,0 à 10,6 (5,8) | 64 à 145 (104) |
| COP 1,9 à −10 °C au lieu de 2,5 (abaissé linéairement sous 7 °C) | 29 à 63 | 0 à 63 (31) | 3,0 à 12,4 (6,5) | 64 à 155 (112) |
| chaudières à 0,85 au lieu de 0,93 | 24 à 45 | 0 à 45 (22) | 2,7 à 9,6 (5,2) | 63 à 142 (101) |
| tertiaire à 64 TWh au lieu de 56 (série SDES 2020, PCS) | 27 à 52 | 0 à 52 (27) | 3,1 à 11,2 (6,2) | 64 à 146 (106) |
| TAC −30 % / +30 % (sans résolution) | idem | idem | 3,0 à 9,8 (5,4) / 3,0 à 11,5 (6,3) | 64 à 133 (96) / 64 à 156 (111) |

Aucune ne change l'ordre de grandeur ni l'écart d'un hiver à l'autre (du simple au triple et demi, ou au quadruple
avec le COP abaissé). La plus forte est le COP par grand froid : +27 % sur la pointe des PAC du pire hiver (63 GW),
+11 % sur le surcoût médian ; c'est la seule où le surcoût dépasse le combustible évité, dans un hiver (WS042,
12,4 contre 12,0 Md€/an). L'énergie reste les trois quarts du surcoût (74 à 76 %).

« L'hiver le plus froid », sur la page et dans les figures, est WS060 : la température moyenne de janvier, février et
décembre la plus basse des 30 (2,1 °C). WS042 a l'heure la plus froide (−10,6 °C) et le surcoût le plus haut.

**Avant → après la reprise du 17/11** (100 % du fossile, voisins moyens) : pointe des PAC 28-63 → 26-52 GW ; électricité
44-81 → 45-75 TWh ; puissance manquante 0-73 (méd. 35) → 0-52 GW (méd. 26) ; « coût de la pointe » 2,9-13,1 (méd. 6,5) →
surcoût 3,0-10,9 Md€/an (méd. 5,9) ; 64-168 (méd. 117) → 64-146 €/MWh de PAC (méd. 105). Les GW baissent de deux
façons : le COP n'est plus compté deux fois, et le délestage maximal, rendu unique, n'est plus celui, au hasard des
lacs et des STEP, d'un dispatch de même coût.

**Avant → après la correction du COP du 23/11** (cubique ajustée en float64 : 2,50 au lieu de 2,33 à −10 °C ; 100 % du
fossile, voisins moyens) : pointe des PAC 26-52 → 26-49 GW ; puissance manquante 0-52 (méd. 26) → 0-49 GW (méd. 25) ;
surcoût 3,0-10,9 (méd. 5,9) → 3,0-10,6 Md€/an (méd. 5,8) ; 64-146 (méd. 105) → 64-145 €/MWh de PAC (méd. 104). Sans
PAC, rien ne change (mêmes coûts, délestages et prix au centime près).

**L'erreur du notebook de 2025, présentée justement.** Son texte annonçait 68 TWh de PAC pour 169 TWh de chauffage
fossile, son code 56 TWh. 169 / 3 = 56 : le code avait raison pour un COP de 3 (68 = 169 / 2,5). Les deux divisaient du
*combustible* par un COP ; ce cas compte la chaleur (0,93 × 169,6 = 157,7 TWh) et un COP horaire, et retombe sur
55,7 TWh en moyenne des 30 années (54,4 en médiane) : les deux oublis (rendement des chaudières, baisse du COP par grand
froid) se compensent. Ce qui manquait au notebook de 2025, c'est la dispersion (45 à 75 TWh selon l'hiver) et surtout la
pointe (26 à 49 GW), qu'une seule année et un COP constant ne pouvaient pas montrer.

## Variante d'été

`ete/` pose la question inverse, pour l'été : un été comme 2026 (chaleur, climatisation, nucléaire bridé par la
température des fleuves, sécheresse) peut-il devenir la norme, et que coûte-t-il à la France de 2035 ? Même modèle
(elle réutilise `model.py`), plus un bridage du nucléaire calé sur l'été 2026 de RTE, un été construit aussi chaud que
2026, et trois investissements (batteries, PV, TAC). En bref : aucun été de ce type dans les 30 années de 2035 (deux
comme 2003) ; il coûte 0,2 à 0,6 Md€ si les voisins vendent, jusqu'à 1,2 Md€ et 5 GW qui manquent le soir sans eux.
Détails, figures et limites : `ete/README.md`.

## Limites

- **Périmètre** : les voisins n'ont pas la météo française : un hiver froid en France n'est pas froid en Allemagne, ce
  qui rend les imports trop faciles (borne optimiste) ; la France isolée est la borne pessimiste. Ni réseau intérieur,
  ni contraintes dynamiques, ni réserves, ni aléas ; **prévision parfaite** de l'année (lacs et STEP savent quand
  viendra le froid).
- **Prix bornés** : plancher à 0 €/MWh (écrêtement gratuit), plafond au coût de la défaillance (3 000 €/MWh).
- **La puissance manquante** est la capacité ferme qu'il faudrait pour ne rien délester, payée au prix d'une TAC neuve :
  pas le parc de pointe optimal (qui laisserait délester les heures trop rares, moins de 19 h par an), ni des
  effacements, du stockage ou des imports en plus (piste de mini-projet, `pointe="tac"`).
- **La chaleur** : le chauffage fossile de 2023 est « à climat réel » ; 2023 a été doux, la chaleur d'une année moyenne
  est sans doute un peu plus haute. Pas d'appoint résistif des PAC ajoutées ; la rénovation passe par le levier S. Le rendement de 0,93 (chaudière à
  condensation récente, TYNDP) appliqué au parc existant est un choix du cas : à 0,85, il resterait 9 % de chaleur en
  moins à fournir. Le chauffage fossile du tertiaire (56 TWh) est repris du notebook de 2025, la série Ceren du SDES
  s'arrêtant en 2020.
- **Le levier S ne dit que la pente** : il garde la forme horaire du chauffage de la demande TYNDP 2035. Des PAC dont le
  COP baisse par grand froid creusent davantage la pointe, des hybrides moins. Pas de combustible évité pour ce levier
  (seul l'outil « parc bâti » sait quel vecteur perd sa chaleur), ni le coût de la rénovation ou des appareils.
- **La régression extrapole** sous −4,1 °C (température lissée), où ne descend aucune des 3 années de calage.
- **Ce qui ne change pas d'une année météo à l'autre** : hydraulique, disponibilité du nucléaire (l'enveloppe
  hebdomadaire maximale de sa production dans les 3 WS du TYNDP, donc un nucléaire au mieux de sa forme) et recharge
  des VE. La part thermosensible du TYNDP 2035 contient déjà ses propres PAC : le levier s'y ajoute (25 % ≈ 14 TWh en
  plus) ; les PAC hybrides du TYNDP (≈ 2 TWh) sont retirées de la demande native.
- **Hors du coût** : la prime des paliers d'échange guide le solveur mais n'est pas dans le coût d'exploitation compté
  (0,19 à 0,29 Md€/an, `prime_echanges_meur`) ; l'achat des PAC et des chaudières évitées ; le combustible évité est
  compté au prix du gaz, fioul compris (borne basse).

## Tranché

- 23/11/2026 — Le lien entre le cas C et l'outil « parc bâti et thermosensibilité » du parcours (bloc bâtiment du Net
  Zero Game) est la **thermosensibilité nationale d'hiver S** (GW/°C), mesurée comme RTE et comme l'outil : pente de la
  demande journalière sur la température journalière, jours sous 15 °C, sans correction de calendrier (2,2 GW/°C pour la
  demande TYNDP 2035, médiane des 30 années météo). La rénovation, la sobriété, les résistances remplacées par des PAC et
  les PAC hybrides restent dans l'outil, qui donne S ; le cas n'a pas de levier « part du parc rénovée » à lui.
- 23/11/2026 — Le levier S du cas multiplie la part chauffage de la demande native (ses 26 coefficients, pentes sous 5
  et 0 °C comprises) par le facteur qui donne S en médiane des 30 années météo ; la climatisation ne bouge pas. Le
  surcoût se mesure par rapport à la demande TYNDP 2035 telle quelle (S = 2,2) : sous 2,2, c'est un gain.
- 23/11/2026 — Le levier « part du chauffage fossile en PAC » reste, et chaque résultat affiche sa thermosensibilité S.
- 23/11/2026 — Grille de S : 1,5 ; 2,0 ; 2,6 ; 3,0 ; 3,85 ; 5,0 GW/°C, 30 années météo, voisins au prix moyen **et**
  France isolée (2,6, 3,0 et 3,85 tombent sur les parts de PAC 25, 50 et 100 % : même pente, forme différente).
- 23/11/2026 — Le cas C lève pour lui seul la limite de 30 résolutions du dépôt : sa grille en compte 63 (27, plus 36
  pour le levier S), environ 30 min sur le Mac (`grid.MAX_RESOLUTIONS`, `write_results(..., max_solves=…)`).
- 23/11/2026 — Le COP est corrigé avant le recalcul : la cubique était ajustée en float32 et sous-estimait le grand
  froid (2,33 au lieu de 2,50 à −10 °C) ; ajustée en float64 (écart max 0,005) et tenue à son minimum sous −12,3 °C.
