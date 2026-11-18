# `data/industrie/` — pommes-industry, extrait France

Le jeu de données d'entrée de [pommes-industry](https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/pommes-industry)
(industrie lourde, pas annuel 2015-2050), réduit à la France, pour le cas H (`H_industrie_co2/`). Un jeu d'entrée
pommes « à fichiers » : `config.yaml` + un CSV par table, lus par `pommes.io.build_input_dataset`.

- **Source** : commit et branche dans `datapackage.json` (`source`) ; sources fichier par fichier dans
  `data/SOURCES.md` du dépôt source, au même commit.
- **Licence** : CC BY 4.0. Attribution : « pommes-industry, M. Berchiche, Q. Raillard--Cazanove, O. Pechak, R. Girard,
  MINES Paris – PSL (PERSEE), 2026 », d'après Q. Raillard--Cazanove, A. Rogeau, R. Girard, *Applied Energy* 382 (2025)
  125206, doi:10.1016/j.apenergy.2024.125206. Les attributions des tiers (JRC-IDEES, ENSPRESO, Eurostat, AIE…) sont
  dans `SOURCES.md` du dépôt source.
- **Intégrité** : l'empreinte SHA-256 de chaque fichier est dans `datapackage.json` ; `H_industrie_co2/model.py`
  refuse un fichier qui ne lui correspond pas.

## Ce que l'extrait change

Construit par `python data/construire_industrie.py --source ../pommes-industry` (dépôt source propre) :

1. `config.yaml` : zone `FR` seule ; module de transport (échanges de kérosène et de biomasse entre pays) coupé ;
   prix du CO₂ indexé par zone (`carbon.csv` : `area;year_op;tax`) pour que le cas empile plusieurs prix dans une
   résolution ; `carbon_goal` (vide) retiré.
2. Lignes `FR` seules dans les CSV qui ont une colonne `area` ; ni fichiers de transport, ni les deux tables de
   documentation que `config.yaml` ne lit pas (`biomass_availability.csv`, `electricity_tariffs_etage1.csv`).
3. **Une valeur changée** : les plafonds d'import d'hydrogène de la France (`import_yearly.csv`, 73 à 705 kt/an de 2031
   à 2050) sont mis à **zéro** ; ils viennent des entrées d'une campagne d'étude non publiée, et le cas n'en reprend
   aucun chiffre.

Le cas change ensuite, variante par variante et dans une copie, les prix de l'électricité et du gaz, le prix du CO₂,
l'aviation et les investissements imposés (`H_industrie_co2/model.py`, fonction `_geste`) : l'extrait n'est jamais
modifié.

## Ce qu'il faut savoir avant de s'en servir

Le jeu a des valeurs non sourcées (modes des technologies combinées, CAPEX de l'électrolyseur, plusieurs prix
d'import : voir `SOURCES.md`) et des choix qui pèsent sur les résultats : déchets municipaux sans plafond à ≈ 1,8 €/t
et facteur d'émission négatif (la chaleur du four à clinker), 51 kg d'hydrogène par tonne d'acier pour la réduction
directe, demande de ciments par type fixée (la baisse du taux de clinker est écrite dans la demande).
