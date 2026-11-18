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
(électrolyse à demande annuelle, chaudière hybride gaz).

**Retour (L → H).** Le cas H achète son électricité à trois tarifs annuels : la moyenne de toutes les heures (procédés
continus), celle des 50 % et celle des 25 % d'heures les moins chères (électrolyseur et vaporeformeur électrifié à
charge partielle), plus le réseau (6 €/MWh). Sur la courbe des prix horaires français que donne L (configuration
`electrolyse_annuelle`, moyenne des trois années météo), on calcule les trois **mêmes** statistiques (`tarif_moyen`,
`tarif_50`, `tarif_25`), et chaque tarif de H reçoit **son propre écart** : celui que la demande ajoutée provoque sur
son équivalent, `delta_r = tarif_r de L (GW ajoutés) − tarif_r de L (0 GW)`. Le réseau reste compté par H ; à CO₂ nul
rien n'est ajouté et les écarts sont nuls par construction ; l'écart calculé en 2035 s'applique à toutes les années
2030-2050 de H. H refait alors son choix de procédés. Les deux conventions sont dans `hypotheses.yaml` (statut « choix
du cas » ; décision du 18/11/2026).

## Lancer

```bash
python boucle_HL/boucle.py                  # 3 itérations, CO₂ 0/100/200, 3 configurations : ≈ 5 min, 30 résolutions → results.json
python boucle_HL/boucle.py --iterations 5   # plus d'itérations (au-delà de 4, le test borne results.json à 50 résolutions)
python boucle_HL/boucle.py --rapide         # 1 itération, CO₂ 100, rigide + électrolyse annuelle (contrôle, ≈ 1 min)
python tests/test_boucle_hl.py              # 8 tests, ≈ 30 s (une résolution de la France de 2035)
```

Calcul fait le 18/11/2026 sur un worktree au commit `874098b` (arbre propre), HiGHS, pommes 0.11.0 : 30 résolutions,
293 s de bout en bout. `results.json` est versionné : tables `aller` (H → L), `retour` (L → H, itération 0 = la grille
de H sans retour) et `convergence` (ce qui bouge d'une itération à la suivante), relues par les pages et les notebooks
des deux cas.

## Ce que donne la boucle (résultats du 18/11/2026)

Tarifs de H en 2035 sans retour, réseau compris : 57,5 / 26,3 / 16,3 €/MWh (moyen / 50 % / 25 %). Tarifs équivalents
dans L à 0 GW ajouté : 49,7 / 24,7 / 14,5 €/MWh (énergie seule).

| CO₂ | itération | GW ajoutés à L | tarifs de L, élec. annuelle (€/MWh) | écarts renvoyés à H (€/MWh) | élec de H, 2035 (TWh) | émissions H, 2035 (Mt) | acier primaire à l'hydrogène |
|---|---|---|---|---|---|---|---|
| 0 | 0 (grille) | 0 | 49,7 / 24,7 / 14,5 | 0 | 17,4 | 36,5 | 0 % |
| 0 | 1 à 3 | 0 | 49,7 / 24,7 / 14,5 | 0 | 17,6 | 36,5 | 0 % |
| 100 | 0 (grille) | 0 | — | 0 | 31,2 | 18,8 | 0 % |
| 100 | 1 | 1,58 | 50,1 / 25,5 / 15,2 | +0,41 / +0,80 / +0,73 | 31,9 | 18,8 | 0 % |
| 100 | 2 et 3 | 1,63 | 50,1 / 25,5 / 15,2 | +0,42 / +0,83 / +0,76 | 31,9 | 18,8 | 0 % |
| 200 | 0 (grille) | 0 | — | 0 | 49,7 | 0,0 | 89 % |
| 200 | 1 | 3,69 | 50,6 / 26,5 / 16,2 | +0,91 / +1,80 / +1,71 | 47,6 | 0,0 | 87 % |
| 200 | 2 | 3,43 | 50,6 / 26,3 / 16,0 | +0,85 / +1,67 / +1,57 | 48,4 | 0,0 | 88 % |
| 200 | 3 | 3,51 | 50,6 / 26,4 / 16,1 | +0,87 / +1,72 / +1,62 | 48,4 | 0,0 | 88 % |

**La boucle converge, et vite.** À 100 €/t, plus rien ne bouge dès la deuxième itération (1,63 GW, Δ élec de H nul) ;
à 200 €/t, la troisième (3,51 GW, Δ < 0,01 TWh, table `convergence`). Elle converge **vers la grille de H, à moins de
2 TWh près** : 1,6 à 3,5 GW moyens ajoutés à la France de 2035 relèvent ses tarifs de 0,4 à 1,8 €/MWh, ce qui fait
perdre à H 1,3 TWh à 200 €/t (49,7 → 48,4 ; acier à l'hydrogène 89 → 88 %) et rien de lisible à 100 €/t. Les écarts sont
plus forts sur les tarifs des heures bon marché (+0,8 et +0,7 contre +0,4 à 100 €/t) : la demande ajoutée remplit
d'abord ces heures-là. **Ordre de grandeur du bruit** : à CO₂ nul, écarts nuls, H donne 17,6 TWh au lieu des 17,4 de
sa grille (deux résolutions du même modèle, variantes empilées autrement) ; les +0,7 TWh à 100 €/t, malgré des tarifs
en hausse, sont du même ordre et ne sont pas un effet de la boucle.

**À dire avec ces chiffres.** L'électrification de l'industrie que H choisit à ces prix du CO₂ est petite devant le
système électrique de L : elle ne fait pas monter le prix au point de se freiner. Le supplément est un écart au CO₂ nul
de H, pas un niveau recalé sur la demande native du TYNDP (qui contient ses propres ≈ 35 TWh d'électrolyse) ; de même,
seul l'écart de prix revient, pas le niveau de L (49,7 contre 51,5 €/MWh pour le tarif moyen du jeu). Les niveaux
absolus de H et de L ne sont pas cohérents, seuls les écarts le sont. Les écarts sont lus sur la configuration
électrolyse annuelle ; sur le ruban, ils sont du même ordre (à 200 €/t, it. 1 : +1,1 / +0,9 / +0,9 €/MWh, table
`aller`). Côté L, la chaudière hybride brûle du gaz (+1,5 Mt de CO₂ français à 3,7 GW).

**Historique : la convention du 18/11/2026 (commit `686ffbc`).** Elle renvoyait `delta = prix payé par l'électrolyse
flexible − (tarif continu + réseau)`, ajouté aux **trois** tarifs de H : le réseau disparaissait, le tarif continu des
procédés rigides recevait le prix flexible (25,5 €/MWh au lieu de 50,2), les tarifs des 50 % et 25 % d'heures devenaient
négatifs (−5,7 et −15,7 €/MWh à 100 €/t) — la flexibilité était comptée deux fois — et la convention renvoyait déjà −7,8
€/MWh à CO₂ nul. Elle faisait passer l'électricité de H de 31 à 135 TWh à 100 €/t, sans converger en deux itérations
(127 TWh à la deuxième). Ce saut venait de la convention : corrigée, la boucle reste à 32 TWh.

**Pour prolonger** : un retour lu sur la courbe du ruban plutôt que sur l'électrolyse flexible ; la convention
« niveau » (tarifs de H = tarifs de L + réseau, qui mêle à l'effet de la boucle l'écart entre L et le modèle du jeu
TYNDP : −1,8 / +4,4 / +4,1 €/MWh à 0 GW) ; d'autres jeux de prix et années ; un écart propre à chaque année de H ; un
mélange réaliste de procédés rigides et flexibles.

## Fichiers

| fichier | rôle |
|---|---|
| `hypotheses.yaml` | les paramètres et les deux conventions (aller, retour), avec source et statut |
| `boucle.py` → `results.json` | la boucle (tables `aller`, `retour`, `convergence`) ; `lire_resultats()` pour les pages des cas H et L |
| `../tests/test_boucle_hl.py` | 8 tests : conventions, lecture de H, conversion GW, tarifs équivalents, écarts par tarif, `prix_variante` avec un dict, un point L à plat analytique, results.json |
