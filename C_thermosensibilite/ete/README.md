# Cas C, variante d'été — un été comme 2026 peut-il devenir la norme, et que coûte-t-il ?

L'été 2026 a été le plus chaud mesuré en France (indicateur thermique national 24,0 °C, +3,6 °C au-dessus de la
normale ; 2003 : +2,7 °C). Jusqu'à 13,4 GW de nucléaire ont été indisponibles à cause de la chaleur et de la
sécheresse, la climatisation a fait monter la pointe du soir, l'hydraulique a été la deuxième plus basse en 50 ans.
Trois questions : un tel été peut-il devenir la norme ? que coûterait-il au système électrique français de 2035 ?
comment le mix doit-il évoluer pour s'y préparer ?

**Périmètre.** Celui du cas C (`../README.md`) : la France seule en 2035, parc du TYNDP 2026 NT+ fixé, dispatch horaire
d'une année, rejoué sur les 30 années météo du TYNDP 2026 ; voisins résumés par le prix horaire d'années moyennes, ou
France isolée. En plus : le nucléaire bridé par la chaleur des fleuves, la climatisation qui se développe, un été
construit aussi chaud que 2026, une option sécheresse, trois investissements. Un cas d'école, pas une prévision.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `hypotheses.yaml` | chaque hypothèse de la variante : valeur, unité, source, statut (le reste vient de `../hypotheses.yaml`) |
| `model.py` | `frequence`, `proxy_fleuve`, `Courbe` et `bridage`, `calage`, `annee` (un scénario), `resoudre_ete` ; réutilise `../model.py` |
| `grid.py` → `results.json` | la fréquence, le nucléaire perdu des 30 années, 13 résolutions (scénarios et investissements) |
| `figures.py` → `figures/` | `frequence_{fr,en}.png`, `verdict_{fr,en}.png` |
| `explorer.py` | à parcourir cellule par cellule dans Spyder : la fréquence, la courbe de bridage, un dispatch |
| `ancrages.py` | recalcule les ancrages ERA5 de `hypotheses.yaml` (demande les zips bruts du PECD v4.2, hors du dépôt) |

## Le modèle

**Un été comme 2026, sur la température des 30 années météo.** Les années météo du TYNDP donnent la température
pondérée par la population. Sur cette grandeur, la moyenne de juin à août vaut 19,22 °C en 1991-2019 et 21,89 °C en
2003 (ERA5, PECD v4.2) : +2,67 °C, l'écart de l'indicateur de Météo-France (+2,7 °C). Un été 2026 (+3,6 °C) vaut donc
22,8 °C. Les 30 années météo d'une année cible sont 3 modèles climatiques × 10 années simulées autour d'elle, scénario
SSP2-4.5.

**Le nucléaire bridé par la chaleur.** La disponibilité du cas C (l'enveloppe hebdomadaire de la production du TYNDP,
la même pour les 30 années) est multipliée par `1 − u(Tp)`. `Tp`, le proxy de la température des fleuves, est la
température de l'air lissée sur 7 jours (l'eau suit l'air avec quelques jours de retard ; Mohseni et al., 1998).
`u` monte linéairement de 0 à `t0` jusqu'à `u_max` à `t1` :

- `u_max` = 25 % de la capacité disponible : à l'été 2026, RTE a compté 13,4 GW indisponibles au plus fort, 29 % de la
  capacité qui aurait été disponible, dont 1,8 GW à Gravelines à cause des méduses (retirés) ;
- `t1` = 27,03 °C, le proxy le plus chaud de l'été construit : la pointe de 2026 y est atteinte ;
- `t0` = 21,44 °C, calé pour que l'été construit perde 8 TWh de potentiel nucléaire (RTE : « volume maximal d'environ
  10 TWh » en 2026, qui contient des arrêts qui auraient eu lieu sans aléa ; 6 TWh en 2003, 3 TWh en 2020).

Contrôles, sur des étés qui n'ont pas servi au calage : ERA5 2003 perd 3,3 TWh et 9,0 GW au plus (RTE : 6 TWh, sous une
réglementation plus stricte qu'aujourd'hui) ; ERA5 2019, 1,1 TWh ; WS037, l'année centrale du TYNDP, 0,3 TWh. C'est un
calage sur un seul été, pas une validation. Une seule courbe pour tout le parc : les centrales que RTE cite (Chooz,
Saint-Alban, Golfech, Bugey, Cattenom) font ≈ 17 GW, 27 % du parc. L'enveloppe du modèle vaut ≈ 41 GW à la mi-août
(46 GW en 2026 d'après RTE) : la perte maximale y fait 10,2 GW, pas 11,6.

**La climatisation qui se développe.** La part de la demande au-dessus de 20 °C (régression du cas C sur la demande du
TYNDP 2035, qui contient déjà sa climatisation : 0,6 à 1,5 GW/°C selon l'heure ; RTE mesure aujourd'hui 0,7 à
1,1 GW/°C au-dessus de 25 °C) est multipliée par 1,5 ou 2. Taux d'équipement des ménages : 14 % en 2016, 25 % en 2020
(ADEME, 2021).

**L'été construit** : WS045, l'été le plus chaud des 30 années météo de 2035 (22,04 °C), réchauffé uniformément de
juin à août jusqu'à 22,8 °C (raccord en demi-cosinus sur 14 jours avant et après). Le PV et l'éolien de WS045 restent
ceux de WS045. **La sécheresse** : budgets des lacs et fil de l'eau des semaines de juin à août × 0,85 (RTE : 10,8 TWh
en 2026, 12,3 en 2025, 10,2 en 2022).

**Cinq scénarios** : référence (le cas C), nucléaire bridé, bridé + clim × 1,5, bridé + clim × 2, et « pire »
(bridé, clim × 2, sécheresse). **Le surcoût** d'un scénario se compte contre la même année météo en référence, avec la
méthode du cas C : l'énergie (exploitation en plus, imports nets compris, donc les exports perdus ; l'énergie délestée
servie par une TAC à 170 €/MWh) et la puissance (le délestage maximal en plus, payé 54,7 k€/MW/an). **Ce qui couvre** :
le manque de juin à août (nucléaire produit en moins, demande en plus, hydraulique en moins) se répartit entre exports
en moins, imports en plus, gaz, électrolyse en moins, stockage et effacements, délestage.

**Trois investissements**, sur l'été construit (référence et pire) : batteries de 4 h, +5 et +10 GW (59,3 k€/MW/an,
TYNDP 2024) ; PV au sol, +20 GW (28,4 k€/MW/an) ; une TAC à investir à la place du délestage (`tac_hook` du cas C,
France isolée). Le **gain net** est le coût complet de l'année sans l'investissement moins le coût complet avec, coût
annuel de l'investissement compris (délestage au coût de la défaillance, 3 000 €/MWh).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python C_thermosensibilite/ete/grid.py --rapide            # contrôle d'installation : 1 résolution, ≈ 15 s, ≈ 1,5 Go
python C_thermosensibilite/ete/grid.py --par-resolution 5  # la grille sur une machine de 16 Go (21 résolutions)
python C_thermosensibilite/ete/grid.py                     # la grille, 10 années par résolution (13 résolutions)
python C_thermosensibilite/ete/figures.py
python tests/test_cases.py                                  # dont test_ete_bridage
```

Dans Spyder : ouvrir `C_thermosensibilite/ete/explorer.py` et exécuter les cellules une à une (Ctrl+Entrée).

Temps mesurés (HiGHS, MacBook Pro M3 Max, 23/11/2026) : la grille, 13 résolutions, 6 min 48 ; 10 années par résolution
(3,5 M variables) ≈ 40 s et **5,9 Go de mémoire au plus** ; `--rapide` (0,7 M variables) 13 s et 1,5 Go. Sur une machine
de 16 Go, `--par-resolution 5` (≈ 3 Go) laisse de la marge.

## Ce que dit le cas

`results.json`, grille du 23/11/2026. Figures : `figures/frequence_fr.png`, `figures/verdict_fr.png`.

**1. La norme ? Pas en 2035, peut-être vers 2040.** Dans les 30 années météo de 2035, 2 étés sont aussi chauds que 2003
(WS043, WS045 : 21,9 et 22,0 °C), aucun n'atteint 2026 (22,8 °C) ; la moyenne des 30 (20,1 °C) est déjà 0,9 °C au-dessus
de 1991-2019. Dans la fenêtre 2040 : 5 étés comme 2003 (un sur six) et 1 comme 2026. Trois modèles climatiques, un
scénario (SSP2-4.5), 30 années : un ordre de grandeur, pas une probabilité. RTE situe les indisponibilités nucléaires de l'été
2026 dans « les derniers percentiles des situations projetées » par Futurs énergétiques 2050.

**2. Le nucléaire perdu dans les 30 années météo de 2035** (bridage seul, voisins au prix moyen) : 0,6 TWh en médiane,
5,9 TWh au plus (WS045), jusqu'à 8,9 GW au plus fort (WS043). Ce qu'il coûte au système : 16 M€ en médiane, 157 M€ au
plus. Il suit l'énergie perdue (corrélation 0,99) et passe presque entièrement par des exports en moins. Le proxy
compte : lissé sur 3 jours au lieu de 7, la médiane des 30 années monte à 2,1 TWh ; sur 14 jours, elle tombe à
0,02 TWh (courbe recalée à chaque fois sur l'été construit).

**3. L'été construit (un été comme 2026 en 2035) coûte 0,2 à 0,6 Md€ avec des voisins qui vendent, 0,2 à 1,2 Md€ sans
eux.** Surcoût contre le même été en référence :

| scénario | voisins au prix moyen (Md€) | France isolée (Md€) | France isolée : puissance qui manque en plus |
|---|---|---|---|
| nucléaire bridé (8 TWh, 10,2 GW au plus) | 0,22 | 0,17 | 0 |
| + clim × 1,5 | 0,37 | 0,46 | 0 |
| + clim × 2 | 0,51 | 1,07 | 4,5 GW (31 h) |
| + sécheresse | 0,59 | 1,21 | 5,0 GW (51 h) |

- **Ce qui couvre.** Avec des voisins qui vendent, le manque de juin à août (14 TWh dans le pire scénario : 4,8 de
  nucléaire produit en moins, 7,6 de climatisation en plus, 1,6 d'hydraulique en moins) est comblé par 7,7 TWh
  d'exports en moins, 5,3 TWh d'imports en plus et 0,9 TWh d'électrolyse en moins. **Aucun gaz, aucun délestage.** La
  France exporte encore 12,5 TWh de juin à août (20,2 en référence ; RTE : 23,7 TWh à l'été 2026). Le prix des jours
  les plus chauds passe de 39 à 44 €/MWh.
- **Sans voisins**, ce sont le gaz (+3,1 TWh), l'électrolyse (−4,9 TWh : les 8 GW d'électrolyseurs de 2035 sont le
  premier tampon), les effacements et les STEP. À partir de clim × 2, il manque 4,5 à 5 GW en fin d'après-midi et le soir (heures 15 à 23
  des données) pendant 30 à 50 h. Le
  prix des jours les plus chauds monte à 730-800 €/MWh.
- **Le nucléaire perdu se voit moins dans la production que dans la disponibilité** : 8 TWh de potentiel en moins,
  4,8 à 6,5 TWh de production en moins avec des voisins qui vendent. En été, le nucléaire module déjà sous sa
  disponibilité ; France isolée, il en rattrape presque tout aux heures où il était en réserve.
- **La pointe d'été reste sous celle d'hiver** : 81 GW dans l'été construit (97 GW avec clim × 2), contre 99 à 109 GW
  en hiver dans le TYNDP 2035. La demande du TYNDP fait déjà 62 à 66 GW en été, plus la recharge des VE à midi.
- **Ordre de grandeur** : le pire été coûte ≈ 0,6 Md€ ; passer tout le chauffage fossile aux PAC coûte 3 à 11 Md€ par
  an selon l'hiver (cas C). Avec ce parc et des voisins qui vendent, l'été extrême est un problème d'exports et de
  prix, pas d'approvisionnement, comme RTE l'a vu en 2026.

**4. Investir pour l'été ?** Gain net par an (coût évité moins coût annuel de l'investissement), sur l'été construit :

| investissement | voisins au prix moyen, référence | voisins au prix moyen, pire | France isolée, référence | France isolée, pire |
|---|---|---|---|---|
| batteries +5 GW (4 h) | −88 M€ | −89 M€ | | |
| batteries +10 GW (4 h) | −192 M€ | −193 M€ | −378 M€ | **+209 M€** |
| PV +20 GW | +59 M€ | +70 M€ | | |
| TAC à investir | | | 0 GW | **3,3 GW, +332 M€** |

- Avec des voisins qui vendent, **l'été chaud ne change pas la valeur des batteries** (même gain en référence et dans
  le pire) : elles ne se paient pas à 59 k€/MW/an, l'été 2026 ou non. Le PV se paie de peu dans les deux cas, par les
  exports de midi : ce n'est pas une réponse à l'été chaud, qui manque d'électricité le soir.
- Sans voisins, l'été extrême suffit à payer 10 GW de batteries (qui suppriment tout le délestage d'été) ou 3,3 GW de
  TAC (la TAC un peu plus, et elle remplace aussi des effacements et du fioul plus chers qu'elle). **Tout repose donc sur une question que le modèle ne tranche
  pas : les voisins pourront-ils vendre à la France quand ils ont chaud aussi ?**

## Limites

- **Les voisins n'ont pas chaud en même temps** : leur prix est celui d'années moyennes, d'où des imports faciles (5 à
  11 TWh de juin à août, quand la France n'a importé que 2 h à l'été 2026) et des prix qui restent bas. La France isolée
  est la borne opposée. Le prix élevé de 2026 (95 à 123 €/MWh en juillet et août) venait surtout du gaz (Ormuz), que le
  modèle ne voit pas : gaz et CO₂ y sont ceux du TYNDP 2035.
- **Le bridage** : une seule courbe pour tout le parc, sur une température nationale ; ni la réglementation centrale
  par centrale, ni les débits (Chooz dépend de la Meuse), ni les dérogations, ni les tours contre les circuits ouverts,
  ni les méduses. Calé sur un seul été (2026) ; la constante de temps du proxy change beaucoup la perte des années
  moyennes.
- **La climatisation** garde la forme horaire de la demande du TYNDP (maximum en milieu de journée, avec le soleil) :
  le décalage vers le soir que RTE a vu en 2026 n'y est pas, et il rendrait l'été plus dur. La régression est calée sur
  3 années météo qui ont peu d'heures très chaudes : au-delà, elle extrapole.
- **Ce qui ne bouge pas** : EDF qui déplace ses arrêts pour maintenance hors de l'été ; les stocks des lacs, dont la
  baisse d'été ne pèse pas sur l'hiver (budgets hebdomadaires) ; les lignes bridées par la chaleur ; le rendement du PV
  par forte chaleur (effet faible d'après RTE). Prévision parfaite de l'année, ni réserves ni aléas.
- **L'été construit** est WS045 réchauffé uniformément : sa forme (dates et durée des vagues de chaleur, vent, soleil)
  reste celle de WS045.

## Pistes de mini-projet

- **Les voisins ont chaud aussi** : donner à l'Europe la météo de l'été construit (modèle multi-nœuds du cas F, années
  2040 où DE, ES et IT ont 30 années météo) et refaire « ce qui couvre ».
- **La climatisation du soir** : décaler le profil horaire de la climatisation vers 18-23 h (forme de 2026) ; que
  deviennent la puissance qui manque et la valeur des batteries ?
- **Le nucléaire centrale par centrale** : une courbe par fleuve (Rhône, Garonne, Meuse, Moselle, Loire), des seuils
  réglementaires, et l'effet d'un décalage des arrêts pour maintenance hors de l'été.
- **2040** : les 30 années météo de 2040 et le parc du TYNDP 2040 (changer `annee` dans `../hypotheses.yaml`) ; cinq
  étés y valent 2003.
- **Investir pour l'été et pour l'hiver ensemble** : la TAC et les batteries qui paient l'été construit sont-elles les
  mêmes que celles qui manquent dans les hivers froids du cas C ?

## Sources

- RTE, [Premières analyses sur le fonctionnement du système électrique au cours de l'été 2026](https://assets.rte-france.com/analyse-et-donnees/2026-09/20260921%20-%20Premi%C3%A8res%20analyses%20%C3%A9t%C3%A9%202026.pdf), septembre 2026.
- Météo-France, [Bilan climatique de l'été 2026](https://meteofrance.com/presse/bilan-climatique-de-lete-2026-juin-juillet-aout).
- ADEME, *La climatisation de confort dans les bâtiments résidentiels et tertiaires*, 2021 (taux d'équipement).
- Pour aller plus loin (non relu ici) : Cour des comptes, [L'adaptation au changement climatique du parc des réacteurs nucléaires](https://www.ccomptes.fr/fr/publications/ladaptation-au-changement-climatique-du-parc-des-reacteurs-nucleaires).
- Mohseni, Stefan et Erickson (1998), A nonlinear regression model for weekly stream temperatures, *Water Resources
  Research* 34(10), 2685-2692.
- Copernicus C3S, Pan-European Climate Database v4.2 (ERA5 et projections) ; ENTSO-E & ENTSOG, TYNDP 2026 Scenarios et
  TYNDP 2024 (coûts des batteries) — CC BY 4.0.
