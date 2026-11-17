# Cas F — Que vaut une interconnexion France-Espagne ou France-Allemagne ?

Ajouter un gigawatt de ligne entre la France et un voisin : combien le système européen y gagne-t-il ? On peut le
calculer avec un modèle qui contient les deux pays, ou avec la France seule face au prix de son voisin. Les deux
réponses sont proches pour le premier gigawatt, puis s'écartent : **le prix exogène ne voit pas que la ligne fait bouger
le prix du voisin**. Le cas mesure quand cela compte.

**Périmètre.** La France et ses six voisins (Belgique, Suisse, Allemagne, Espagne, Italie du Nord, Grande-Bretagne) en
2035, parc du TYNDP 2026 NT+ fixé, dispatch horaire sous les trois années météo publiées (pondérées comme le TYNDP).
Modèle de transport entre zones (capacité par frontière et par sens, sans lois de Kirchhoff ni pertes) ; échanges avec
le reste de l'Europe imposés (ceux du TYNDP). Ni réseau intérieur, ni contraintes dynamiques des centrales, ni réserves ;
prévision parfaite. Un cas d'école, pas une prévision. Repart du notebook `Interconnections` de tp-pommes (2025 ; sa
ligne France-Espagne passait par erreur à 3,6 TW, `docs/S1_rapport.md`).

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `resoudre` (une résolution de l'un des quatre modèles, avec ou sans capacité ajoutée), `rentes_jeux` (la formule sur les prix publiés), `cout_annuel_mw` |
| `grid.py` → `results.json` | les 30 résolutions de la page et du notebook, et la formule sur 83 séries × 2 frontières (166 en tout) |
| `calage.py` → `calage.json` | le multi-nœuds face aux prix publiés du TYNDP 2026 NT+ (2030, 2035, 2040) |
| `figures.py` → `figures/` | `rentes_{fr,en}.png`, `gains_{fr,en}.png` |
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

**Le lien entre les trois.** Le coût d'exploitation optimal `V(C)` est convexe en la capacité `C` ; sa pente est la
rente par MW (la duale de la contrainte de capacité). Pour un ajout `ΔC`, le premier ordre `ΔC × rente par MW` majore
le gain exact ; pour un retrait, il minore la perte. Et, à prix de départ égaux, le gain vu de la France seule majore
celui du multi-nœuds : la France seule remplace le coût convexe du voisin par sa tangente.

## La brique `pommes_cases.europe` et ses données

`data/europe/` (5 Mo, TYNDP 2026 NT+, CC BY 4.0, `data/construire_europe.py`) : séries horaires, flux entre zones,
parc de sept zones, pour 2030, 2035 et 2040 (README du dossier). Dans une zone modélisée : nucléaire (disponibilité
hebdomadaire tirée de la production du TYNDP), centrales thermiques une par une (combustible, CO₂ et coût variable du
CommonData ; turbines à hydrogène à 60 €/MWh), PV et éolien (facteurs de charge du PECD 2026 au même WS), lacs (énergie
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

**Calage** (`calage.py`, année météo de plus grand poids) :

| année (WS) | zone | prix modèle / TYNDP (€/MWh) | corrélation horaire | heures < 10 €/MWh (modèle / TYNDP) |
|---|---|---|---|---|
| 2030 (WS003) | FR | 62,9 / 57,5 | 0,92 | 10 / 350 |
| 2030 (WS003) | DE | 67,1 / 56,8 | 0,91 | 775 / 1054 |
| 2030 (WS003) | ES | 74,8 / 65,6 | 0,91 | 398 / 801 |
| 2035 (WS037) | FR | 39,1 / 42,0 | 0,90 | 216 / 803 |
| 2035 (WS037) | DE | 47,6 / 42,0 | 0,86 | 1861 / 2041 |
| 2035 (WS037) | ES | 39,0 / 37,3 | 0,91 | 1557 / 3020 |
| 2040 (WS071) | FR | 41,8 / 65,3 | 0,72 | 399 / 1107 |
| 2040 (WS071) | DE | 51,1 / 130,0 | 0,46 | 1871 / 1994 |
| 2040 (WS071) | ES | 31,9 / 34,0 | 0,82 | 2251 / 3496 |

| année | frontière | rente par MW, modèle / TYNDP (k€/MW/an) | flux France → voisin, modèle / TYNDP (TWh) |
|---|---|---|---|
| 2030 | FR-ES | 145 / 143 | 15,7 / 10,2 |
| 2030 | FR-DE | 85 / 72 | 9,5 / 1,2 |
| 2035 | FR-ES | 126 / 145 | -7,0 / -8,0 |
| 2035 | FR-DE | 175 / 117 | 5,5 / 0,8 |
| 2040 | FR-ES | 162 / 352 | -21,5 / -17,5 |
| 2040 | FR-DE | 162 / 632 | 8,8 / 11,6 |

Les autres zones (BE, CH, IT, GB) : corrélation 0,87 à 0,94 en 2030, 0,80 à 0,91 en 2035 (`calage.json`, et la page).

Le multi-nœuds reproduit bien 2030, correctement 2035. En 2040, le TYNDP a des heures de rareté (ses turbines à
hydrogène gardent une marge) que ce modèle n'a pas : ses rentes de 2040 sont bien plus basses. Le cas tourne en 2035.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python F_interconnexion/grid.py --rapide    # contrôle d'installation : une année météo, +1 GW FR-ES, 6 résolutions, ≈ 2 min
python F_interconnexion/grid.py             # la grille : 30 résolutions, ≈ 25 min de calcul, 28 min en tout (MacBook Pro M3 Max)
python F_interconnexion/calage.py           # 3 résolutions, ≈ 2 min
python F_interconnexion/figures.py
python F_interconnexion/build_page.py       # → page.html, à ouvrir dans un navigateur
python F_interconnexion/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace F_interconnexion/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : la page et le notebook n'ont pas besoin de la grille. Temps mesurés (HiGHS 1.15.1,
pommes 0.11.0, 17/11/2026, MacBook Pro M3 Max) : sept zones, une année météo, 3,2 M variables, 25 s de résolution
(≈ 30 s en tout) ; trois années météo empilées, 9,6 M variables, 100 à 115 s ; la France seule, 1,7 M variables
(une année météo) à 5,2 M (trois), 3 à 11 s. Le point intérieur de HiGHS est dix fois plus lent ici (290 s pour une année
météo) : le simplexe par défaut reste. Un portable plus modeste ira 2 à 3 fois moins vite : une résolution à sept zones
et une année météo y prend ≈ 1 min, ce qui évite les semaines types.

## Ce que dit le cas

Valeurs de 2035, trois années météo pondérées ; gains en M€/an (baisse du coût d'exploitation), coût d'une ligne :
85 M€/an par GW (golfe de Gascogne annualisé).

**1. La formule, sur les prix publiés** (rente par MW, deux sens, k€/MW/an) :

| frontière, 2035 | TYNDP 2024 (6 séries) | TYNDP 2026 NT+ (3 WS) | POMMES / TYNDP 2026 (21 séries) |
|---|---|---|---|
| France-Espagne | 127 à 189 | 145 à 234 | 43 à 266 |
| France-Allemagne | 84 à 117 | 117 à 142 | 56 à 177 |

- La même ligne vaut du simple au quadruple selon le jeu de prix : le fil rouge des cas. La plupart des séries paient la
  ligne (85 k€/MW/an) ; en 2040, la rente monte à 230-630 k€/MW/an sous le TYNDP 2026 (heures de rareté).
- Dans le jeu POMMES, la rente suit le prix du gaz presque linéairement (FR-ES 2035 : 83, 115, 190 k€/MW/an pour un
  gaz à 15, 30 et 65 €/MWh) : c'est l'écart entre la France nucléaire et un voisin où le gaz fait le prix.

**2 et 3. Ajouter des gigawatts : trois modèles** (gain du système, M€/an ; entre parenthèses, gain / premier ordre) :

| | multi-nœuds (7 zones) | France seule, prix du multi-nœuds | France seule, prix du TYNDP | 3 zones |
|---|---|---|---|---|
| FR-ES −2,2 GW (sans le golfe de Gascogne) | −521 (1,29) | −410 (1,02) | −428 (1,03) | |
| FR-ES +1 GW | 164 (0,90) | 181 (0,99) | 186 (0,99) | |
| FR-ES +3 GW | 402 (0,73) | 535 (0,97) | 543 (0,96) | 461 (0,79) |
| FR-ES +6 GW | 626 (0,57) | 1 033 (0,94) | 1 041 (0,92) | |
| FR-DE −2,2 GW | −409 (1,12) | −373 (1,02) | −309 (1,04) | |
| FR-DE +1 GW | 156 (0,94) | 165 (0,99) | 132 (0,98) | |
| FR-DE +3 GW | 412 (0,83) | 483 (0,97) | 381 (0,94) | 445 (0,87) |
| FR-DE +6 GW | 683 (0,68) | 927 (0,93) | 718 (0,89) | |

- **Le premier gigawatt** : toutes les méthodes s'accordent à 15 % près (FR-DE aux prix publiés du TYNDP : 132 contre 156 M€/an), et le premier ordre (rente par MW × 1 GW, 183
  M€/an sur FR-ES) suffit. La France seule au prix du multi-nœuds retrouve exactement le prix français de départ (écart
  < 1e-6 €/MWh) : tout l'écart qui suit est l'**effet en retour**.
- **Les gigawatts suivants** : au prix de départ du multi-nœuds, le prix exogène les surestime de plus en plus (aux
  prix publiés du TYNDP, l'écart mêle l'effet en retour et le jeu de prix : FR-DE y est sous-estimé). Avec +6 GW sur FR-ES, le prix espagnol
  moyen passe de 52,0 à 45,0 €/MWh dans le multi-nœuds ; vu de la France seule, il ne bouge pas, et le gain est 1,65
  fois trop fort. Les trois derniers gigawatts rapportent 75 M€/an chacun dans le multi-nœuds, sous leur coût
  (85) ; la France seule leur en prête 166. Sur FR-DE l'effet est plus faible (l'Allemagne est plus profonde) : 90 M€/an
  par GW entre +3 et +6, contre 148 vu de la France seule.
- **Qui encaisse** : la rente perçue sur FR-ES passe de 914 à 618 M€/an avec +6 GW dans le multi-nœuds (les écarts se
  referment), mais monte à 1 740 M€/an vu de la France seule.
- **Le golfe de Gascogne** (2,2 GW, 188 M€/an d'annuité) : le retirer coûterait 521 M€/an au système en 2035 ; sa
  rente au premier ordre (402) n'en est qu'un plancher, comme le prévoit la convexité.
- **Trois zones** (FR, ES, DE modélisées ; les autres voisins à leur prix publié) : entre les deux, plus près du
  multi-nœuds pour l'Espagne (461 contre 402 et 535), qui n'a guère d'autre voisin.

**Quand le prix exogène suffit-il ?** Pour un petit ajout (≈ 20 % de la capacité), face à un voisin profond dont le
prix bouge peu ; et à condition que les prix exogènes soient cohérents avec la France modélisée (sinon l'écart vient du
jeu de prix, pas de la méthode : comparer « France seule, prix du TYNDP » et « prix du multi-nœuds »).

**Les voisins du jeu POMMES (étage 1)** n'ont que trois contextes de gaz (15, 30, 65 €/MWh) et le point TYNDP, contre
17 pour la France : la rente suit le gaz de façon régulière entre ces points, les autres contextes s'interpoleraient.
Le verdict du cas n'en dépend pas ; le dépôt garde les 3 contextes (17/11/2026).

## Limites

Modèle de transport : pas de flux de boucle ni de lois de Kirchhoff, pas de pertes. Flux vers le reste de l'Europe
imposés : le Portugal, les Pays-Bas, la Pologne… ne réagissent pas, ce qui rend l'Espagne et l'Allemagne un peu moins
profondes qu'en réalité (piste de mini-projet). Hydrogène sans réseau ni stockage, valorisé par une courbe lue dans le
TYNDP ; STEP à boucle ouverte sans apports naturels. Capacités d'échange : flux extrêmes des sorties du TYNDP, pas les
NTC déclarées. Coût de ligne : celui d'une liaison sous-marine en courant continu (golfe de Gascogne), appliqué aussi à
la frontière allemande, où une ligne terrestre coûterait moins. Prévision parfaite.
