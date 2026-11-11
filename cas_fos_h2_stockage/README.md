# Cas Fos-sur-Mer : l'hydrogène et son stockage — refait dans le cas D

Ce dossier tenait un premier cas (octobre 2026) : que vaut un stockage d'hydrogène en cavité saline pour un
électrolyseur d'un hub industriel comme Fos-sur-Mer, et que coûte de se passer du reformeur au gaz en appoint ?

Ses deux questions sont reprises, sur les jeux de prix publiés du dépôt (`data/prix/`) et avec des hypothèses
publiques et sourcées, dans le cas **[`D_electrolyseur/`](../D_electrolyseur/)** :

| question du cas Fos | dans le cas D |
|---|---|
| que vaut la cavité saline, selon le coût de l'électrolyseur ? | configurations `electrolyseur` et `electrolyseur_cavite`, au coût de l'électrolyseur du TYNDP 2024 (2030 et 2040) et à son coût bas (millésime 2050) |
| que coûte de renoncer à l'hybridation ? | configurations `hybride` (électrolyseur et reformeur gardé en appoint) contre `electrolyseur` et `electrolyseur_cavite` |
| et avec une obligation d'hydrogène renouvelable ? | règle RFNBO à 100 % et à 42 %, en corrélation mensuelle et horaire |

Le site du cas D est un archétype (100 MW d'hydrogène en ruban) : le modèle étant linéaire, le coût par kilogramme ne
dépend pas de la taille du site. Les fichiers de la première version restent dans l'historique git du dépôt.
