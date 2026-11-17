# Archive 2025 : les notebooks de tp-pommes, remis en marche

Copie des neuf notebooks de [tp-pommes](https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/tp-pommes)
(Y. Abdelouadoud et l'équipe POMMES, édition 2025 du cours), adaptés juste assez pour tourner avec
l'environnement épinglé du dépôt (`requirements.txt` : pommes 0.11.0, pommes_craft 0.6.0, polars 2, pandas 3 ; remis
en marche en pommes 0.9.0 le 05/11/2026, rejoués en 0.11.0 le 17/11/2026 avec les mêmes sorties).
Ils servent de point de départ aux cas du dépôt ; ils n'en sont pas. L'original reste intact dans tp-pommes.

Chaque modification est marquée dans le code par un commentaire `# S1 (2026)` (et `# montée 0.11 (2026)` pour les trois
lignes qui taisent les avertissements de linopy 0.10). Le détail (ce qui casse, ce qui
est corrigé, les temps, les erreurs de fond laissées en place) est dans [`../docs/S1_rapport.md`](../docs/S1_rapport.md).

## Exécuter

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python legacy_tp2025/run_notebooks.py                       # les 9 notebooks, ≈ 35 min sur un portable récent
python legacy_tp2025/run_notebooks.py thermosensitive_load  # un seul
```

- Les données que supplyforge et demandforge téléchargent (≈ 43 Mo) sont rangées dans `legacy_tp2025/data/`
  (variables `SUPPLYFORGE_DATA`, `DEMANDFORGE_DATA`) ; au second passage, les notebooks qui n'utilisent qu'elles
  tournent sans réseau.
- Les notebooks exécutés, le journal HiGHS de chaque noyau et le relevé des temps (`runs.json`) vont dans
  `legacy_tp2025/executed/`. Ces deux dossiers ne sont pas versionnés. Depuis pommes_craft 0.6.0, `run()` envoie le
  journal HiGHS dans un fichier : le script ajoute en tête de chaque notebook exécuté une cellule qui le remet sur la
  sortie du noyau (le notebook source ne change pas).
- `H2_production_location` ne demande plus de jeton renewables.ninja depuis le socle météo du 11/11/2026 (ERA5 de
  `data/meteo/`).
