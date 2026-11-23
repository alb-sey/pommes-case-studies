# Cas J — Produire l'hydrogène ou le fer réduit ailleurs dans le monde ?

Une usine isolée, alimentée par ses propres éoliennes et panneaux solaires, doit livrer de l'hydrogène — ou du fer
réduit — en continu. Où dans le monde est-ce le moins cher, et que pèsent le soleil, le vent, le stockage, le coût du
capital et le transport jusqu'en Europe ?

**Un cas de vague 2 : un point de départ qui tourne, pas un cas fini.** La carte, les hypothèses sourcées, le
modèle, une grille, un notebook exécuté et une page sont là ; les groupes construisent la suite pendant la semaine
(pistes en fin de fichier et sur la page).

**Périmètre.** Un site isolé, sans réseau (sauf la variante d'appoint), qui livre 100 MW d'hydrogène en ruban
(≈ 26 kt/an, PCI) ; le modèle est linéaire, le coût par kg ne dépend pas de la taille. Quatre sites, ceux de l'édition
2025 : France (côte de l'Aude), Maroc (près de Tan-Tan), Chili (Atacama), Australie (Australie-Méridionale) ; facteurs
de charge horaires ERA5 2015-2024 figés dans le dépôt (`data/meteo/sites_era5.parquet`), aucun jeton ni téléchargement
à l'exécution. Mêmes coûts d'équipement partout (TYNDP 2024, mise en service 2030) : seuls la météo et le coût du
capital séparent les pays. Pas de terrain, d'eau, de raccordement, de taxes ni de subvention ; pas d'indisponibilité ;
prévision parfaite de l'année. Le transport jusqu'à Rotterdam est compté après coup, par des coûts unitaires publiés.
Un cas d'école, pas une prévision.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS (`Site`, `resoudre`), le coût livré à Rotterdam (`livraison`, `chaines_h2`) et le fer rendu en Europe (`fer_livre`, `fret_vrac`) |
| `grid.py` → `results.json` | les 23 résolutions (92 configurations) de la page et du notebook (`--workers` : en parallèle) |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

Chaque configuration est une zone pommes indépendante ; une résolution en empile quatre (une par site). Dans chaque
zone : le PV et l'éolien sont des `ConversionTechnology` dont la disponibilité horaire est le facteur de charge du site
(l'éolien net de 18,9 % de pertes de parc, NREL 2022) ; ils peuvent produire moins (écrêtement). Une batterie
(`StorageTechnology`, TYNDP 2024), l'électrolyseur (1,73 MWh d'électricité par MWh d'hydrogène, 1 961 €/kWe, sans
charge minimale), des réservoirs sous pression (10,7 k€/MWh) et une demande d'hydrogène plate. pommes choisit toutes
les tailles au moindre coût annuel : annuités au coût du capital du site (8 % en référence) et coûts fixes ; taux
d'actualisation nul entre années, comme les cas D et K.

Deux pièges de pommes, traités dans `model.py` : sans composant `LoadShedding`, pommes délesterait gratuitement (posé
à zéro pour chaque ressource) ; et dès qu'une zone d'une résolution a un `NetImport`, les autres reçoivent un import
gratuit et illimité de la même ressource (chaque zone a donc un `NetImport` explicite, nul hors variante réseau).

**Variante fer.** Le site livre 1 Mt/an de fer préréduit (DRI) d'un four à cuve à l'hydrogène (Verpoort et al.
2024 : 1,9 MWh d'hydrogène, soit 57 kg, et 1,06 MWh d'électricité par tonne ; 321 €/(t/an) ; Vogl et al. 2018 : 3 %
par an, 20 ans), en ruban (four plat, pas de stock), ou modulable entre la moitié et sa pleine capacité, avec un stock
de fer qui lisse la livraison (choix du cas, sans source).

**Variante réseau.** Le site peut acheter au réseau local à 30, 60 ou 90 €/MWh, sans limite de puissance ni coût de
raccordement : une borne haute de ce que vaut le réseau.

**Livré à Rotterdam** (`livraison`, après coup). Chaînes d'IRENA (2022), *Global hydrogen trade — Part II*, paramètres
de 2030, bas (optimistes) et hauts (pessimistes) : synthèse d'ammoniac au port d'export (payée avec l'électricité du
site, au coût du capital du pays), navire (pentes de la figure 6.4), craquage à Rotterdam dont la chaleur brûle une
partie de l'ammoniac (il faut produire 1,4 à 1,6 kg pour en rendre un), liquéfaction et navire d'hydrogène liquide
avec évaporation, gazoduc neuf pour le Maroc seulement ; distances maritimes de la NGA (Pub. 151). La France consomme
sur place. **Fer rendu en Europe** (`fer_livre`) : fer fait sur le site et expédié en vrac (Devlin et al. 2023 :
affrètement, ports, carburant, rail jusqu'au port), contre hydrogène expédié et four en Europe (électricité à
57,5 €/MWh, moyenne TYNDP 2026 NT+ France 2030), contre fer du site français ; mêmes boulettes (100 €/t, 1,4 t par
tonne) venues du pays d'origine.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python J_h2_ailleurs/model.py                # les quatre sites, année de référence : ≈ 5 min
python J_h2_ailleurs/grid.py --rapide        # contrôle d'installation : le Maroc, hydrogène et fer, ≈ 1 min 30
python J_h2_ailleurs/grid.py --workers 6     # la grille : 23 résolutions, ≈ 30 min avec 6 cœurs
python J_h2_ailleurs/build_page.py           # → page.html, à ouvrir dans un navigateur
python J_h2_ailleurs/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace J_h2_ailleurs/notebook.ipynb
python tests/test_cases.py                   # dont test_h2_ailleurs_analytique (≈ 2 min)
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille (le notebook refait en direct un
site, ≈ 1 min).
Temps mesurés (MacBook Pro M-series, 14 cœurs, pommes 0.11.0 / pommes_craft 0.6.0 / linopy 0.10.1, HiGHS 1.15.1,
19/11/2026) : un site = 114 000 variables, ≈ 55-65 s seul ; une résolution de quatre sites, 130 à 430 s dans la grille
(sept en parallèle), 1 000 s pour le fer au four modulable ; la grille, 34 min avec 7 cœurs (2 h 24 de calcul).
Le simplexe de HiGHS (par défaut) est plus rapide que le point intérieur sur ce modèle (54 s contre 69-74 s pour un
site).

## Ce que dit le point de départ

Coût de l'hydrogène sur le site, €/kg, 100 MW en ruban, coût du capital de 8 % partout (`results.json`) :

| site | 2019 | min – max 2015-2024 | électrolyseur | PV | éolien | batteries | réservoirs | réservoir (h) | facteur de charge de l'électrolyseur |
|---|---|---|---|---|---|---|---|---|---|
| Chili | **4,84** | 4,66 – 4,87 | 1,40 | 1,13 | 0,03 | 2,06 | 0,23 | 42 | 97 % |
| Australie | **5,21** | 5,01 – 6,11 | 1,64 | 1,17 | 0,77 | 1,48 | 0,15 | 25 | 83 % |
| Maroc | **5,56** | 5,36 – 5,72 | 1,85 | 1,23 | 0,73 | 1,39 | 0,36 | 65 | 74 % |
| France | **5,76** | 5,33 – 7,58 | 2,62 | 0,88 | 1,64 | 0 | 0,63 | 111 | 52 % |

- **L'électrolyseur est le premier poste** (31 à 45 % du coût), sauf au Chili où les batteries le dépassent : à 1 961 €/kWe, pommes le fait tourner le plus d'heures
  possible, quitte à écrêter 16 à 31 % du productible et à ajouter des batteries qui le font tourner la nuit (Chili :
  PV quatre fois plus puissant que l'électrolyseur, 2,6 GWh de batteries, facteur de charge de 97 %).
- **L'année météo compte presque autant que le pays.** Le Chili est le moins cher les dix années ; les trois autres
  changent de place (la France est deuxième en 2017, l'Australie en 2018), et le coût français varie de 2,25 €/kg
  d'une année à l'autre, autant que l'écart entre les sites une année donnée (0,92 €/kg en 2019, 2,92 en 2022).
- **Le réservoir passe les jours sans vent ni soleil, les batteries passent la nuit.** Sa taille suit la pire suite
  de jours de l'année : 111 h en France (bon vent, soleil d'hiver faible), 25 h en Australie.
- **Soleil et vent se complètent.** Sans éolien, la France passe à 8,21 €/kg (+43 %) ; ailleurs le PV seul ne coûte
  que 0 à 3 % de plus. L'éolien seul est cher partout (7,2 à 14 €/kg). Sans batteries, +0 à +8 %.
- **Le coût du capital pèse plus que le soleil.** De 4 à 12 %, le coût monte de 83 à 84 % (de 2,9 €/kg au Chili à 3,5 €/kg en France), trois à
  quatre fois l'écart entre sites de 2019 (0,92 €/kg). Au coût du capital observé pour le PV dans chaque pays (IRENA 2023, lu sur figure), le
  classement se retourne : France 3,92 €/kg (3,4 %), Australie 3,94 (4,6 %), Chili 4,03 (5,7 %), Maroc 6,03 (9,1 %).
- **Rendu à Rotterdam** (chaînes d'IRENA 2022, paramètres bas / hauts) : gazoduc depuis le Maroc 6,05 €/kg ;
  hydrogène liquide 6,61-7,43 (Chili), 6,94-7,74 (Maroc), 7,44-8,28 (Australie) ; ammoniac craqué en hydrogène
  8,2 à 11,1 €/kg (il faut produire 1,40 à 1,59 kg pour en rendre un) ; l'hydrogène fait en France, sur place,
  5,76 €/kg. **L'ammoniac livré tel quel voyage bien** : 5,52 €/kg d'hydrogène contenu depuis le Chili, 6,04 depuis
  l'Australie, 6,18 depuis le Maroc, contre 6,30 pour l'ammoniac fait en France.
- **Le fer voyage bien mieux que l'hydrogène.** Une tonne de fer préréduit rendue en Europe, boulettes comprises
  (four en ruban, paramètres bas) : faite sur le site et expédiée, 575 €/t (Chili), 607 (Maroc), 631 (Australie) ;
  hydrogène expédié et four en Europe, 618 à 768 €/t ; fer du site français, 639 à 710 €/t selon d'où viennent les
  boulettes. Partout, expédier le fer bat expédier l'hydrogène.
- **Stocker du fer plutôt que de l'hydrogène.** Si le four peut se moduler entre la moitié et sa pleine capacité, un
  stock de 4 à 15 jours de fer remplace l'essentiel des réservoirs (France : 125 h → 42 h) et le fer coûte 7 à 20 %
  de moins sur le site (France 469 → 378 €/t, hors boulettes). Ce verdict repose sur deux choix du cas sans source :
  la charge minimale du four et le coût du stock.
- **Le réseau d'appoint** (borne haute : prix plat, ni raccordement ni limite) : à 30 €/MWh, le site y achète 67 à
  76 % de son électricité et descend à 2,8-3,0 €/kg ; à 90 €/MWh, il y achète encore 4 à 39 % (4,5-4,8 €/kg) pour
  remplacer le stockage et le surdimensionnement qui ne servent que quelques jours par an.

## Limites

Mêmes coûts d'équipement partout (le PV coûte moins cher au Chili qu'en France, le transport des éoliennes plus cher
en Australie). Coût du capital par pays lu sur une carte d'IRENA (2019-2021, PV, avant la remontée des taux, sans
prime de risque propre à l'hydrogène). Facteurs de charge ERA5 bruts au point de grille (maille de 25 km), PV fixe
sans suivi, éolien sans correction de densité de l'air (Chili à 4 000 m) : les pertes de 18,9 % sont celles d'un parc
américain de référence. Une année météo par résolution, connue d'avance : la pire année coûterait plus cher à tenir.
Électrolyseur sans charge minimale ni dégradation ; réservoirs sous pression seulement (pas de cavité saline) ; ni
terrain, ni eau (dessalement), ni raccordement. Transport compté par des coûts unitaires publiés, pas optimisé :
pentes des navires et des gazoducs de 2050 (IRENA, lues sur figure) appliquées en 2030, terminaux et stockage au port
non comptés, synthèse et liquéfaction payées au coût moyen de l'électricité du site, cours du dollar en mémoire. Four
à cuve : deux sources (Verpoort et al. 2024 pour les consommations et l'investissement, Vogl et al. 2018 pour le
coût fixe, la durée de vie et les boulettes) ; chaleur supposée électrique ; modulation et stock de fer sans
source. Même prix des boulettes partout. Hydrogène fait avec le réseau non conforme à la règle européenne de
l'hydrogène renouvelable.

## Pistes de mini-projet

- Raccorder le site à un réseau local en comptant le raccordement et la règle de l'hydrogène renouvelable : à quel
  prix cela vaut-il encore le coup ?
- Coût du capital : ajouter une prime de risque propre à l'hydrogène et au pays, et voir si le classement des sites
  tient.
- Exporter de l'hydrogène, de l'ammoniac ou du fer : refaire la chaîne avec les terminaux, le stockage au port et un
  navire dimensionné.
- Dimensionner sur dix années météo à la fois plutôt qu'une : que coûte de tenir la pire ?
- Une cavité saline au lieu des réservoirs, un électrolyseur moins cher (millésime 2040) : qu'est-ce qui change de
  place ?
- Calibrer les facteurs de charge (densité de l'air à 4 000 m au Chili, sillage) et essayer d'autres sites
  (`python data/construire_meteo.py sites --telecharger`, compte Copernicus gratuit ; jamais à l'exécution).
