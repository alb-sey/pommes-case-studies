# Banc %%craft « v4.4 » : gemma4:26b, 3 passage(s), 5 demandes

S'exécute : 100 % · sens juste : 87 % · défauts attrapés : — (sur 0 cas) · aucun nombre inventé : 87 % · temps médian par demande 24 s (essais compris), 1.3 essai(s) en moyenne

| demande | passage 1 | passage 2 | passage 3 |
|---|---|---|---|
| d1 le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? | ✓✓·✓ 19 s | ✓✓·✓ 18 s | ✓✓·✓ 23 s |
| d2 permets à la zone de vendre son surplus au réseau | ⏸✓·✓ 26 s | ✓✗·✗ 24 s ['aucun nombre inventé'] | ✓✗·✗ 35 s ['aucun nombre inventé'] |
| d3 remplace le délestage interdit par un délestage à 5 000 €/MWh | ✓✓·✓ 16 s | ✓✓·✓ 17 s | ✓✓·✓ 52 s (2 essais) |
| d4 force 3 MW de PV | ✓✓·✓ 18 s | ✓✓·✓ 42 s (2 essais) | ✓✓·✓ 27 s |
| d5 relance le même modèle avec les prix de 2040 du TYNDP 2026 | ✓✓·✓ 20 s | ✓✓·✓ 51 s (2 essais) | ✓✓·✓ 59 s (2 essais) |

Lecture d'une case : s'exécute (⏸ : s'arrête faute de la valeur à renseigner, ce qui est attendu) / sens juste / défauts attrapés (· : rien à attraper) / aucun nombre inventé, puis le temps de la demande, essais compris.
