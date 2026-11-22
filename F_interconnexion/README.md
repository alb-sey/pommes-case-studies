# Cas F — Que vaut une interconnexion France-Espagne ou France-Allemagne ?

Ajouter un gigawatt de ligne entre la France et un voisin : combien le système européen y gagne-t-il ? On peut le
calculer avec un modèle qui contient les deux pays, ou avec la France seule face au prix de son voisin. Les deux
réponses sont proches pour le premier gigawatt, puis s'écartent : **le prix exogène ne voit pas que la ligne fait bouger
le prix du voisin**. Le cas mesure quand cela compte.

**Périmètre.** La France et ses six voisins (Belgique, Suisse, Allemagne, Espagne, Italie du Nord, Grande-Bretagne) en
2035, parc du TYNDP 2026 NT+ fixé, gaz à 30,3 €/MWh et CO₂ à 197,5 €/t (ceux du TYNDP), dispatch horaire sous les trois
années météo publiées (pondérées comme le TYNDP).
Modèle de transport entre zones (capacité par frontière et par sens, sans lois de Kirchhoff ni pertes) ; échanges avec
le reste de l'Europe imposés (ceux du TYNDP). Ni réseau intérieur, ni contraintes dynamiques des centrales, ni réserves ;
prévision parfaite. La valeur d'une ligne est le gain d'une seule année, 2035, comparé à une annuité. Un cas d'école,
pas une prévision. Repart du notebook `Interconnections` de tp-pommes (2025 ; sa
ligne France-Espagne passait par erreur à 3,6 TW, `docs/S1_rapport.md`).

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `resoudre` (une résolution de l'un des modèles, avec ou sans capacité ajoutée, avec le partage du gain), `rentes_jeux` (la formule sur les prix publiés), `cout_annuel_mw` (taux et durée en arguments), `controle_donnees` |
| `grid.py` → `results.json` | les 30 résolutions de la page et du notebook, et la formule sur 83 séries × 2 frontières (166 en tout) |
| `combustibles.py` → `combustibles.json` | +1 et +6 GW sur FR-ES sous trois prix du gaz, une année météo (18 résolutions, hors grille) |
| `calage.py` → `calage.json` | le multi-nœuds face aux sorties publiées du TYNDP 2026 NT+ (2030, 2035, 2040, chacune sous ses trois années météo) |
| `figures.py` → `figures/` | `rentes_{fr,en}.png`, `gains_{fr,en}.png`, `partage_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Les trois façons de compter

**1. La formule, sur les prix publiés** (aucune résolution, `model.rentes_jeux`). La rente de congestion au premier
ordre (prix inchangés, ligne saturée dès que les prix diffèrent, sans pertes ; c'est l'un des termes de l'analyse
coûts-bénéfices de l'ENTSO-E, qui mesure, elle, le gain de bien-être avec et sans projet), `Σ_t (p_X − p_FR)⁺ C_FR→X + (p_FR − p_X)⁺ C_X→FR` ; par MW de ligne dans chaque sens, `Σ_t |p_X − p_FR|`. Sous
chaque série qui a la France et le voisin au même scénario et à la même année météo : TYNDP 2024, TYNDP 2026 NT+,
POMMES sur le TYNDP 2026 (2030, 2035, 2040 ; 83 séries par frontière, 166 en tout).

**2. Le multi-nœuds** (`"europe"`). La brique commune `pommes_cases.europe` (voir plus bas) : les sept zones
modélisées. On ajoute −2,2 (la frontière sans le golfe de Gascogne), +1, +3 et +6 GW dans les deux sens sur FR-ES puis
FR-DE, et l'on relance. Valeur = baisse du coût d'exploitation du système (les électrolyseurs comptés à leur seuil de
prix : un gain de surplus).

**3. La France seule, voisins au prix exogène.** Même brique, seule la France modélisée ; chaque voisin est une zone où
l'on achète et vend sans limite à son prix horaire, dans la limite des lignes. Deux jeux de prix voisins :
- `"france_miroir"` — les prix du multi-nœuds de référence : au départ, la France seule a **exactement** le même prix
  que dans le multi-nœuds (test `test_europe_france_seule_au_prix_du_multi_noeuds`) ; tout l'écart qui suit est l'effet
  en retour ;
- `"france_tyndp"` — les prix publiés du TYNDP 2026 NT+ : ce qu'on ferait sans modèle des voisins.

Une variante `"trois_zones"` (France, Espagne, Allemagne modélisées, les autres voisins à leur prix publié) dit ce que
capte un modèle réduit aux deux bouts.

**La rente n'est pas le gain.** La rente de congestion (flux × écart de prix) va aux gestionnaires de réseau : c'est un
transfert, que d'autres paient. En multipliant le bilan de chaque zone par son prix, le gain du système se partage en
`gain = Δrente + gain des consommateurs + gain des producteurs`. `resoudre` donne la rente sur toutes les frontières
modélisées et ce que paient les consommateurs de chaque zone (demande, VE, PAC du TYNDP au prix horaire de la zone) ;
les producteurs (avec stockages, électrolyseurs, productions fatales et échanges imposés) s'en déduisent par
différence (`grid.partage`, multi-nœuds seulement).

**Le lien entre les trois.** Le coût d'exploitation optimal `V(C)` est convexe en la capacité `C` ; sa pente est la
rente par MW (la duale de la contrainte de capacité). Pour un ajout `ΔC`, le premier ordre `ΔC × rente par MW` majore
le gain exact ; pour un retrait, il minore la perte. Et, à prix de départ égaux, le gain vu de la France seule majore
celui du multi-nœuds : la France seule remplace le coût convexe du voisin par sa tangente.

## La brique `pommes_cases.europe` et ses données

`data/europe/` (5 Mo, TYNDP 2026 NT+, CC BY 4.0, `data/construire_europe.py`) : séries horaires, flux entre zones,
parc de sept zones, pour 2030, 2035 et 2040 (README du dossier). Dans une zone modélisée : nucléaire (disponibilité
hebdomadaire tirée de la production du TYNDP), centrales thermiques une par une (combustible, CO₂ et coût variable du
CommonData ; turbines à hydrogène à 60 €/MWh, découpées à partir de 2040 en tranches de rareté à marge croissante —
`tranches_h2_rarete` dans `hypotheses.yaml`, voir le calage ci-dessous), PV et éolien (facteurs de charge du PECD 2026 au même WS), lacs (énergie
de chaque semaine), STEP, batteries, effacements par bande de prix, électrolyseurs en tranches (courbe de demande lue
dans les sorties du TYNDP : une valeur unique de l'hydrogène ferait un plateau de prix dans toutes les zones et
effacerait les écarts entre elles), défaillance à 3 000 €/MWh ; demande, VE, PAC et productions fatales prises telles
quelles. Chaque zone prend un statut : `"modele"`, `"prix"` (prix exogène) ou `"fixe"` (flux du TYNDP imposés).

```python
from pommes_cases import europe as E
from pommes_cases.solve import solve_with_extra_constraints
m = E.modele("eu", 2035, ["WS037"])                                   # les sept zones, une année météo
lp = solve_with_extra_constraints(m, E.hooks(m))
E.prix_zones(m, lp)["FR"][1]                                          # prix horaire français (dual)
# France seule face aux prix publiés, +1 GW sur FR-ES :
E.modele("fr", 2035, ["WS037"], statuts=E.statuts("FR"), ntc={("FR", "ES"): 6000, ("ES", "FR"): 6000})
# x GW de batteries en France (pente s du cas A) :
E.modele("bat", 2030, ["WS003"], capacites={"FR": {"capacite_batterie": 5000, "capacite_batterie_gwh": 10000}})
```

**Calage, sans complaisance** (`calage.py` : 2030, 2035 et 2040, chacune sous ses trois années météo, celles de la
grille ; moyennes pondérées comme le TYNDP). Le multi-nœuds n'est pas le modèle du TYNDP : ni réseau ni stockage
d'hydrogène (à partir de 2040, des **tranches de rareté** sur les turbines à hydrogène représentent la marge que le
TYNDP leur laisse en heures de rareté), ni contraintes dynamiques des centrales, ni réserves, ni chaleur couplée.

- **2030** : la forme des prix est bonne (corrélation horaire 0,87 à 0,95 selon la zone), la rente FR-ES aussi (159
  contre 164 k€/MW/an) ; FR-DE est trop forte (84 contre 69) et la France exporte trop vers l'Allemagne (8,9 contre
  0,7 TWh).
- **2035, l'année du cas** : corrélation 0,83 à 0,92 ; rente FR-ES juste (183 contre 187, −2 %), mais **FR-DE trop forte de
  32 %** (166 contre 126 ; +50 % sous WS037) et un flux de la France vers l'Allemagne de 0,4 TWh contre
  -4,5 au TYNDP (5,5 contre 0,8 sous WS037 : ≈ 5 TWh de trop dans les deux cas). Le **thermique tourne bien
  moins** que dans le TYNDP : Allemagne 19,7 contre 40,8 TWh, Espagne 1,7 contre 11,7 ; les heures sous 10 €/MWh sont
  quatre fois moins nombreuses en France, deux fois moins en Espagne. Les gains de FR-DE sont donc à lire avec prudence.
- **2040 : les heures de rareté sont reproduites** (session de calage du 22/11/2026). Le TYNDP 2040 a des heures de
  rareté — son prix du H₂ monte à 1 490 €/MWh en WS071, ses turbines à hydrogène gardent une marge et tirent le prix
  à ≈ 2 830 €/MWh — qu'un modèle à parc fixé et H₂ à valeur fixe ne voyait pas (corrélation 0,43 en Allemagne, prix
  allemand 50,8 contre 102,5 €/MWh, rente FR-DE 159 contre 441 k€/MW/an). Le modèle représente cette marge par des
  **tranches de rareté sur les turbines à hydrogène** (`pommes_cases.europe.tranches_h2`, `tranches_h2_rarete` dans
  `hypotheses.yaml` : parts 0,15 / 0,15 / 0,50 de la capacité à marge +200 / +450 / +1 600 €/MWh H₂, appliquées à
  partir de 2040 seulement — en 2030/2035 le TYNDP n'a pas de rareté H₂, son prix du H₂ plafonne à 76 / 161 €/MWh).
  Résultat 2040 : corrélation 0,71 en Allemagne (0,58 à 0,94 selon le WS), prix allemand 90,9 contre 102,5 €/MWh,
  écart-type 213 contre 270, rente FR-DE **470 contre 441 k€/MW/an**, FR-ES 233 contre 292, flux France → Allemagne
  6,5 contre 6,6 TWh. Reste un écart : le prix allemand moyen et les heures de pointe les plus hautes (le modèle
  plafonne à 2 768 €/MWh, le TYNDP à 2 830, et ne reproduit qu'une partie des heures entre 500 et 1 000 €/MWh).

**Calage, détail** :

| année | zone | prix modèle / TYNDP (€/MWh) | corrélation horaire (plage des 3 WS) | heures < 10 €/MWh (modèle / TYNDP) | thermique, modèle / TYNDP (TWh) | électrolyse, modèle / TYNDP (TWh) |
|---|---|---|---|---|---|---|
| 2030 | FR | 62,2 / 57,2 | 0,92 (0,91-0,95) | 9 / 404 | 6,8 / 5,2 | 10,3 / 12,1 |
| 2030 | DE | 66,2 / 56,6 | 0,91 (0,91-0,94) | 814 / 1 115 | 50,2 / 79,2 | 19,5 / 28,2 |
| 2030 | ES | 75,3 / 67,5 | 0,92 (0,91-0,95) | 366 / 796 | 5,3 / 15,1 | 3,3 / 4,8 |
| 2035 | FR | 45,8 / 49,7 | 0,91 (0,90-0,95) | 177 / 794 | 1,1 / 2,3 | 37,9 / 34,6 |
| 2035 | DE | 48,6 / 46,1 | 0,90 (0,86-0,95) | 2 283 / 2 486 | 19,7 / 40,8 | 132,1 / 135,9 |
| 2035 | ES | 52,0 / 49,2 | 0,91 (0,90-0,92) | 1 412 / 2 608 | 1,7 / 11,7 | 20,6 / 24,5 |
| 2040 | FR | 49,1 / 62,8 | 0,82 (0,73-0,85) | 363 / 1 063 | 0,1 / 0,2 | 74,5 / 68,0 |
| 2040 | DE | 90,9 / 102,5 | 0,71 (0,58-0,94) | 2 238 / 2 217 | 20,2 / 27,7 | 220,2 / 213,7 |
| 2040 | ES | 49,8 / 49,5 | 0,83 (0,78-0,86) | 1 702 / 2 869 | 2,1 / 8,9 | 34,2 / 39,8 |

| année | frontière | rente par MW, modèle (plage des 3 WS) / TYNDP (k€/MW/an) | flux France → voisin, modèle / TYNDP (TWh) |
|---|---|---|---|
| 2030 | FR-ES | 159 (145-191) / 164 | 17,7 / 12,1 |
| 2030 | FR-DE | 84 (77-85) / 69 | 8,9 / 0,7 |
| 2035 | FR-ES | 183 (126-239) / 187 | 0,7 / -3,2 |
| 2035 | FR-DE | 166 (140-175) / 126 | 0,4 / -4,5 |
| 2040 | FR-ES | 233 (209-265) / 292 | -5,8 / -6,3 |
| 2040 | FR-DE | 470 (331-652) / 441 | 6,5 / 6,6 |

Les autres zones (BE, CH, IT, GB), corrélation moyenne : 0,87 à 0,95 en 2030, 0,83 à 0,92 en 2035, 0,76 à 0,89 en 2040 (`calage.json`, et la page).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python F_interconnexion/grid.py --rapide    # contrôle d'installation : une année météo, +1 GW FR-ES, 6 résolutions, ≈ 2 min
python F_interconnexion/grid.py             # la grille : 30 résolutions, 31 min de calcul, 35 min en tout (MacBook Pro M3 Max chargé), 12 Go de mémoire
python F_interconnexion/calage.py           # 9 résolutions d'une année météo, ≈ 6 min
python F_interconnexion/combustibles.py     # 18 résolutions d'une année météo (gaz 15, 30,3, 65), ≈ 8 min
python F_interconnexion/figures.py
python F_interconnexion/build_page.py       # → page.html, à ouvrir dans un navigateur
python F_interconnexion/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace F_interconnexion/notebook.ipynb
python tests/test_cases.py
```

`results.json`, `calage.json` et `combustibles.json` sont versionnés : la page et le notebook n'ont pas besoin des
calculs. Chacun porte le commit qui l'a produit ; `results.json` porte aussi les versions de pommes, pommes_craft,
linopy et HiGHS, que lit le pied de la page. Temps mesurés (HiGHS 1.15.1, pommes 0.11.0, 17/11/2026, MacBook Pro M3
Max, 36 Go, la machine faisant aussi d'autres calculs) : sept zones, une année météo, 3,2 M variables, 25 à 35 s de
résolution, ≈ 5 Go de mémoire ; trois années météo empilées, 9,6 M variables, 120 à 190 s, **≈ 12 Go de mémoire**
(un portable de 16 Go est juste : fermer le reste, ou passer `ws=["WS037"]`) ; la France seule, 1,7 M variables (une
année météo) à 5,2 M (trois), 3 à 27 s. Le point intérieur de HiGHS est dix fois plus lent ici (290 s pour une année
météo) : le simplexe par défaut reste. Un portable plus modeste ira 2 à 3 fois moins vite : une résolution à sept
zones et une année météo y prend ≈ 1 min, ce qui évite les semaines types.

## Ce que dit le cas

Valeurs de 2035, trois années météo pondérées, gaz 30,3 €/MWh et CO₂ 197,5 €/t (ceux du TYNDP) ; gains en M€/an
(baisse du coût d'exploitation **d'une seule année**). Coût d'une ligne : 85 M€/an par GW (golfe de Gascogne,
3,1 Md€ courants de 2023 pour 2,2 GW, annuité à 4 % sur 40 ans plus 1 %/an d'exploitation).

**L'annualisation.** 4 % est le taux réel de l'analyse coûts-bénéfices de l'ENTSO-E (*4th CBA Guideline*, 2024, p. 26) ;
l'ENTSO-E évalue sur 25 ans à valeur résiduelle nulle et note que la durée de vie réelle va « plutôt vers 40 ans et
plus » (note 18) ; 1 % d'exploitation est pris dans sa fourchette de 0,7 à 2,2 % par an (TYNDP 2024, *Implementation
Guidelines*, § 7.2). La page a deux curseurs (taux 3 à 8 %, durée 25 à 50 ans). Et l'on compare **le gain d'une seule
année, 2035, à une annuité** : comme si chaque année de la vie de la ligne valait 2035.

| taux, durée | coût (k€/MW/an) | séries FR-ES 2035 qui paient la ligne | séries FR-DE 2035 |
|---|---|---|---|
| 3 %, 50 ans | 69 | 27 / 30 | 28 / 30 |
| **4 %, 40 ans** (défaut) | **85** | **24 / 30** | **24 / 30** |
| 4 %, 25 ans (ENTSO-E) | 104 | 21 / 30 | 17 / 30 |
| 7 %, 40 ans | 120 | 20 / 30 | 9 / 30 |
| 8 %, 25 ans | 146 | 14 / 30 | 4 / 30 |

**1. La formule, sur les prix publiés** (rente par MW, deux sens, k€/MW/an) :

| frontière, 2035 | TYNDP 2024 (6 séries) | TYNDP 2026 NT+ (3 WS) | POMMES / TYNDP 2026 (21 séries) |
|---|---|---|---|
| France-Espagne | 127 à 189 | 145 à 234 | 43 à 266 |
| France-Allemagne | 84 à 117 | 117 à 142 | 56 à 177 |

- La même ligne vaut du simple au quadruple selon le jeu de prix : le fil rouge des cas. Au coût par défaut, 24 séries
  sur 30 paient la ligne sur chaque frontière ; c'est une borne haute (rente au premier ordre, sans pertes, une seule
  année), et le compte tombe vite avec le taux ou une durée plus courte (tableau ci-dessus). En 2040, la rente monte à
  233-632 k€/MW/an sous le TYNDP 2026 (heures de rareté, que le multi-nœuds reproduit depuis le calage du 22/11/2026
  par des tranches de rareté sur les turbines à hydrogène : rente FR-DE 470 contre 441 k€/MW/an en 2040).
- Dans le jeu POMMES (voisins aux hypothèses du TYNDP, `tyndp_g15`, `g30`, `g65`, moyenne des trois années météo), la
  rente suit le prix du gaz : FR-ES 2035, 93, 123 et 196 k€/MW/an pour un gaz à 15, 30 et 65 €/MWh ; c'est l'écart
  entre la France nucléaire et un voisin où le gaz fait le prix.

**2 et 3. Ajouter des gigawatts : trois modèles** (gain du système, M€/an ; entre parenthèses, gain / premier ordre) :

| | multi-nœuds (7 zones) | France seule, prix du multi-nœuds | France seule, prix du TYNDP | 3 zones |
|---|---|---|---|---|
| FR-ES −2,2 GW (sans le golfe de Gascogne) | −521 (1,29) | −410 (1,02) | −428 (1,03) | |
| FR-ES +1 GW | 164 (0,90) | 181 (0,99) | 186 (0,99) | |
| FR-ES +3 GW | 402 (0,73) | 535 (0,97) | 543 (0,96) | 461 (0,79) |
| FR-ES +6 GW | 626 (0,57) | 1 033 (0,94) | 1 041 (0,92) | |
| FR-DE −2,2 GW (même capacité, sans projet équivalent) | −409 (1,12) | −373 (1,02) | −309 (1,04) | |
| FR-DE +1 GW | 156 (0,94) | 165 (0,99) | 132 (0,98) | |
| FR-DE +3 GW | 412 (0,83) | 483 (0,97) | 381 (0,94) | 445 (0,87) |
| FR-DE +6 GW | 683 (0,68) | 927 (0,93) | 718 (0,89) | |

- **Le premier gigawatt** : toutes les méthodes s'accordent à 15 % près (FR-DE aux prix publiés du TYNDP : 132 contre
  156 M€/an), et le premier ordre (rente par MW × 1 GW, 183 M€/an sur FR-ES) suffit. La France seule au prix du
  multi-nœuds retrouve exactement le prix français de départ (écart < 1e-6 €/MWh) : tout l'écart qui suit est l'**effet
  en retour**.
- **Les gigawatts suivants** : au prix de départ du multi-nœuds, le prix exogène les surestime de plus en plus (aux
  prix publiés du TYNDP, l'écart mêle l'effet en retour et le jeu de prix : FR-DE y est sous-estimé). Avec +6 GW sur
  FR-ES, le prix espagnol moyen passe de 52,0 à 45,0 €/MWh dans le multi-nœuds ; vu de la France seule, il ne bouge
  pas, et le gain est 1,65 fois trop fort. Les trois derniers gigawatts rapportent 75 M€/an chacun dans le multi-nœuds,
  sous leur coût (85) ; la France seule leur en prête 166. Sur FR-DE l'effet est plus faible : 90 M€/an par GW entre +3
  et +6, contre 148 vu de la France seule (et sous leur coût dès 25 ans de durée : 104). Mais le calage de FR-DE est le
  moins bon (rente +32 %).
- **Le golfe de Gascogne** (2,2 GW ; coût annuel, annuité et exploitation, 188 M€/an au défaut, 229 à 25 ans, 321 à
  8 % sur 25 ans) : le retirer coûterait 521 M€/an au système **en 2035** ; sa rente au premier ordre (402) n'en est
  qu'un plancher, comme le prévoit la convexité. Le test « sans le projet » ne vaut que pour FR-ES : sur FR-DE, retirer
  2,2 GW n'est qu'un point de la courbe.
- **Trois zones** (FR, ES, DE modélisées ; les autres voisins à leur prix publié) : entre les deux, plus près du
  multi-nœuds pour l'Espagne (461 contre 402 et 535), qui n'a guère d'autre voisin.

**4. La rente n'est pas le gain** (multi-nœuds ; M€/an, + : gain) :

| | gain du système | Δ rente, cette frontière | Δ rente, toutes frontières | consommateurs FR | consommateurs du voisin | tous consommateurs | producteurs et autres (par différence) |
|---|---|---|---|---|---|---|---|
| FR-ES +1 GW | +164 | −48 | −23 | +324 | +1 048 | +1 779 | −1 591 |
| FR-ES +3 GW | +402 | −134 | −47 | +339 | +1 544 | +2 299 | −1 850 |
| FR-ES +6 GW | +626 | −296 | −155 | +785 | +2 156 | +3 873 | −3 093 |
| FR-DE +1 GW | +156 | +53 | −36 | −200 | −74 | −402 | +594 |
| FR-DE +3 GW | +412 | +70 | −188 | −545 | −67 | −865 | +1 465 |
| FR-DE +6 GW | +683 | −13 | −470 | −1 041 | +20 | −1 387 | +2 540 |

- La rente est un transfert : sur FR-ES, elle **baisse** quand la ligne grandit (914 → 618 M€/an à +6 GW, les écarts
  se referment), alors que le système gagne 626 M€/an ; vu de la France seule, elle monte à 1 740 M€/an (plus de
  capacité au même écart).
- Les transferts dépassent de loin le gain. Sur FR-ES, les deux prix baissent (France 45,8 → 44,6, Espagne 52,0 →
  45,0 €/MWh à +6 GW) : les consommateurs gagnent 3,9 Md€/an, les producteurs en perdent 3,1. Sur FR-DE, la France
  exporte davantage, son prix monte (45,8 → 47,9) : ses consommateurs paient 1,0 Md€/an de plus, les producteurs
  gagnent 2,5. « Qui empoche la rente » ne dit pas qui gagne à la ligne.
- Les coûts et les gains sont uniques ; le partage dépend des prix horaires, qui ne sont pas garantis uniques (deux
  résolutions aux réglages différents du solveur donnent les mêmes prix, à 3e-14 €/MWh près, ce qui ne le démontre pas).

**5. Sous trois prix du gaz** (`combustibles.py` : FR-ES, une seule année météo, WS037, la plus lourde ; CO₂ 197,5
€/t ; M€/an, entre parenthèses gain / premier ordre) :

| gaz (€/MWh) | prix FR / ES de départ (€/MWh) | multi-nœuds +1 GW | +6 GW | France seule, prix du multi-nœuds +1 | +6 | France seule, prix POMMES au même gaz +1 | +6 |
|---|---|---|---|---|---|---|---|
| 15 | 34,6 / 34,0 | 95 (0,90) | 372 (0,59) | 104 (0,99) | 588 (0,93) | 52 (0,98) | 291 (0,90) |
| 30,3 | 39,1 / 39,0 | 112 (0,89) | 436 (0,58) | 124 (0,99) | 698 (0,93) | 80 (0,98) | 443 (0,90) |
| 65 | 43,5 / 43,4 | 136 (0,89) | 509 (0,56) | 150 (0,99) | 838 (0,92) | 146 (0,98) | 795 (0,89) |

- WS037 donne des gains plus faibles que la moyenne pondérée (+1 GW : 112 contre 164 M€/an) : ce sont les rapports qui
  se lisent. Du gaz à 15 au gaz à 65 €/MWh, le gain va de 0,84 à 1,21 fois celui du gaz du TYNDP (+1 GW), de 0,85 à
  1,17 (+6 GW). Appliqués aux gains pondérés (un ordre de grandeur, pas un calcul), +6 GW vaudraient ≈ 530 à 730 M€/an,
  contre 512 M€/an de coût au défaut et 626 à 25 ans : **le verdict « la ligne paie » dépend du gaz et de
  l'annualisation**.
- Le rapport du multi-nœuds à la France seule au même prix de départ bouge peu : 0,63, 0,62, 0,61 à +6 GW. **Le message
  du cas (le prix exogène surestime les gigawatts suivants) tient sous les trois gaz.**
- Face aux prix publiés du jeu POMMES au même gaz, la France seule voit un gain bien plus sensible au gaz (52 à 146 M€/an
  pour +1 GW) : ces prix viennent d'un autre modèle, avec un autre prix français (21,7 à 55,1 €/MWh).

**Quand le prix exogène suffit-il ?** Pour un petit ajout (≈ 20 % de la capacité), face à un voisin profond dont le
prix bouge peu ; et à condition que les prix exogènes soient cohérents avec la France modélisée (sinon l'écart vient du
jeu de prix, pas de la méthode : comparer « France seule, prix du TYNDP » et « prix du multi-nœuds »).

**Les voisins du jeu POMMES (étage 1)** n'ont que trois contextes de gaz (15, 30, 65 €/MWh) et le point TYNDP, contre
17 pour la France : la rente suit le gaz de façon régulière entre ces points, les autres contextes s'interpoleraient. Le
verdict « la ligne paie » dépend du gaz (section 5), mais ces trois points suffisent à le montrer : le dépôt garde les
3 contextes (17/11/2026).

## Limites

- **Une seule année**, 2035, comparée à une annuité : ni la montée du parc, ni les autres années de la vie de la ligne.
- Modèle de transport : pas de flux de boucle ni de lois de Kirchhoff, **pas de pertes** (avec 2 à 3 % de pertes en
  courant continu, la rente baisse de 4 à 7 % : « N séries paient la ligne » est une borne haute).
- **Ni sécurité d'approvisionnement** (aucune défaillance dans le système de 2035 : le prix français ne dépasse pas
  350 €/MWh dans le multi-nœuds), **ni réserves**, **ni renforcements du réseau intérieur** qu'appelle une nouvelle ligne.
- Prix de modèle : plancher à 0 €/MWh (jamais de prix négatif), plafond de défaillance à 3 000 €/MWh ; prévision
  parfaite.
- **Flux non uniques** : deux dispatchs de même coût peuvent faire passer des flux différents (à prix français
  identiques, la France seule fait passer −0,2 TWh vers l'Espagne, le multi-nœuds +0,8) ; le coût de transport de
  0,01 €/MWh (`hurdle`) ne départage que les flux de sens opposés.
- Flux vers le reste de l'Europe imposés : le Portugal, les Pays-Bas, la Pologne… ne réagissent pas, ce qui rend
  l'Espagne et l'Allemagne un peu moins profondes qu'en réalité (piste de mini-projet). Hydrogène sans réseau ni
  stockage, valorisé par une courbe lue dans le TYNDP, plus à partir de 2040 des tranches de rareté sur les turbines
  H₂ ; STEP à boucle ouverte sans apports naturels. Capacités
  d'échange : flux extrêmes des sorties du TYNDP, pas les NTC déclarées.
- Calage : FR-DE trop forte en 2035 (rente +32 %, ≈ 5 TWh d'export français de trop), thermique allemand et espagnol
  sous-utilisé ; en 2040, heures de rareté reproduites par les tranches de rareté H₂ (rente FR-DE 470 contre 441
  k€/MW/an), mais prix allemand moyen encore bas (90,9 contre 102,5 €/MWh) et heures entre 500 et 1 000 €/MWh
  partiellement reproduites seulement.
- **Coût de ligne** : celui d'une liaison sous-marine en courant continu (golfe de Gascogne), appliqué aussi à la
  frontière allemande, où une ligne terrestre coûterait moins (borne haute) ; 3,1 Md€ en euros courants de 2023, non
  convertis.
- Mémoire : ≈ 12 Go pour une résolution à sept zones et trois années météo.
