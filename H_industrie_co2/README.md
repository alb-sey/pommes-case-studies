# Cas H — À quel prix du CO₂ l'industrie française change-t-elle de procédé, et qu'est-ce qui se verrouille ?

Acier, ciment, verre, ammoniac, méthanol, oléfines : chaque produit a plusieurs procédés, plus ou moins émetteurs. À
partir de quel prix du CO₂ l'industrie française passe-t-elle au captage, à l'hydrogène ou à l'électricité, produit par
produit et année par année ? Que demande-t-elle alors au système électrique ? Et qu'est-ce qu'une usine construite en
2030 pour un prix du CO₂ trop bas impose jusqu'en 2050 ?

**Un cas de vague 2 : un point de départ qui tourne, pas un cas fini.** La carte, les hypothèses sourcées, le
modèle, une grille, un notebook exécuté, une page et des tests sont là ; les groupes construisent la suite pendant la
semaine (pistes en fin de fichier et sur la page).

**Porte d'entrée (N0-N2) : l'outil Economie_routes** (<https://www.robingirard.eu/IndustryDecarbonisation.html>). Il
chiffre une usine par route et donne son *prix de bascule* : le prix du CO₂ qui l'égalise avec la référence fossile.
Le cas confronte ces prix, recalculés aux prix d'électricité et de gaz du cas (`economie_routes.py`), à ce que fait le
parc entier dans pommes-industry.

**Périmètre.** [pommes-industry](https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/pommes-industry)
(code MIT, données CC BY 4.0) réduit à la France : une demande de produits fixée de 2015 à 2050, servie au moindre coût
total par ≈ 110 procédés, au pas annuel, en prévision parfaite. L'industrie est **preneuse de prix** : sa demande
d'électricité ne change pas le prix qu'elle paie (c'est le cas L qui la met dans le système électrique). Ni profil
horaire, ni importations d'hydrogène, ni échanges de produits ; sans l'aviation, sauf en variante. Un cas d'école, pas
une prévision.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle lit les blocs `co2` et `prix` ; le bloc `extrait` rappelle des valeurs du jeu (contrôlées par `tests/test_cas_h.py`) |
| `model.py` | prépare un jeu pommes à une zone par variante (copie de `data/industrie/` avec ses prix), le résout avec HiGHS, lit la solution (`series`, `routes`, `investissements`) |
| `grid.py` → `results.json` | les 12 résolutions (83 variantes) de la page et du notebook (`--workers` : en parallèle) |
| `economie_routes.py` → `economie_routes.json` | les prix de bascule de l'outil Economie_routes aux prix du cas (versionné : le cas tourne sans l'outil) |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |
| `../data/industrie/` | l'extrait France de pommes-industry (CC BY 4.0, empreintes, `README.md`) ; construit par `../data/construire_industrie.py` |
| `../tests/test_cas_h.py` | extrait, prix, trajectoires du CO₂, empilement des variantes, investissements imposés |

## Le modèle

**Un jeu pommes « à fichiers ».** pommes-industry n'est pas écrit en `pommes_craft` mais comme un jeu d'entrée pommes
(`config.yaml` + un CSV par table), comme les grandes études. `model.py` le recopie et le modifie dans un dossier
temporaire : l'extrait n'est jamais touché.

**Une variante = une zone.** Chaque variante (`model.Variante`) est une copie de la France avec ses prix ; pommes admet
un prix du CO₂ par zone (l'extrait indexe `carbon.csv` par zone), et sans liaison les zones sont indépendantes : une
résolution empile plusieurs variantes, et son objectif est la somme des leurs (vérifié par le test).

**Ce qu'une variante change** (`model._geste`) :

- le **prix du CO₂** : constant de 2026 à 2050 (le balayage, 0 à 300 €/t), celui du scénario qui a produit les prix de
  l'électricité (TYNDP 2024 : 113 → 168 €/t ; TYNDP 2026 NT+ : 97 → 503 €/t), ou des marches (le verrouillage) ;
- l'**électricité** : trois tarifs annuels tirés des prix horaires de la série centrale d'un jeu publié (toutes ses
  années météo) : moyenne des 8 760 h (tout le monde), des 50 % et des 25 % d'heures les moins chères (électrolyse et
  vaporeformage électrifié à charge partielle : la seule flexibilité du modèle), plus 6 €/MWh de réseau (TURPE 7 HTB) ;
  de 2025 à 2029, interpolation depuis la valeur 2024 de l'extrait ; après la dernière année du jeu, valeur tenue ;
- le **gaz** du même scénario (TYNDP 2024 : 22,6 → 18,1 €/MWh ; TYNDP 2026 NT+ : 33,2 → 35,5 €/MWh) ;
- l'**aviation** : demande de kérosène et plancher de Fischer-Tropsch retirés, sauf en variante ;
- des **investissements imposés** (`model.investissements`) : bornes min = max des investissements jusqu'à une année.

## Lancer

```bash
python H_industrie_co2/grid.py --rapide          # TYNDP 2026, CO₂ 0, 100, 200 : une résolution, 15 s
python H_industrie_co2/grid.py --workers 4       # la grille : ≈ 5 min sur 4 cœurs (≈ 14 min de calcul, ≈ 2,3 Go par cœur)
python H_industrie_co2/build_page.py             # → page.html (1,4 Mo)
python H_industrie_co2/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace H_industrie_co2/notebook.ipynb
python tests/test_cas_h.py                       # 23 s
python H_industrie_co2/economie_routes.py --source <dossier Economie_routes>   # seulement pour refaire economie_routes.json
```

Temps mesurés sur un Mac M-series, HiGHS 1.15, pommes 0.11.0 : une variante, 34 000 variables, ≈ 5 s ; une résolution
de 7 variantes, 238 000 variables, 27 s de construction et 49 s de simplexe (le simplexe croît plus vite que le nombre
de variantes : au-delà de 7 par résolution, mieux vaut paralléliser).

## Ce que montre la grille (premiers chiffres)

- **Bascules** (plus de la moitié du produit hors famille fossile, CO₂ constant dès 2026) : l'acier primaire à
  125-150 €/t en 2030, 50-100 €/t en 2040 (captage sur le haut fourneau, puis réduction directe à l'hydrogène) ; le
  clinker à 50 €/t en 2040 (oxycombustion avec captage), jamais avant 2030 jusqu'à 300 €/t (la construction de fours
  avec captage est plafonnée à 3,2 Mt/an chaque année).
- **Sans prix du CO₂**, les émissions passent de 38,7 Mt (2025) à 27-31 Mt (2050) : la demande écrite dans le jeu baisse
  et l'électrolyse aux heures les moins chères gagne. À 100 €/t, elles sont nulles en 2040 sous TYNDP 2026, de 1,1 Mt
  sous POMMES, de 8 à 9 Mt sous TYNDP 2024 et fos-sur-mer.
- **Électricité** (TYNDP 2026 NT+) : 12 TWh en 2030 à CO₂ nul, 26 en 2040 ; 58 TWh en 2040 à 100 €/t, 49-52 à 200-300 ;
  jusqu'à 95 TWh sous les autres jeux ; hydrogène ≈ 1 Mt/an dès 100 €/t en 2040. Avec l'aviation, 94-96 TWh en 2050.
- **Verrouillage** (CO₂ annoncé à 0 ou 50 €/t, 200 €/t dès 2035, investissements jusqu'en 2034 imposés) : 14 à 26 Mt de
  CO₂ et ≈ 2,4 Md€ de plus de 2026 à 2050 (TYNDP 2026 NT+ et TYNDP 2024), presque tout en taxe carbone (hors taxe,
  l'écart est inférieur à 1 Md€) ; 3,5 à 8 Mt si 100 €/t étaient annoncés. Le verrou vient du plafond de construction
  annuel des fours à clinker avec captage ; l'acier bascule d'un coup (construction de DRI non plafonnée).
- **Usine contre parc** (TYNDP 2026 NT+) : l'outil donne pour le DRI à l'hydrogène 205 €/t en 2030 au tarif continu
  et 141 au tarif des 50 % d'heures les moins chères (210 et 112 en 2040) ; le parc en fait la moitié de son acier
  primaire dès 125 €/t en 2030 et 75 €/t en 2040 (bascule entre deux points de la grille, au pas de 25 €/t). Les deux
  comptent pourtant les mêmes 51 kg d'hydrogène par tonne (l'outil v2.1 reprend les données de pommes-industry) ; les
  écarts viennent (1) du **tarif** : l'outil applique un seul prix à toute l'usine, le modèle réserve les 50 % et 25 %
  d'heures les moins chères à l'électrolyse ; (2) surtout de **l'hydrogène** : l'outil le fait par électrolyse, le
  modèle le tire en 2030 à 88 % de la gazéification de biomasse avec captage (12 % du vapocraquage, aucune électrolyse
  à 125 €/t) et encore à 60-70 % en 2040 : un hydrogène à 0,71 t de CO₂ par tonne, qui coproduit du méthane
  (`conversion_factor.csv`, `conversion_operation.csv`) ; (3) du **cadre** : l'outil chiffre une usine neuve sur toute sa vie, le modèle tout le parc en prévision
  parfaite, avec un CO₂ connu de 2026 à 2050 et des annuités comptées jusqu'en 2050 seulement (non chiffré ici).

## Limites (à dire avec les résultats)

- **Prix de l'électricité figés** : ils sortent de modèles où le CO₂ a sa propre valeur ; balayer le CO₂ de l'industrie
  sans bouger celui de l'électricité est incohérent aux prix hauts. La boucle H ↔ L (`../boucle_HL/`) mesure l'effet de
  la demande de l'industrie sur ces prix en 2035 : 1,6 à 3,5 GW moyens ajoutés relèvent les tarifs de 0,4 à 1,8 €/MWh,
  et la boucle converge en deux ou trois itérations vers la grille, à moins de 2 TWh près ; elle ne dit rien du CO₂ de
  l'électricité elle-même.
- **Données de pommes-industry** : valeurs non sourcées (voir `data/SOURCES.md` du dépôt source) ; **déchets
  municipaux sans plafond** (≈ 1,8 €/t, facteur d'émission négatif) : la chaleur du four à clinker vient des déchets à
  tout prix du CO₂ ; les oléfines passent au méthanol (MTO) sur gaz naturel dès 0 €/t quand les vapocraqueurs
  ferment ; la gazéification de biomasse avec captage fournit l'hydrogène bas carbone le moins cher ; 51 kg d'H₂ par
  tonne d'acier (réduction seule, chauffage électrique).
- **Prévision parfaite et effet de bord** : l'annuité n'est payée que jusqu'en 2050 ; un prix constant dès 2026 est
  anticipé dès 2025 ; coût du CO₂ planché à zéro par zone et par année (les émissions négatives ne rapportent rien).
- **Pas annuel, preneur de prix** : ni pointe ni profil ; une demande d'électricité non monotone en CO₂ (biomasse et
  électrolyse se disputent l'hydrogène) est à expliquer avant d'être citée.

## Pistes de mini-projet

La boucle H ↔ L ; le prix de l'électricité qui fait basculer l'acier du captage à l'hydrogène (point de départ : la
famille `electricite` de la grille) ; captage contre hydrogène avec un coût de transport-stockage encadré ; corriger le
jeu (déchets, méthanol et oléfines, 80 kg/t) ; un CO₂ qui monte, un horizon prolongé (`scripts/horizon_prolonge.py` de
pommes-industry), un taux d'actualisation positif ; un corridor d'import d'hydrogène, l'ajustement carbone aux
frontières.
