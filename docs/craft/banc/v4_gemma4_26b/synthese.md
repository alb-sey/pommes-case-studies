# Banc %%craft « v4 » : gemma4:26b, 3 passage(s), 16 demandes

S'exécute : 94 % · sens juste : 90 % · défauts attrapés : — (sur 0 cas) · aucun nombre inventé : 96 % · temps médian par demande 24 s (essais compris), 1.2 essai(s) en moyenne

| demande | passage 1 | passage 2 | passage 3 |
|---|---|---|---|
| a1 rajoute-moi une centrale PV | ✓✓·✓ 28 s | ✓✓·✓ 23 s | ✓✓·✓ 21 s |
| a2 donne-moi une visualisation de la production PV simulée et des prix | ✓✓·✓ 16 s | ✓✓·✓ 21 s | ✓✓·✓ 19 s |
| a3 ajoute une batterie de 2 h dont pommes choisit la taille, et dis-moi la taille choisie | ✓✓·✓ 27 s | ✓✓·✓ 34 s | ✓✓·✓ 28 s |
| b1 ajoute un parc PV dont pommes choisit la taille et dis-moi combien de MW il construit | ✓✓·✓ 19 s | ✓✓·✓ 30 s | ✓✓·✓ 22 s |
| b2 ajoute une éolienne terrestre en plus | ✓✓·✓ 40 s (2 essais) | ✓✓·✓ 75 s (2 essais) | ✓✓·✓ 25 s |
| b3 quelle part de la demande de l'année est couverte par le PV ? | ✓✓·✓ 19 s | ✓✓·✓ 22 s | ✓✓·✓ 19 s |
| c1 trace la courbe des prix triés du plus cher au moins cher | ✓✓·✓ 25 s | ✓✓·✓ 20 s | ✓✓·✓ 17 s |
| c2 quelle énergie produit chaque centrale dans l'année, et combien la zone importe-t-elle ? | ✓✓·✓ 33 s | ✓✓·✓ 19 s | ✓✓·✓ 18 s |
| c3 que coûte le PV chaque année, annuité comprise ? | ✓✓·✓ 43 s | ✓✓·✓ 22 s | ✓✓·✓ 21 s |
| c4 pendant combien d'heures le prix dépasse-t-il 150 €/MWh ? | ✓✓·✓ 38 s | ✓✓·✓ 18 s | ✓✓·✓ 18 s |
| c5 montre le profil journalier moyen de la production du PV | ✓✓·✓ 6 s | ✓✓·✓ 4 s | ✓✓·✓ 4 s |
| d1 le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? | ✓✓·✓ 34 s | ✓✓·✓ 24 s | ✓✓·✓ 23 s |
| d2 permets à la zone de vendre son surplus au réseau | ✓✗·✗ 28 s ['aucun nombre inventé'] | ✗✗·✓ 66 s (3 essais) | ✓✗·✗ 25 s ['aucun nombre inventé'] |
| d3 remplace le délestage interdit par un délestage à 5 000 €/MWh | ✓✓·✓ 44 s (2 essais) | ✓✓·✓ 42 s (2 essais) | ✓✓·✓ 22 s |
| d4 force 3 MW de PV | ✓✓·✓ 26 s | ✓✓·✓ 22 s | ✓✓·✓ 29 s |
| d5 relance le même modèle avec les prix de 2040 du TYNDP 2026 | ✗✗·✓ 79 s (3 essais) | ✓✓·✓ 26 s | ✗✗·✓ 52 s (3 essais) |

Lecture d'une case : s'exécute / sens juste / défauts attrapés (· : rien à attraper) / aucun nombre inventé, puis le temps de la demande, essais compris.
