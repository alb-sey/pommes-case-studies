# Cas N — Un data center sur le réseau : quelles flexibilités, quel raccordement, et que fait le n-ième GW au système ?

*Cas de vague 2 : un point de départ qui tourne, pas un cas fini. Les groupes construisent la suite pendant la semaine.*

Point d'entrée : le notebook [`notebook.ipynb`](notebook.ipynb) (le récit, en anglais) et la page « jouer »
[`page.html`](page.html). La note de fond [`note_data_centers.md`](note_data_centers.md) rassemble ce qu'on sait des
data centers et du système électrique (types et tailles, croissance, raccordement, règle irlandaise, Texas,
flexibilité, groupes de secours, mécanismes français), avec la source et le statut de chaque chiffre ; ses six volets
de recherche sont dans [`note_volets/`](note_volets/).

Les data centers sont les nouveaux gros consommateurs : 18 GW de demandes de raccordement signées chez RTE en mai 2026,
contre 5 GW fin 2024. Le cas pose trois questions : que peut offrir un site au système, et que lui rapporte chaque
levier ? Un raccordement limité aux heures tendues vaut-il le renforcement qu'il évite, ou le délai qu'il fait gagner ? Et que fait au système le
n-ième GW de data centers ?

**Ce que le modèle voit, et ce qu'il ne voit pas.** POMMES voit l'**adéquation** : les heures de rareté, le délestage,
les prix, et ce qu'un gros bloc de demande rigide change à tout cela. C'est la « déstabilisation » que le cas mesure.
Il ne voit **ni la fréquence, ni l'inertie, ni les réserves, ni le réseau électrique** : une perte brutale de charge
(1 500 MW de data centers passés d'un coup sur leurs secours en Virginie, le 10/07/2024) ou les oscillations de
puissance d'un site d'entraînement IA relèvent d'études dynamiques, hors du cas. **Un cas d'école, pas une prévision.**

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le site et ses leviers (`Config`, `site`), le raccordement flexible (`crochet_site`, `heures_limitees`), la France de 2035 avec des data centers (`france`) |
| `grid.py` → `results.json` | la grille : 29 résolutions |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », FR/EN (`?lang=en`), hors ligne |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté |
| `note_data_centers.md`, `note_volets/` | la note de fond et ses six volets (sources, statuts) |

## Le modèle

**Le site** (`site`). Un data center de P = 100 MW de puissance raccordée demandée, qui consomme L = 85 MW en continu
(facteur de charge de 85 %, celui d'un site IA ; 50 % en variante, celui du parc mondial). Preneur de prix face à six
séries horaires françaises publiées, il ne revend rien : ses leviers servent à acheter moins aux heures chères. Chaque
configuration est une zone pommes (`pommes_cases.blocks.site_model`, comme les cas D et E) ; plusieurs tiennent dans
une résolution. Les leviers, de capacité imposée :

| levier | représentation | paramètres (`hypotheses.yaml`) |
|---|---|---|
| groupes de secours | production au coût de marche, plafond d'heures pleine puissance (crochet) | fioul et CO₂ du scénario qui a fait les prix (`cout_groupes`) : 238, 318 et 399 €/MWh en 2030, 2035 et 2040 (TYNDP 2026), 187 €/MWh pour le TYNDP 2024 et fos-sur-mer ; 0,69 t CO₂/MWh (gazole, GIEC 2006) ; ≤ 500 h/an (directive MCP, ICPE 2910) ou ≤ 50 h/an (règle américaine) |
| onduleurs | stockage de 5 min à pleine charge, usure par MWh rendu (terme d'objectif du crochet) | rendement 91 % ; 30 €/MWh (PNNL 2022 : 21 à 40 €/MWh) |
| batterie dédiée (variante) | stockage de 25 MW / 50 MWh, chiffré à part en annuités | coûts du TYNDP 2024 (cas A), 8 %, 25 ans |
| report du calcul | batterie virtuelle sans pertes, 3 % de la charge, 12 h | Ember 2026 ; Google 2021 |
| bridage | production virtuelle au coût du calcul perdu, ≤ 30 % de la charge | 620 €/MWh (AIE : coût de surdimensionner pour décaler, pas une borne haute) ; 150, 350 et 1 200 en variante |
| arrêt | au-delà du bridage, au coût de la défaillance | 3 000 €/MWh |

Gain d'un levier = coût du site rigide − coût du site avec le levier (achats, carburant, calcul perdu, usure compris).
Les groupes coûtent ce que le scénario de prix fait payer au fioul et au CO₂ : aucune égalité avec les effacements du
TYNDP (350 €/MWh) ni avec ses centrales au fioul (360,3 €/MWh en 2035), qui rendrait la répartition non unique. Pour les
séries qui ont des heures au plafond (≥ 1 000 €/MWh, la défaillance du modèle de prix), les groupes et tous les leviers
sont recalculés **sans ces heures**, ramenées au plus haut prix restant de l'année (comme le cas A).

**Le raccordement flexible, en trois couches.** (1) *Demander juste* : le site demande 100 MW mais n'en consomme que 85 ;
demander 85 MW évite 15 MW de renforcement sans aucune limitation (contrôle : C = 85 MW pendant 366 h coûte 1 à 6 k€/an,
les onduleurs ne s'y rechargent plus). (2) *La flexibilité* : le crochet borne l'import à C (80, 70 ou 60 MW) pendant
les N heures de plus forte demande résiduelle française de la même année météo (demande + VE − PV − éolien du TYNDP
2026 NT+), N = 85, 177 ou 366 h/an : les heures avec une limitation chez Duke (2025) pour 0,25, 0,5 et 1 % de l'énergie
annuelle. Ce sont les heures de pointe nationale, connues d'avance, pas une contrainte locale du réseau. Le surcoût se
compare au même site sans limitation ; l'écart couvert par chaque levier est ce qu'il fait **de plus** pendant les heures
limitées que ce site-là. (3) *L'économie* : (85 − C) MW de renforcement amont évité, à 100 k€/MW (quotes-parts de la CRE,
60 à 132 k€/MW ; annuité à 8 % sur 40 ans, 8,4 k€/MW/an), ou, en variante « délai gagné », la part capacitaire qu'on
paierait pour un raccordement ferme pendant l'attente des travaux (CRE 2025-166 : 20 à 40 k€/MW/an). Le TURPE ne compte
que si les heures limitées couvrent toutes ses heures de pointe (b₁ − b₂ = 0,60 €/kW/an) : elles n'en couvrent que 8 à
30 %, il ne rapporte donc rien. La page affiche, case par case, le coût de renforcement à partir duquel la limitation
paie.

**Le système** (`france`). La France de 2035 du cas L (`pommes_cases.systeme_fr` : parc fixé du TYNDP 2026 NT+, trois
années météo publiées empilées, voisins au prix horaire, défaillance à 3 000 €/MWh), à laquelle on ajoute 2 à 10 GW
moyens de data centers : en ruban (`rigide`) ; avec des groupes qui couvrent toute leur charge au-dessus de leur coût
de marche (318 €/MWh), sous le plafond d'heures (`groupes`) ; avec 3 % de calcul reporté dans la journée et 30 % de
bridage au coût du calcul perdu (`flexible`). En sensibilité, le ruban à 0, 6 et 10 GW avec une capacité d'import
réduite d'un quart (16,5 GW au lieu de 22). On lit le coût du système, le prix moyen, les heures au-dessus de 300 €/MWh,
le délestage et la **profondeur demandée** : le délestage horaire le plus fort du ruban rigide rapporté à sa taille,
soit 1 − marge / GW, où la marge est ce que le système peut encore servir aux data centers à son heure la plus tendue
(plafonnée à 100 % : au-delà, il déleste aussi d'autres consommateurs).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python N_data_center/model.py                # un point de chaque étage, ≈ 15 s
python N_data_center/grid.py --rapide        # contrôle d'installation : 3 résolutions, ≈ 35 s
python N_data_center/grid.py                 # la grille : 29 résolutions, ≈ 5 min
python N_data_center/build_page.py           # → page.html, à ouvrir dans un navigateur
python N_data_center/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace N_data_center/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille (le notebook refait en direct une
résolution du site, ≈ 5 s). Temps et mémoire mesurés (MacBook Pro M3 Max, pommes 0.11.0 / pommes_craft 0.6.0, HiGHS,
23/11/2026, grille au commit 89aaa45) : une résolution d'ordre de mérite (12 à 14 sites, 1,5 à 1,7 M variables) ≈ 5 s ;
une résolution du raccordement (7 à 14 sites, 0,9 à 1,3 M variables) 10 à 18 s ; une résolution du système (trois
années météo, 1,05 M variables) 6 à 10 s ; la grille entière ≈ 5 min dans un seul processus, dont la mémoire monte
jusqu'à ≈ 9,4 Go (les résolutions successives ne la rendent pas toute ; une résolution seule tient sous 4,5 Go). 16 Go de
mémoire vive suffisent ; avec 8 Go, lancer les étages un par un.

## Ce que dit le point de départ

**1. Les flexibilités du site, sur l'énergie seule** (gain en k€/an, `results.json`, table `merite`) :

| levier | tyndp2026 2030 | tyndp2026 2035 | tyndp2026 2040 | tyndp2024 2030 | PPE g30 +7,5 % 2035 | fos-sur-mer 2030 |
|---|---|---|---|---|---|---|
| coût de marche des groupes (€/MWh) | 238 | 318 | 399 | 187 | 318 | 187 |
| heures au plafond de la série | 0 | 0 | 3 | 2 | 6 | 15 |
| onduleurs (5 min, usure comprise) | 38 | 35 | 79 | 67 | 61 | 141 |
| report du calcul (3 %) | 271 | 241 | 364 | 304 | 291 | 482 |
| bridage à 620 €/MWh | 0 | 0 | 431 | 121 | 339 | 885 |
| bridage à 1 200 €/MWh | 0 | 0 | 121 | 92 | 250 | 663 |
| groupes ≤ 500 h | 10 | 92 | 3 486 | 667 | 1 465 | 3 501 |
| groupes, sans heures au plafond | 10 | 92 | 3 026 | 216 | 275 | 0 |
| tous les leviers existants | 317 | 364 | 3 833 | 995 | 1 746 | 3 947 |
| tous, sans heures au plafond | 317 | 364 | 3 373 | 544 | 556 | 442 |
| batterie dédiée 2 h (brut) | 623 | 589 | 893 | 806 | 725 | 1 350 |

Les groupes ne tournent que si le prix dépasse leur coût de marche : 1 h en 2030 et 16 h en 2035 (série centrale), 15 à
39 h dans les séries qui ont des heures au plafond, 174 h sur la série 2040 du TYNDP 2026 (10 kt de CO₂). Ce nombre est
très sensible au coût de marche : la série centrale de 2035 a 6 heures à 462 €/MWh, 6 à 350 €/MWh pile (le prix des
effacements du TYNDP), 4 à 326 €/MWh, soit 16 au-dessus de 318 €/MWh ; avec un gazole livré (≈ 435 €/MWh), il n'en resterait que 6. Sous
le TYNDP 2024, la PPE et fos-sur-mer, l'essentiel du gain des groupes vient des **heures au plafond** (2 à 15 heures de
défaillance du modèle de prix) : sans elles, il tombe de 667 à 216, de 1 465 à 275 et de 3 501 à 0 k€/an. Les leviers de
type stockage (onduleurs, report du calcul) gagnent sur l'écart de prix entre heures, peu mais tous les jours ; les
onduleurs, une fois leur usure payée (30 €/MWh rendu, ≈ 180 cycles par an), ne rapportent que 35 à 141 k€/an, et des
batteries au plomb ne tiendraient pas ces cycles.

Pour situer, hors modèle : 85 MW de groupes certifiés au mécanisme de capacité rapporteraient 2,4 M€/an (28 183 €/MW,
CRE 2026-147), soit 7 fois l'énergie de tous les leviers existants sous le TYNDP 2026 de 2030 et 2035, 2,4 fois sous le
TYNDP 2024, 1,4 fois sous la PPE, mais **moins** que l'énergie sous la série 2040 (3,8 M€) et sous fos-sur-mer (3,9 M€).
Ces chiffres ne s'additionnent pas : énergie et capacité paient la même rareté, et le TYNDP 2026 n'a presque pas de rente
de rareté (462 €/MWh au plus en 2035). L'éligibilité de groupes de secours diesel au mécanisme de capacité n'est pas
vérifiée, et le plafond de 500 h/an est un seuil d'allègement des valeurs limites d'émission, pas un droit de les faire
tourner pour le marché. La batterie de 25 MW rapporterait 2,3 M€/an en réserve primaire (≈ 92 k€/MW/an au prix de 2025,
dans un marché de quelques centaines de MW que quelques batteries saturent), pour une annuité de 1,25 M€/an que
l'arbitrage seul (0,6 à 1,4 M€/an) ne paie pas toujours. **Sur l'énergie seule, la flexibilité d'un data center rapporte
peu aux prix du TYNDP 2026 de 2030-2035 ; ce qu'elle rapporte ailleurs vient des heures les plus chères de la série, et
c'est le prix de ces heures, pas le nombre de leviers, qui décide.** Rapporté au MW, le report du calcul rapporte
95 k€/MW/an : « peu » tient d'abord aux tailles imposées (3 % de la charge).

**2. Le raccordement flexible, en trois couches** (série tyndp2026 2035, leviers existants, k€/an) :

| C | surcoût, 85 h | 177 h | 366 h | renforcement amont évité (100 k€/MW) | part capacitaire (30 k€/MW/an) |
|---|---|---|---|---|---|
| 85 MW (demander juste) | — | — | 6 | 126 (15 MW) | 450 |
| 80 MW | 26 | 68 | 140 | 42 (5 MW) | 150 |
| 70 MW | 124 | 336 | 795 | 126 (15 MW) | 450 |
| 60 MW | 225 | 612 | 1 463 | 210 (25 MW) | 750 |

- **Couche 1, demander juste.** Le site qui consomme 85 MW n'a rien à couvrir tant que C ≥ 85 MW : demander 85 MW au lieu
  de 100 évite 15 MW de renforcement (126 k€/an d'annuité, 450 k€/an de part capacitaire) presque sans rien coûter.
  C'est le premier constat de la note : la puissance demandée dépasse la puissance consommée.
- **Couche 2, la flexibilité.** En dessous de 85 MW, les groupes couvrent presque tout l'écart (à C = 60 MW et 366 h,
  7 700 MWh de plus pendant les heures limitées, 106 h pleine puissance, 5,3 kt de CO₂ de plus) ; plafonnés à 50 h
  (règle américaine), ils laissent le bridage prendre le relais à 366 h (2,7 M€/an) ; sans groupes, le même raccordement
  à 60 MW coûte 0,8 à 3,9 M€/an de calcul bridé ; avec la batterie dédiée, le surcoût baisse de 2 à 46 % selon C et N.
- **Couche 3, l'économie.** Le renforcement d'équilibre (surcoût ÷ MW évités ÷ annuité) va, sur la série centrale, de
  63 à 334 k€/MW à C = 80 MW et de 107 à 698 k€/MW à C = 60 MW selon N ; sur les six séries, de 10 à 175 k€/MW à 85 h,
  45 à 416 à 177 h, 194 à 919 à 366 h. **Au prix des quotes-parts de la CRE (60-132 k€/MW), la limitation ne paie guère qu'à
  85 h (et à 177 h à C = 80 MW dans les séries les plus tendues) ; au-delà, elle coûte plus que le renforcement qu'elle
  évite.** Comptée en délai gagné, elle paie
  souvent : le surcoût par MW évité est de 1 à 15 k€/MW/an à 85 h, 4 à 35 à 177 h, 16 à 77 à 366 h, contre 20 à
  40 k€/MW/an de part capacitaire. Un raccordement flexible vaut d'abord pendant l'attente des travaux.
- **Selon la série.** Le surcoût est plus faible en 2040 (à 80 MW : 4, 19 et 81 k€/an, contre 26, 68 et 140 en 2035) :
  aux heures limitées de 2040, le prix dépasse souvent le coût de marche des groupes (399 €/MWh), qui tournent déjà pour
  le prix ; la limitation ne coûte alors rien de plus. Ailleurs, chaque MWh à couvrir coûte le coût de marche moins le
  prix, et le prix médian aux heures limitées est bien plus haut en 2040 qu'en 2035. À l'inverse, sous le contexte POMMES
  le moins cher (PPE, demande du TYNDP, 188 €/MWh au plus), les groupes ne tournent jamais pour le prix, et la limitation
  coûte le plus cher (renforcement d'équilibre de 91 à 919 k€/MW).

**3. Le système français de 2035** (moyenne des trois années météo) :

| | 0 GW | 2 GW | 4 GW | 6 GW | 8 GW | 10 GW |
|---|---|---|---|---|---|---|
| prix moyen (€/MWh) | 49,7 | 50,3 | 50,9 | 51,7 | 52,6 | 53,3 |
| heures ≥ 300 €/MWh | 5,0 | 5,3 | 6,7 | 7,7 | 10,7 | 16,3 |
| délestage (GWh/an) | 0 | 0 | 0,2 | 1,2 | 4,0 | 8,0 |
| exports (TWh) | 65,8 | 55,7 | 46,3 | 37,8 | 30,3 | 23,8 |
| profondeur demandée (la plus forte des 3 années) | — | 0 % | 13 % | 42 % | 56 % | 65 % |
| la même, import −25 % | (2 GW délestés sans data centers) | | | 100 % | | 100 % |

Chaque tranche de 2 GW rigides coûte au système 50 à 53 €/MWh consommé : le parc fixé du TYNDP a un fort excédent, et
les data centers prennent surtout sur les exports. Le délestage n'apparaît que dans une année météo (WS037). À l'heure
critique de cette année, la marge que le système peut encore servir aux data centers est constante, 3,49 GW, quelle que
soit leur taille : la profondeur demandée vaut donc 1 − 3,49 / GW, 65 % à 10 GW, et ne dépasserait 90 % qu'au-delà de
35 GW. **Dans les trois années publiées, jusqu'à 10 GW (≈ 8 % d'une pointe de 121 GW), le système ne demande pas plus de
65 % de baisse.** Cette marge repose sur ≈ 22 GW d'import toujours disponibles à prix presque plat (0,25 €/MWh par GW) et
sur trois années météo dont une seule déleste. Avec un quart d'import en moins, la France de 2035 déleste déjà 2 GW sans
data centers, et dès 6 GW elle manque de plus que toute leur consommation : la profondeur atteint 100 %, comme dans les
régions américaines de l'EPRI. Ce n'est donc pas une réfutation de l'EPRI, c'est la France de 2035 à parc figé et
exportatrice ; la piste 3 la rend plus dure. Avec des groupes (318 €/MWh), le délestage disparaît ; avec du calcul
flexible, il baisse (1,9 GWh/an à 10 GW). Le système gagne 23 M€/an avec des groupes et 47 M€/an avec du calcul flexible
à 10 GW, soit 2,3 et 4,7 k€ par MW et par an : bien moins que la capacité.

**Ce qui a changé depuis la version du 22/11** (relecture critique et contrôle des résultats du 23/11) : l'économie du
raccordement était comptée sur (100 − C) MW à 300 k€/MW, TURPE en pointe compris (0,73 M€/an à 80 MW) ; elle est
maintenant séparée en « demander juste » et flexibilité, au prix des quotes-parts de la CRE, sans TURPE, et la
flexibilité ne paie plus guère qu'à 85 h, sauf comptée en délai gagné. Les groupes coûtaient 360 €/MWh partout (CO₂ à 75 €/t), à 0,2 € du fioul du TYNDP :
ils suivent désormais le scénario. La profondeur « jamais plus de 90 % » et les « 78 % » (un artefact : les groupes
remplaçaient les centrales au fioul) sont remplacés par la formule de la marge et la sensibilité à l'import. Le verdict
« la capacité rapporte un ordre de grandeur de plus » ne tenait que sous le TYNDP 2026 de 2030-2035. Puis, le même
jour, les valeurs de mémoire des groupes ont été sourcées (PCI du gazole JEC, CO₂ du gazole GIEC 2006 : 0,69 t/MWh au
lieu de 0,73 ; fioul du TYNDP 2024 pour ses séries ; usure des onduleurs PNNL 2022) et la grille relancée : coût de
marche de 238, 318 et 399 €/MWh (TYNDP 2026) et 187 €/MWh (TYNDP 2024, fos-sur-mer), gain des groupes un peu plus
fort (667 au lieu de 574 k€/an sous le TYNDP 2024), raccordement flexible un peu moins cher ; aucune conclusion ne change.

## Limites

- Adéquation seulement : ni fréquence, ni inertie, ni réserves, ni réseau ; le raccordement flexible est un proxy (la
  pointe nationale, connue d'avance, prévision parfaite) ; les offres réelles limitent bien plus d'heures (≈ 1 000 à
  1 500 h en Allemagne, aux Pays-Bas, dans l'ORO à gabarit de RTE, calendaire) et le délai gagné n'est compté qu'à la
  part capacitaire.
- Les heures limitées sont celles de la demande résiduelle française du TYNDP 2026 de la même année météo ; l'étage
  raccordement est calculé sur les trois séries tyndp2026 et trois contextes etage1_tyndp2026 de 2035 (WS037), pas sur
  tyndp2024 ni fos-sur-mer, dont les années météo ne correspondent à aucune année publiée du TYNDP 2026.
- Charge plate : aucune source primaire trouvée sur le profil horaire d'un centre classique.
- Coût du calcul perdu en paramètre ; usure des onduleurs au milieu de la fourchette d'une batterie lithium (PNNL 2022,
  21 à 40 €/MWh), un majorant ; groupes au prix de gros du fioul, sans marge de livraison ; arrêt à 3 000 €/MWh, bien sous la valeur de l'énergie non servie d'un data center.
- Système à parc fixé, voisins qui ne réagissent que par la pente, trois années météo ; les leviers des data centers et
  les groupes sont imposés, aucun investissement.
- Revenus de capacité, de réserve et d'interruptibilité comptés hors modèle, pour situer, pas pour additionner.

## Pistes de mini-projet

Voir `card.yaml` : règle irlandaise (production ou stockage pilotable ≥ puissance d'import, vendu sur le marché, comme
la variante réglementaire du cas D) ; loi texane SB 6 (groupes mobilisables par le gestionnaire) ; profondeur
d'effacement avec un parc qui n'est pas figé (cas C) ou avec le multi-nœuds du cas F ; une consommation qui suit la
température ; une limitation calendaire de 1 000 h sans prévision parfaite ; chaleur fatale (cas E) ; pays
d'implantation ; hypothèses d'un site réel.
