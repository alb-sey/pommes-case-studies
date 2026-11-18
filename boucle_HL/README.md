# Boucle H ↔ L — premier aller-retour entre les cas H et L

Point de départ des mini-projets sur les deux cas industrie de vague 2 (`H_industrie_co2/`, `L_industrie_flexible/`) :
un aller-retour H → L → H, pas une étude finie. Les groupes prolongent (plus d'itérations, d'autres jeux de prix,
d'autres configurations, un mélange réaliste de procédés, un retour au prix du ruban plutôt qu'au prix flexible…).

**Aller (H → L).** Pour chaque prix du CO₂ testé (0, 100, 200 €/t), la demande d'électricité de l'industrie française en
2035 est lue dans `H_industrie_co2/results.json` (séries `elec_<secteur>`, MWh). Le supplément ajouté à la France de
base du cas L est cette demande **moins celle de la variante à CO₂ nul** (17,4 TWh en 2035, jeu TYNDP 2026) : la demande
native du TYNDP 2026 NT+ 2035 de L contient déjà la consommation de base de l'industrie, et ses 8 GW d'électrolyseurs
(≈ 35 TWh sous 42 €/MWh) restent dans le modèle — on n'ajoute que l'écart, pour ne rien compter deux fois. Le supplément
est passé en GW moyens (TWh ÷ 8,76) à `L_industrie_flexible/model.py::france(config, gw)`, en ruban et en flexible
(électrolyse à demande annuelle, chaudière hybride gaz). **Retour (L → H)** : le prix payé par l'industrie dans L
(moyenne des trois années météo, configuration `electrolyse_annuelle`) est renvoyé à H comme `delta_elec` sur ses trois
tarifs annuels (`delta = prix_paye_ind − (tarif du jeu + réseau 6 €/MWh)`), et H refait son choix de procédés. Les deux
conventions sont dans `hypotheses.yaml` (statut « choix du cas »).

## Lancer

```bash
python boucle_HL/boucle.py            # 2 itérations, CO₂ 0/100/200, 3 configurations : ≈ 4 min, 20 résolutions → results.json
python boucle_HL/boucle.py --rapide   # 1 itération, CO₂ 100, rigide + électrolyse annuelle (contrôle, ≈ 1 min)
python tests/test_boucle_hl.py        # 6 tests, ≈ 30 s (une résolution de la France de 2035)
```

Calcul fait le 18/11/2026 sur un worktree au commit `ff52c97` (arbre propre), HiGHS, pommes 0.11.0 : 20 résolutions,
223 s. `results.json` (10 ko) est versionné : tables `aller` (H → L) et `retour` (L → H, itération 0 = la grille de H
sans retour), relues par les pages et les notebooks des deux cas.

## Ce que donne le premier aller-retour (résultats du 18/11/2026)

| CO₂ | itération | GW ajoutés à L | prix moyen L (€/MWh) | payé par l'industrie, ruban / élec. annuelle / hybride (€/MWh) | Δélec renvoyé à H (€/MWh) | élec de H, 2035 (TWh) | émissions H, 2035 (Mt) |
|---|---|---|---|---|---|---|---|
| 0 | 0 (réf.) | 0 | 49,7 | 49,7 / 49,7 / 49,7 | 0 | 17,4 | 36,5 |
| 100 | 0 (réf.) | 0 | 49,7 | — | 0 | 31,2 | 18,8 |
| 100 | 1 | 1,6 | 50,2 | 50,2 / 25,5 / 36,4 | −32,0 | 135,4 | 6,4 |
| 100 | 2 | 13,4 | 55,6 (ruban), 53,4 (flex) | 55,6 / 31,8 / 38,7 | −25,7 | 127,0 | 7,5 |
| 200 | 0 (réf.) | 0 | 49,7 | — | 0 | 49,7 | 0,0 |
| 200 | 1 | 3,7 | 50,9 | 50,9 / 26,5 / 36,8 | −31,0 | 134,7 | 0,0 |
| 200 | 2 | 13,3 | 55,5 (ruban), 53,4 (flex) | 55,5 / 31,8 / 38,7 | −25,7 | 132,9 | 0,0 |

**Oui, tout bouge, et la deuxième itération bouge encore.** Le prix payé par l'industrie *flexible* dans L (25 à 32
€/MWh : elle remplit les heures à 15,6 €/MWh du nucléaire et les heures bon marché des voisins) est bien en dessous du
tarif continu de H (51,5 + 6 = 57,5 €/MWh) : renvoyé à H, il fait passer la demande d'électricité de l'industrie de
31 à 135 TWh à CO₂ = 100 €/t (émissions 18,8 → 6,4 Mt, acier primaire à 92 % d'hydrogène contre 0 % dans la grille), et
de 50 à 135 TWh à 200 €/t. Cette demande repassée dans L (13,4 GW au lieu de 1,6) fait monter le prix moyen de 50,2 à
55,6 €/MWh en ruban (et 18 GWh de défaillance), ce qui rend le Δélec moins négatif (−32 → −25,7) : **la boucle se
freine elle-même** (élec de H 135 → 127 TWh, GW suivants 13,4 → 12,4), mais elle ne converge pas en deux itérations.
À CO₂ nul, l'effet est faible (17,4 → 18,3 TWh) : à 0 GW ajoutés, L renvoie le prix moyen de base (49,7), soit −7,8
€/MWh pour H.

**À dire avec ces chiffres** : le Δélec renvoyé est celui de la configuration *flexible* (borne haute de l'effet) ;
avec le ruban, qui paie le prix moyen, le Δ serait ≈ −7 €/MWh et l'effet bien plus faible. Le supplément est un écart
au CO₂ nul de H, pas un niveau recalé sur la demande native du TYNDP (qui contient ses propres ≈ 35 TWh d'électrolyse) :
les niveaux absolus de H et de L ne sont pas cohérents, seuls les écarts le sont. Le cas L compte l'énergie seule (ni
TURPE ni taxes), d'où le retrait des 6 €/MWh de réseau dans le Δ. Côté L, l'industrie flexible vide les heures sous
10 €/MWh (421 → 11 à 13 GW) et la chaudière hybride brûle du gaz (+5,6 Mt CO₂ français à 13 GW).

## Fichiers

| fichier | rôle |
|---|---|
| `hypotheses.yaml` | les paramètres et les deux conventions (aller, retour), avec source et statut |
| `boucle.py` → `results.json` | le aller-retour (tables `aller` / `retour`) ; `lire_resultats()` pour les pages des cas H et L |
| `../tests/test_boucle_hl.py` | 6 tests : conventions, lecture de H, conversion GW, Δ, un point L à plat analytique, results.json |
