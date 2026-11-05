# Archive 2025 : les notebooks de tp-pommes, remis en marche

Copie des neuf notebooks de [tp-pommes](https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/tp-pommes)
(Y. Abdelouadoud et l'équipe POMMES, édition 2025 du cours), adaptés juste assez pour tourner avec
l'environnement épinglé du dépôt (`requirements.txt` : pommes 0.9.0, pommes_craft 0.5.1, polars 2, pandas 3).
Ils servent de point de départ aux cas du dépôt ; ils n'en sont pas. L'original reste intact dans tp-pommes.

Chaque modification est marquée dans le code par un commentaire `# S1 (2026)`. Le détail (ce qui casse, ce qui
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
  `legacy_tp2025/executed/`. Ces deux dossiers ne sont pas versionnés.
- `H2_production_location` demande un jeton [renewables.ninja](https://www.renewables.ninja/) dans la variable
  `NINJA_TOKEN`.
