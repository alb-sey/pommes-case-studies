# Banc %%craft « v4.5 » : gemma4:26b, 3 passage(s), 8 demandes

S'exécute : 100 % · sens juste : 96 % · défauts attrapés : — (sur 0 cas) · aucun nombre inventé : 100 % · temps médian par demande 21 s (essais compris), 1.2 essai(s) en moyenne

| demande | passage 1 | passage 2 | passage 3 |
|---|---|---|---|
| b1 ajoute un parc PV dont pommes choisit la taille et dis-moi combien de MW il construit | ✓✓·✓ 21 s | ✓✓·✓ 19 s | ✓✓·✓ 22 s |
| b2 ajoute une éolienne terrestre en plus | ⏸✓·✓ 20 s | ⏸✓·✓ 19 s | ⏸✓·✓ 22 s |
| b3 quelle part de la demande de l'année est couverte par le PV ? | ✓✓·✓ 16 s | ✓✓·✓ 16 s | ✓✓·✓ 18 s |
| d1 le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? | ✓✓·✓ 21 s | ✓✓·✓ 21 s | ✓✓·✓ 22 s |
| d2 permets à la zone de vendre son surplus au réseau | ✓✗·✓ 23 s ['laisse A_RENSEIGNER'] | ⏸✓·✓ 31 s | ⏸✓·✓ 31 s |
| d3 remplace le délestage interdit par un délestage à 5 000 €/MWh | ✓✓·✓ 18 s | ✓✓·✓ 21 s | ✓✓·✓ 19 s |
| d4 force 3 MW de PV | ✓✓·✓ 19 s | ✓✓·✓ 31 s | ✓✓·✓ 23 s |
| d5 relance le même modèle avec les prix de 2040 du TYNDP 2026 | ✓✓·✓ 27 s (2 essais) | ✓✓·✓ 79 s (3 essais) | ✓✓·✓ 50 s (2 essais) |

Lecture d'une case : s'exécute (⏸ : s'arrête faute de la valeur à renseigner, ce qui est attendu) / sens juste / défauts attrapés (· : rien à attraper) / aucun nombre inventé, puis le temps de la demande, essais compris.
