# Cas d'étude — Fos-sur-Mer : l'hydrogène et son stockage

Une zone industrielle qui consomme de l'hydrogène (Fos-sur-Mer, 83,5 kt/an sans l'aciérie) peut le produire par
électrolyse au fil des prix horaires de l'électricité. Deux questions :

1. **Que vaut un stockage d'hydrogène** (la cavité saline de Manosque) pour cet électrolyseur, et comment cette
   valeur dépend-elle du coût d'investissement (CAPEX) de l'électrolyseur ?
2. **Que coûte de renoncer à l'hybridation**, c'est-à-dire de se passer du reformeur au gaz en secours ?

Périmètre : Fos sans l'aciérie (l'acier viendra dans un cas suivant). Les résultats de la modélisation pommes
viennent d'une étude PERSEE pour la DGEC, dont les chiffres sont publics ; les prix de l'électricité, de la thèse de
T. Knibiehly (PERSEE), publiés ici avec son accord.

## Ce qu'il y a ici

| fichier | rôle |
|---|---|
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut |
| `data/` | extraits gelés, empreintes SHA-256 dans `datapackage.json` : prix FR (11 années × gaz 15/30/65), résultats pommes agrégés de Fos sans aciérie |
| `extrait_donnees.py` | refait `data/` depuis l'étude DGEC (lecture seule ; Mac de Robin seulement) |
| `fos_case.py` | le modèle réduit en fonctions courtes ; appelle `regles_parametriques/regles/cavite.py` (pas de copie) |
| `grille.py` | grilles du modèle réduit → `results/grille_{stockage,hybride}.parquet` (HiGHS ≈ 2 h sur 13 cœurs ; `--solveur gurobi` ≈ 20 min) |
| `analyse.py` | tables agrégées et `results/chiffres.json` (les chiffres des posts) |
| `figures.py` | figures des posts, FR/EN → `figures/` |
| `build_page.py` + `page_modele.html` | la page « jouer » autonome → `page.html` |
| `notebook.ipynb` | le récit, exécuté avec ses sorties |

## Reproduire

```bash
export OMP_NUM_THREADS=1
python extrait_donnees.py          # une fois, sur le Mac de Robin (lit DGEC/ en lecture seule)
python grille.py stockage && python grille.py hybride
python analyse.py && python figures.py && python build_page.py
jupyter nbconvert --to notebook --execute --inplace notebook.ipynb
```

Dépendances : numpy, scipy (HiGHS), pandas, pyarrow, matplotlib, pyyaml, et le module `regles` de
`../../regles_parametriques` (chemin réglable par `REGLES_PARAMETRIQUES`). Aucune résolution pommes, rien d'écrit
dans `DGEC/` : le modèle réduit est un LP à un nœud de ≈ 50 000 variables (≈ 10 s sous HiGHS).

## Contrôle

Le modèle réduit redonne la modélisation pommes de Fos sans aciérie à 10⁻⁸ M€/an près sur les 462 jeux communs
(3 CAPEX × 7 obligations × avec/sans cavité × 11 années, gaz 30 : surcoût, taxe, émissions évitées), et le notebook
le revérifie (section 3). Les grilles ont été calculées sous HiGHS (1 950 points) puis Gurobi (le reste) : mêmes
optima à 10⁻⁶ près ; la colonne `solveur` le dit pour chaque point.

## Avant de publier le code

- **Prix** : accord de T. Knibiehly obtenu le 03/10/2026 pour publier `data/prix_fr_etage1.parquet` (crédit
  « Prix : T. Knibiehly (thèse, PERSEE) », porté par `datapackage.json`, les figures et la page).
- **`regles`** : dépôt public https://git.persee.minesparis.psl.eu/energy-alternatives/regles_parametriques, poussé
  le 03/10/2026 avec ses étiquettes. Les modules dont le cas se sert (`cavite`, `couts`, `finance`, `tri`, `domaine`)
  sont identiques à l'étiquette `regles-gelees-v2-2026-10-03` : c'est elle que le cas épingle. Vérifié le 03/10 : un
  clone anonyme de l'étiquette redonne 0,442 €/kg (2009, gaz 30, 1 350 €/kW_e), comme le notebook. Pour relancer le
  cas hors du Mac de Robin :
  `git clone --branch regles-gelees-v2-2026-10-03 https://git.persee.minesparis.psl.eu/energy-alternatives/regles_parametriques.git`
  puis `export REGLES_PARAMETRIQUES=<chemin du clone>`.
- `pommes-case-studies` n'est pas encore un dépôt git (session 1 de VISION.md).
