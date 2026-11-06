# Cas A — Batteries : que rapporte l'arbitrage au n-ième GW ?

Une batterie achète l'électricité quand elle est bon marché et la revend quand elle est chère. Combien gagne-t-elle
par kW et par an en France, selon le futur des prix qu'on retient, et que reste-t-il au 10ᵉ ou au 20ᵉ GW, quand
toutes les batteries font la même chose ?

**Périmètre : l'énergie seule.** Arbitrage sur le prix horaire d'un jeu de prix, sans services système (FCR, aFRR),
sans mécanisme de capacité, sans tarif de réseau (TURPE) ni usure des cellules, en prévision parfaite. Un cas
d'école, pas une prévision. Repart du notebook batteries de tp-pommes (2025), qui portait sur l'Espagne et
dimensionnait le stockage d'un système entier ; ici, la France, face aux prix exogènes des quatre jeux publiés du
dépôt.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `arbitrage` (revenu par kW, une ou plusieurs séries par résolution), `optimal_fleet` (pommes choisit la taille de la flotte), `cout_annuel` |
| `grid.py` → `results.json` | les 30 résolutions de la page et du notebook |
| `figures.py` → `figures/` | `verdict_{fr,en}.png`, `nieme_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

Une zone, l'électricité achetée et vendue au prix horaire du jeu (`NetImport`), une batterie (`StorageTechnology`,
rendement aller-retour 0,91, durée 1, 2 ou 4 h). Le revenu par kW est lu dans la solution (injection nette × prix).

- **Preneur de prix** : la batterie ne déplace pas le prix ; le revenu par kW ne dépend pas de la taille de la flotte.
  Plusieurs séries tiennent dans une même résolution (une année d'exploitation pommes par série), et plusieurs
  durées aussi (des batteries preneuses de prix ne se gênent pas).
- **Le n-ième GW** : un crochet ajouté avant le solve (`pommes_cases.blocks.price_depth_hook`) donne au marché une
  profondeur finie : le prix baisse de `s` €/MWh par GW injecté (et monte d'autant au soutirage), en 10 paliers. Le
  programme reste linéaire et maximise le surplus : c'est une flotte concurrentielle, chaque kW payé au prix
  d'équilibre `p − s·x`. Le revenu par kW ne dépend alors que de `σ = s × taille` (vérifié par
  `tests/test_cases.py`) : quatre valeurs de σ donnent la courbe pour toutes les tailles et toutes les pentes.
  La pente `s` du marché français n'est **pas calibrée** : la page la laisse au lecteur, et la calibrer est la
  première piste de mini-projet.
- **Sans les heures au plafond** : les heures à 1 000 €/MWh ou plus (défaillance du modèle de prix) prennent le plus
  haut prix hors plafond de l'année, et la batterie est réoptimisée.

Contrôles (`python tests/test_cases.py`) : sur un prix à deux niveaux (0 €/MWh la nuit, 100 €/MWh le jour), le
revenu est exactement `365 × 0,2 × 0,91 = 66,4 €/kW/an` avec 365 cycles ; σ fixé, 2 GW et 10 GW gagnent la même
chose par kW.

## Le coût d'une batterie

Central : TYNDP 2024, millésime 2030 (192 €/kW + 171 €/kWh, 25 ans, 4 %, 650 €/MW/an), soit 23,9 / 34,8 /
56,7 €/kW/an pour 1 / 2 / 4 h. Variantes : prix observés en 2025 par BloombergNEF pour un système 4 h clés en
main (177 $/kWh en Europe, 73 $/kWh en Chine), appliqués à la décomposition du TYNDP (facteurs 0,72 et 0,30).
Sources et statuts : `hypotheses.yaml`.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python A_batteries/grid.py --rapide          # contrôle d'installation : séries centrales, 10 résolutions, ≈ 1 min
python A_batteries/grid.py                   # la grille : 30 résolutions, 20 min (MacBook Pro M3 Max)
python A_batteries/figures.py
python A_batteries/build_page.py             # → page.html, à ouvrir dans un navigateur
python A_batteries/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace A_batteries/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille pour tourner (le notebook
refait en direct quelques résolutions, ≈ 1 min en tout).

## Ce que dit le cas

Batterie de 2 h, preneuse de prix, prix français de 2030 ; revenu d'arbitrage en €/kW/an (`results.json`,
tableaux du notebook). Coût annuel : 34,8 €/kW/an (TYNDP, millésime 2030), 25,1 (prix Europe 2025).

| jeu de prix | séries 2030 | série centrale | dont heures au plafond | sans elles | étendue du jeu | séries ≥ 34,8 | séries ≥ 25,1 |
|---|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | 1 | 33,5 | 5,5 (2 h) | 28,7 | — | 0 | 1 |
| TYNDP 2026 NT+ | 3 | 25,7 | 0 | 25,7 | 25,7 – 32,7 | 0 | 3 |
| POMMES sur le TYNDP 2026 | 132 | 18,8 | 0 | 18,8 | 4,7 – 48,2 | 6 % | 25 % |
| fos-sur-mer | 6 | 54,8 | 20,9 (15 h) | 34,8 | 50,9 – 58,3 | 6 | 6 |

- **Le verdict dépend du jeu de prix.** Au coût TYNDP 2030, seule la série centrale de fos-sur-mer couvre le coût, et
  par ses 15 heures au plafond (38 % du revenu) : sans elles, elle est juste à l'équilibre. Au prix observé des
  systèmes européens en 2025, les deux jeux TYNDP passent (de justesse pour le TYNDP 2026), le jeu POMMES pour un
  quart de ses séries seulement. Dans le jeu POMMES, le prix du gaz et l'année météo font varier le revenu de 5 à
  48 €/kW/an.
- **En 2040**, les écarts se creusent : TYNDP 2026 NT+ 36,3 (33,0 sans ses 3 heures au plafond), TYNDP 2024 NT 44,7
  dont 15,2 gagnés en 42 heures au plafond, ses scénarios DE et GA 11 à 23 ; POMMES 16,6 ; fos-sur-mer 42,4 (25,1
  sans ses 24 heures au plafond).
- **Le n-ième GW.** Avec une pente de 1 €/MWh par GW déchargé, une flotte de 10 GW gagne ≈ 20 % de moins par kW qu'une
  batterie seule (TYNDP 2026 : 25,7 → 19,9 €/kW/an ; 9 % seulement pour fos-sur-mer, aux écarts plus larges). Au coût Europe 2025, le TYNDP 2024 rend rentable une
  flotte de 15 GW environ, le TYNDP 2026 moins de 1 GW, le jeu POMMES aucune. Contrôle : laissé libre de
  dimensionner, pommes construit 14,8 GW (la courbe en donne 15,1). La pente n'est pas calibrée : ces tailles en
  sont proportionnelles (inverse de `s`).
