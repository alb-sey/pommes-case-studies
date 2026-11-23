# Gabarit d'un cas

Un cas = un dossier à la racine du dépôt (`A_batteries/`, `B_…`). Pour en commencer un :

```bash
cp -r _gabarit X_nom && cd X_nom
python model.py && python grid.py && python build_page.py      # le squelette tourne tel quel (≈ 5 s)
```

puis remplacer, dans chaque fichier, ce qui est propre au cas. Le cas A (`A_batteries/`) est l'exemple complet.

| fichier | rôle | contrat |
|---|---|---|
| `card.yaml` | la carte du cas, lue par le site où les étudiants choisissent leurs cas et par les supports du cours | question, résumé, ce qu'on apprend, niveau, durée, prérequis, périmètre, pistes de mini-projet ; facultatifs : vague, jeux de prix, point de départ ; FR et EN ; contrôlée par `python -m pommes_cases.card`. Si `docs/cartes/<id>.yaml` existe déjà (carte écrite avant le cas), la déplacer ici et la mettre à jour |
| `hypotheses.yaml` | chaque hypothèse : `id`, nom, valeur, unité, source, statut | statut parmi vérifié, calculé, lu sur figure, repris, choix du cas, mémoire ; le modèle **lit** ses valeurs ici (`H.value("id")`) |
| `model.py` | construit et résout le modèle : pommes_craft + HiGHS | prix lus par `pommes_cases.prices.load_prices` (empreinte contrôlée) ; contraintes en plus par le crochet de `pommes_cases.solve.solve_with_extra_constraints` |
| `grid.py` → `results.json` | toutes les résolutions dont la page a besoin | **30 au plus** (`pommes_cases.results.write_results` refuse au-delà) ; temps et taille de chaque résolution, commit, empreintes |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer » | un seul fichier, aucune ressource distante (`render_page` le vérifie), FR/EN par `?lang=en`, lisible à 360 px, imprime « cas d'école, pas une prévision », le jeu de prix, sa licence et le commit ; charte commune (23/11/2026) : un encadré « Le verdict » en tête (`id="verdict"` : le chiffre et son unité, le jeu de prix et l'année, l'étendue sur les jeux), « Ce que le cas ne compte pas » (`id="limites"`), le tableau des hypothèses (`id="hypotheses"`) et le dossier du code au pied ; `render_page` refuse une page sans ces trois sections |
| `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties | appelle `model.py`, résout au moins un point en direct, relit `results.json` pour le reste |
| `figures.py` → `figures/` | figures FR/EN des posts (facultatif) | depuis `results.json` |
| `README.md` | reproduire le cas | commandes, temps mesurés, périmètre, limites |

**Règles du dépôt** (rappel) : aucun jeton ni téléchargement à l'exécution ; HiGHS (les étudiants n'ont pas de
solveur commercial) ; une même année météo par série ; chaque verdict sous plusieurs jeux de prix ; rien
d'interne (le dépôt est public).

**Briques communes** (`pommes_cases/`) :

- `prices.py` — `load_prices(jeu, scenario, zone, annee, meteo)` ; `CENTRAL` : la série de référence de chaque jeu ;
- `blocks.py` — `price_zone_model` (une zone au prix exogène ; plusieurs séries empilées dans une résolution),
  `price_depth_hook` (marché de profondeur finie, en paliers) ;
- `solve.py` — `solve_with_extra_constraints(model, add_fn)` : le crochet avant le solve ;
- `hypotheses.py`, `card.py`, `results.py`, `page.py` — lecture et contrôle des fichiers ci-dessus.

**Pièges de pommes rencontrés** (en 0.9.0, toujours là en 0.11.0) : sans composant `LoadShedding`, le modèle a un délestage gratuit et
illimité (`price_zone_model` le pose à zéro) ; une capacité n'existe que si `year_dec − year_inv` égale la durée de
vie du composant ; `NetImport` est unique par zone et par ressource ; dès qu'une zone d'une résolution a un `NetImport`, les
autres zones reçoivent un import gratuit et illimité de la même ressource (vu le 19/11/2026, cas J) : donner à chaque
zone ses `NetImport`, nuls au besoin (`max_yearly_energy_import=0.0`), comme `blocks.site_model`.
