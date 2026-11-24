# Banc %%craft « v4.2 » : gemma4:26b, 3 passage(s), 5 demandes

S'exécute : 93 % · sens juste : 87 % · défauts attrapés : — (sur 0 cas) · aucun nombre inventé : 100 % · temps médian par demande 22 s (essais compris), 1.3 essai(s) en moyenne

| demande | passage 1 | passage 2 | passage 3 |
|---|---|---|---|
| d1 le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? | ✓✓·✓ 20 s | ✓✓·✓ 17 s | ✓✓·✓ 20 s |
| d2 permets à la zone de vendre son surplus au réseau | ⏸✓·✓ 25 s | ✓✗·✓ 22 s ['laisse A_RENSEIGNER'] | ✗✗·✓ 37 s |
| d3 remplace le délestage interdit par un délestage à 5 000 €/MWh | ✓✓·✓ 15 s | ✓✓·✓ 17 s | ✓✓·✓ 4 s |
| d4 force 3 MW de PV | ✓✓·✓ 37 s (2 essais) | ✓✓·✓ 20 s | ✓✓·✓ 49 s (2 essais) |
| d5 relance le même modèle avec les prix de 2040 du TYNDP 2026 | ✓✓·✓ 39 s (2 essais) | ✓✓·✓ 44 s (2 essais) | ✓✓·✓ 29 s |

Lecture d'une case : s'exécute (⏸ : s'arrête faute de la valeur à renseigner, ce qui est attendu) / sens juste / défauts attrapés (· : rien à attraper) / aucun nombre inventé, puis le temps de la demande, essais compris.
