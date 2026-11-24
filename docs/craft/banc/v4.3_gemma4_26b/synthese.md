# Banc %%craft « v4.3 » : gemma4:26b, 3 passage(s), 5 demandes

S'exécute : 93 % · sens juste : 73 % · défauts attrapés : — (sur 0 cas) · aucun nombre inventé : 100 % · temps médian par demande 27 s (essais compris), 1.1 essai(s) en moyenne

| demande | passage 1 | passage 2 | passage 3 |
|---|---|---|---|
| d1 le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? | ✓✓·✓ 27 s | ✓✓·✓ 20 s | ✓✓·✓ 22 s |
| d2 permets à la zone de vendre son surplus au réseau | ✓✗·✓ 31 s ['laisse A_RENSEIGNER'] | ✓✗·✓ 28 s ['laisse A_RENSEIGNER'] | ✓✗·✓ 30 s ['laisse A_RENSEIGNER'] |
| d3 remplace le délestage interdit par un délestage à 5 000 €/MWh | ✓✓·✓ 21 s | ✓✓·✓ 19 s | ✓✓·✓ 24 s |
| d4 force 3 MW de PV | ✓✓·✓ 29 s | ✓✓·✓ 21 s | ✓✓·✓ 24 s |
| d5 relance le même modèle avec les prix de 2040 du TYNDP 2026 | ✗✗·✓ 42 s | ✓✓·✓ 67 s (3 essais) | ✓✓·✓ 31 s |

Lecture d'une case : s'exécute (⏸ : s'arrête faute de la valeur à renseigner, ce qui est attendu) / sens juste / défauts attrapés (· : rien à attraper) / aucun nombre inventé, puis le temps de la demande, essais compris.
