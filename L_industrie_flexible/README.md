# Cas L — Quand l'industrie électrifiée module sa consommation, que deviennent les prix, et que vaut le n-ième GW flexible ?

*Cas de vague 2 : un point de départ qui tourne, pas un cas fini. Les groupes construisent la suite pendant la semaine.*

Les cas D, E et K regardent **une usine** face à un prix qu'elle ne fait pas bouger. Ici, on ajoute **des gigawatts**
d'industrie électrifiée à la France de 2035 et le modèle refait l'**équilibre offre-demande** heure par heure :
l'industrie flexible remplit-elle les heures bon marché, fait-elle monter le prix, et combien vaut pour le système
chaque GW flexible de plus ? C'est le cas « avec équilibre offre-demande » des cas industrie (K et H n'en ont pas).

Périmètre : la France de 2035 à parc fixé (TYNDP 2026 NT+), voisins résumés par un prix horaire et une pente,
2 à 12 GW moyens d'industrie en plus ; coût de l'énergie seul (ni TURPE ni taxes) ; équipements de la flexibilité
imposés et chiffrés à part ; émissions françaises seulement ; prévision parfaite de l'année. **Un cas d'école, pas une
prévision.**

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | les blocs flexibles (`ajouter_industrie`), la France de 2035 (`france`), le preneur de prix (`preneur_de_prix`), le coût de la flexibilité (`cout_flexibilite`) |
| `grid.py` → `results.json` | la grille : 29 résolutions |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », FR/EN (`?lang=en`), hors ligne |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté |

## Le modèle

**Le système.** `pommes_cases.systeme_fr.france_model`, comme les cas B et C : nucléaire (disponibilité hebdomadaire du
TYNDP), gaz, fioul, PV, éolien, lacs, STEP, effacements, les 8 GW d'électrolyseurs du TYNDP (qui achètent sous
60 × 0,70 = 42 €/MWh), délestage à 3 000 €/MWh ; demande native des trois années météo publiées plus la recharge des VE
du TYNDP ; échanges en paliers autour du prix horaire des six voisins (pente calée 0,25 €/MWh par GW). Les trois années
météo sont empilées dans une résolution. La brique a gagné un point d'accroche, `ajouts=` (et `ressources=`), qui pose
des composants en plus dans la zone France.

**L'industrie ajoutée** : `gw` GW moyens (le ruban équivalent : 17,5 TWh par 2 GW), dans cinq configurations de même
service (même hydrogène ou même vapeur sur l'année) :

| configuration | ce que c'est |
|---|---|
| `rigide` | un ruban (électrolyse ou chaudière : la même demande d'électricité), ajouté à la demande |
| `electrolyse_reservoir` | électrolyseur 2 × le ruban, réservoir sous pression de 24 h de demande (pertes et compression du TYNDP), hydrogène livré en ruban |
| `electrolyse_annuelle` | le même électrolyseur, demande d'hydrogène seulement annuelle (`crochet_annuel` : Σ consommation = énergie du ruban) : la borne haute, un réseau ou une cavité font le tampon |
| `chaudiere_hybride` | chaudière électrique du ruban et chaudière à gaz (gaz 30,3 €/MWh, CO₂ 197,5 €/t du TYNDP 2026 : ≈ 76 €/MWh de vapeur) |
| `chaudiere_stockage` | chaudière électrique 2 × le ruban, stockage de chaleur de 12 h de demande (rendement 86 %) |

Chaque ressource ajoutée (`h2_industrie`, `vapeur`) a son `NetImport` borné à zéro et un délestage interdit (piège de
pommes : sans eux, elle s'importerait ou se délesterait gratuitement). Les capacités sont imposées, sans coût dans
l'objectif.

**La valeur de la flexibilité** = coût du système avec le ruban − coût avec la configuration (objectif complet, primes
d'échange comprises), même année météo, même taille, même pente ; en € par MWh du ruban et en € par kW électrique
installé et par an. **Le coût de la flexibilité** (`cout_flexibilite`) : annuités à 8 % et coûts fixes de ce que la
configuration ajoute au ruban — la moitié surdimensionnée de l'électrolyseur (TYNDP 2024, 2 737 €/kW_H2 en 2035) ou
de la chaudière (DEA), le réservoir, le stockage de chaleur (PEPS5), la chaudière à gaz (DEA) ; pour la demande
annuelle, une cavité saline à la taille du tampon que la solution demande. **Le premier MW** : les mêmes blocs, 1 GW
moyen, preneurs du prix que le modèle calcule à 0 GW (`preneur_de_prix`).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python L_industrie_flexible/model.py                # un point : ruban et électrolyse + réservoir à 8 GW, ≈ 25 s
python L_industrie_flexible/grid.py --rapide        # contrôle d'installation : 4 résolutions, ≈ 45 s
python L_industrie_flexible/grid.py                 # la grille : 29 résolutions, ≈ 5 min
python L_industrie_flexible/build_page.py           # → page.html, à ouvrir dans un navigateur
python L_industrie_flexible/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace L_industrie_flexible/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille (le notebook refait en direct une
résolution, ≈ 11 s). Temps mesurés (MacBook Pro M3 Max, pommes 0.11.0 / pommes_craft 0.6.0, HiGHS, 18/11/2026) : une
résolution de la France (trois années météo) = 1,1 à 1,2 M variables, 0,6 à 0,7 M contraintes, 6 à 9 s de résolution ;
la grille, 296 s.

## Ce que dit le point de départ

Moyenne des trois années météo, pente calée (`results.json`) :

| | 0 GW | 12 GW ruban | 12 GW flexibles |
|---|---|---|---|
| prix moyen (€/MWh) | 49,7 | 54,6 | 52,1 (hybride) à 53,2 (stockage) |
| heures sous 10 €/MWh | 421 | 156 | 20 à 22 (156 pour l'hybride) |
| défaillance (GWh) | 0 | 13 | 0 |
| émissions françaises (Mt CO₂) | 0,53 | 0,67 | 0,53 à 0,60 ; 5,55 pour l'hybride |

**Les prix.** Le prix moyen monte avec l'industrie, moins si elle est flexible ; les heures sous 10 €/MWh (celles où
les voisins sont bon marché et la France exporte) fondent. Mais ≈ 1 000 heures par an restent au **coût du nucléaire,
15,6 €/MWh** : le nucléaire y module sous sa disponibilité, et l'industrie flexible remplit ces heures en le faisant
produire (+13 TWh à 12 GW contre le ruban) et en important aux heures bon marché des voisins. Rien n'est écrêté dans
cette France de 2035.

**Le n-ième GW** (€ par MWh du ruban) :

| configuration | 1er MW | 2 GW | 4 GW | 8 GW | 12 GW | marginale 8→12 GW | coût de la flexibilité |
|---|---|---|---|---|---|---|---|
| électrolyse + réservoir 24 h | 13,2 | 13,0 | 12,8 | 12,7 | 12,5 | 12,2 | 22,7 |
| électrolyse, demande annuelle | 25,0 | 24,8 | 24,6 | 24,4 | 24,2 | 23,9 | 22,2 |
| chaudière hybride (gaz) | 5,6 | 5,6 | 5,7 | 6,0 | 6,4 | 7,2 | 1,2 |
| chaudière + stockage 12 h | 9,3 | 9,1 | 8,9 | 8,8 | 8,8 | 8,7 | 11,7 (6,2 au coût bas SINTEF) |

La valeur **baisse à peine** avec la taille : le GW marginal entre 8 et 12 GW vaut 93 à 95 % du premier MW (la moyenne
sur les 12 GW, 95 à 97 %) (l'hybride monte même : le ruban
rend les heures chères plus chères, et fait délester à 8 et 12 GW). Elle tient à l'écart entre le plateau du nucléaire
(et les heures bon marché des voisins) et les heures de gaz des voisins, deux bouts que l'industrie ajoutée n'épuise
pas, dans un modèle où **les voisins ne réagissent pas** et où **le nucléaire module sans contrainte ni coût**. Avec une
pente quatre fois plus forte (1 €/MWh par GW), la France est plus seule : 157 heures sous 10 €/MWh au départ, 7 avec
8 GW flexibles, et la valeur à 8 GW perd 3 à 6 % (l’hybride gagne un peu). Pour comparaison, le pilotage des VE dans le même système (cas B,
contre le profil du TYNDP) vaut 16,7 → 14,6 €/MWh de 23 à 96 TWh. Sous les prix publiés, le premier MW vaut de 10 à
30 €/MWh pour le réservoir selon le jeu : le jeu de prix compte bien plus que la taille.

**Se paie-t-elle ?** La demande annuelle d'hydrogène paie à peu près son électrolyseur surdimensionné et sa cavité
(il faut ≈ 1,1 TWh d'hydrogène de tampon par GW moyen) ; le réservoir de 24 h ne paie pas le surdimensionnement
(≈ 1 630 €/kW) ; la chaudière hybride se paie largement, en brûlant du gaz (≈ 0,4 Mt CO₂ de plus par GW moyen) ; le
stockage de chaleur ne se paie pas au coût PEPS5, se paierait au coût bas SINTEF. L'économie sur la facture de
l'industrie est proche de la valeur pour le système : l'industrie capte ce qu'elle apporte.

## Limites

- Parc français fixé : l'industrie ajoutée ne fait rien construire ; à long terme le parc s'adapterait.
- Les voisins sont un prix horaire et une pente : ils ne réagissent pas ; émissions de la France seule.
- Le nucléaire module sans minimum technique, sans rampe ni coût : c'est lui qui tient la valeur du n-ième GW.
- Prévision parfaite ; prix entre 0 et 3 000 €/MWh ; ni réseau intérieur, ni réserves, ni rampes des procédés.
- Le gaz et le CO₂ de la chaudière hybride sont un coût du système (CO₂ à 197,5 €/t) ; ses émissions montent.
- Coût de l'énergie seul : ni TURPE, ni taxes, ni effacement rémunéré ; une année météo pour toute la vie des équipements.
- La demande d'hydrogène « annuelle » suppose un tampon gratuit en exploitation ; la cavité est chiffrée à part, là où
  la géologie le permet. Demande d'hydrogène et de vapeur en ruban (pas de postes, pas de saison).

## Pistes de mini-projet

- **La boucle H ↔ L** (point de départ calculé dans `../boucle_HL/`). Le cas H donne, pour un prix du CO₂, la demande
  d'électricité de l'industrie française (prix annuels, sans équilibre offre-demande) ; on la passe dans L
  (`M.france(config, twh / 8.76)`), on lit sur la courbe des prix horaires les équivalents des trois tarifs de H
  (moyenne, 50 % et 25 % d'heures les moins chères), et chaque tarif de H reçoit l'écart que la demande ajoutée y
  provoque. À prolonger : retour sur le ruban plutôt que sur l'électrolyse flexible, autre jeu de prix, convention
  « niveau » (tarifs de H = tarifs de L + réseau) contre « écart ».
- Laisser pommes dimensionner le surdimensionnement et les stockages (investissement dans le modèle).
- Contraindre la modulation du nucléaire (minimum technique, coût) : la valeur du n-ième GW tient-elle ?
- Faire réagir les voisins (multi-nœuds du cas F) ; compter les émissions évitées hors de France.
- Un mélange réaliste d'électrolyse, de chaudières et de procédés rigides à la demande d'un scénario (SNBC 3, RTE),
  avec le TURPE et les taxes du cas E ; une rampe ou un minimum technique sur les procédés (cas K).
