# Cas d'étude POMMES

Des cas d'étude courts construits avec [POMMES](https://git.persee.minesparis.psl.eu/energy-alternatives/pommes),
l'outil open source de planification des systèmes énergétiques du centre PERSEE (MINES Paris – PSL). Chaque cas part
d'une question concrète, y répond avec un modèle qu'on peut relancer, et donne une page où l'on voit le verdict
changer quand on bouge un curseur. Ce sont des cas d'école, pas des prévisions.

Ils accompagnent la formation « Évolution du système électrique dans un contexte de transition énergétique »
(MINES Paris – PSL Executive Education, du 30 novembre au 4 décembre 2026).

| cas | question |
|---|---|
| [`premier_modele/`](premier_modele/) | Premiers pas : un modèle pommes_craft en huit étapes (point de départ du parcours, à faire avant les cas) |
| [`00_prix/`](00_prix/) | Les scénarios de prix horaires : pourquoi divergent-ils ? |
| [`01_contrat/`](01_contrat/) | Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ? (cas méthodologique) |
| [`02_resoudre/`](02_resoudre/) | Résoudre plus vite sans changer la décision : un parc à dimensionner sur plusieurs années météo (cas méthodologique) |
| [`03_simplifications/`](03_simplifications/) | Ce que le modèle ne voit pas : quelle simplification change la réponse ? (cas méthodologique) |
| [`A_batteries/`](A_batteries/) | Batteries : que rapporte l'arbitrage au n-ième GW ? |
| [`B_ve_pilotes/`](B_ve_pilotes/) | VE pilotés : que deviennent les heures à prix bas ? |
| [`C_thermosensibilite/`](C_thermosensibilite/) | Thermosensibilité : que coûte la pointe d'hiver, selon la météo ? |
| [`D_electrolyseur/`](D_electrolyseur/) | Électrolyseur : hybridation, stockage, et que coûte la corrélation horaire de 2030 ? |
| [`E_vapeur/`](E_vapeur/) | Vapeur à 180 °C : tout électrifier, garder le gaz, ou les deux ? |
| [`F_interconnexion/`](F_interconnexion/) | Que vaut une interconnexion France-Espagne ou France-Allemagne ? |
| [`G_mix_100_enr/`](G_mix_100_enr/) | Un mix ~100 % EnR passe-t-il une semaine sans vent ? (vague 2 : point de départ d'un mini-projet) |
| [`H_industrie_co2/`](H_industrie_co2/) | À quel prix du CO₂ l'industrie française change-t-elle de procédé, et qu'est-ce qui se verrouille ? (vague 2 : point de départ d'un mini-projet) |
| [`I_e_kerosene/`](I_e_kerosene/) | e-kérosène en France : l'électricité, les heures ou la règle ? (vague 2 : point de départ d'un mini-projet) |
| [`J_h2_ailleurs/`](J_h2_ailleurs/) | Produire l'hydrogène ou le fer réduit ailleurs dans le monde ? (vague 2 : point de départ d'un mini-projet) |
| [`K_acierie_dri/`](K_acierie_dri/) | Une aciérie DRI qui choisit son gaz heure par heure : que vaut sa flexibilité, que lui retire une rampe ? (vague 2 : point de départ d'un mini-projet) |
| [`L_industrie_flexible/`](L_industrie_flexible/) | Quand l'industrie électrifiée module sa consommation, que deviennent les prix, et que vaut le n-ième GW flexible ? (vague 2 : point de départ d'un mini-projet) |
| [`M_port_shore_power/`](M_port_shore_power/) | Port : jusqu'où électrifier les quais (shore power) ? Ålesund et Mindelo, 2030-2050 (vague 2 : point de départ d'un mini-projet) |
| [`N_data_center/`](N_data_center/) | Un data center sur le réseau : quelles flexibilités, quel raccordement, et que fait le n-ième GW au système ? (vague 2 : point de départ d'un mini-projet) |

Le premier cas du dépôt (Fos-sur-Mer : stockage d'hydrogène et hybridation, octobre 2026) est refait dans le cas D
sur les jeux de prix publiés ; son dossier `cas_fos_h2_stockage/` a été retiré le 11/11/2026 (il reste dans
l'historique git).

Chaque dossier de cas a son `README.md` (reproduire), son `hypotheses.yaml` (valeur, unité, source, statut de chaque
hypothèse), son `notebook.ipynb` exécuté et sa `page.html` autonome.

## Faire un cas : le gabarit

[`_gabarit/`](_gabarit/) est le squelette d'un cas, qui tourne tel quel (`cp -r _gabarit X_nom`) : `card.yaml` (la
carte que lit le site des cas : question, ce qu'on apprend, niveau, durée, pistes de mini-projet, FR/EN),
`hypotheses.yaml` (lu par le modèle), `model.py` (pommes_craft + HiGHS, crochet de contraintes avant le solve),
`grid.py` → `results.json` (30 résolutions au plus), `build_page.py` → `page.html` (autonome, FR/EN), `notebook.ipynb`
(récit en anglais, exécuté). Le contrat de chaque fichier : [`_gabarit/README.md`](_gabarit/README.md). Briques
communes dans `pommes_cases/` : `blocks.py` (une zone au prix exogène ; marché de profondeur finie), `solve.py`
(`solve_with_extra_constraints`), `hypotheses.py`, `card.py` (`python -m pommes_cases.card` → `docs/cartes.json`),
`results.py`, `page.py`. Pour un site (cas D et E) : `blocks.site_model` (plusieurs sites indépendants dans une
résolution, sans délestage gratuit), `blocks.site_costs` (coût annuel de chaque site, ventilé) et
`combustibles.gaz_et_co2` (le gaz et le CO₂ du scénario qui a produit une série de prix). Pour le système français
(cas B et C) : `systeme_fr` (dispatch horaire de la France d'une année cible, parc du TYNDP 2026 NT+ fixé, voisins au
prix horaire ; flotte de voitures électriques naturelle ou pilotée ; voir plus bas). Pour la France et ses voisins
(cas F) : `europe` (multi-nœuds à sept zones ; chaque zone modélisée, au prix exogène ou à flux imposés). Tests :
`python tests/test_cases.py`.

## Les cartes des cas

Chaque cas a une carte (question, modèle, jeux de prix, ce qu'on apprend, niveau, durée, pistes de mini-projet,
FR/EN) : `card.yaml` dans son dossier, ou `docs/cartes/<id>.yaml` tant que le cas n'a pas de dossier au gabarit
(cas 0 et I). `python -m pommes_cases.card` les contrôle et les rassemble dans `docs/cartes.json`, que lisent le
site où les participants choisissent leurs cas et les supports du cours. Vague 1 (0, A à F) : construits avant le
cours ; vague 2 (G à N construits) : points de départ de mini-projets.

## Les prix horaires

Les cas lisent leurs prix dans [`data/prix/`](data/prix/) : sorties officielles du TYNDP 2024 et du TYNDP 2026
NT+ (ENTSO-E & ENTSOG, version provisoire de juin 2026, CC BY 4.0), prix POMMES sur le TYNDP 2026 (2 jeux
d'hypothèses × 17 contextes gaz × demande, 3 météos, 30 pour la France, CC BY 4.0), prix de l'étude fos-sur-mer
(MIT), statistiques des prix observés 2019-2025, et le jeu du papier TYNDP (Girard et al. 2026, CC BY 4.0 ; Parquet
téléchargé au premier appel). FR et voisins (DE, BE, ES, IT, CH, GB).

```python
from pommes_cases.prices import load_prices, net_import_prices
p = load_prices("tyndp2026", "NT+", "FR", 2030)        # polars : hour, year_op, import_price, export_price
NetImport(name="reseau", resource="electricity", **net_import_prices(p))
```

Le lecteur vérifie l'empreinte SHA-256 de chaque fichier (`data/prix/datapackage.json`) et refuse un fichier
modifié. Sources, licences, artefacts et reconstruction : [`data/prix/README.md`](data/prix/README.md).

## Les profils météo

Les cas lisent facteurs de charge et température dans [`data/meteo/`](data/meteo/), aux **mêmes années météo que
leurs prix** :
- **PECD du TYNDP 2026** (ENTSO-E, CC BY 4.0). Il donne les facteurs de charge PV au sol, PV en toiture, éolien
  terrestre et éolien en mer, par zone et par scénario météo (WS). Ces WS sont ceux des prix `tyndp2026` et
  `etage1_tyndp2026`.
- **PECD v4.2** (Copernicus, CC BY 4.0). Il donne la température pondérée par la population des mêmes WS.
- **Couverture.** La France a ses 30 WS en 2030, 2035 et 2040 ; DE, ES et IT ont leurs 30 WS en 2040 (cas G,
  18/11/2026) ; les autres voisins ont les 3 WS pondérés du TYNDP.
- **Cas J.** ERA5 (Copernicus, CC BY 4.0) aux quatre sites du cas, 2015-2024, converti en facteurs de charge.

```python
from pommes_cases.meteo import load_meteo, availability
m = load_meteo("FR", 2035)                   # WS037, comme load_prices("tyndp2026", "NT+", "FR", 2035)
availability(m, "eolien_terrestre")          # hour, year_op, availability
```

Le lecteur refuse un fichier modifié. Les profils météo sont tous dans le dépôt : rien n'est téléchargé à
l'exécution et aucun jeton n'est demandé (seul le jeu de prix `papier_tyndp` se télécharge, au premier appel).
- Sources, licences et artefacts : [`data/meteo/README.md`](data/meteo/README.md).
- Choix et mesures : [`docs/socle_meteo.md`](docs/socle_meteo.md).

## Le système électrique français

Les cas qui dispatchent la France (B, C, L) lisent [`data/systeme/`](data/systeme/) : séries horaires, parc, combustibles,
capacités d'échange, flotte de VE et COP des pompes à chaleur du TYNDP 2026 NT+ (ENTSO-E & ENTSOG, CC BY 4.0), pour 2030,
2035 et 2040 et les trois années météo publiées de chacune (1,9 Mo ; `data/construire_systeme.py` les refait).

```python
from pommes_cases import systeme_fr as S
from pommes_cases.solve import solve_with_extra_constraints
an = S.systeme(2035, "WS037")                                    # demande, facteurs de charge, nucléaire, lacs
ech = S.Echanges.tyndp(2035, {1: S.prix_voisins(2035, "WS037")}, S.PENTE_CALEE)
m = S.france_model("fr", {1: an}, 2035, echanges=ech, valeur_h2=S.VALEUR_H2_CALEE,
                   ve=(S.Flotte.tyndp(2035, pilotee=True), 2035))
lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook({1: an})))
S.bilan(m, lp); S.prix_horaires(lp)
```

Parc fixé (pas d'investissement) : nucléaire (disponibilité hebdomadaire tirée de la production du TYNDP), PV, éolien,
lacs (énergie hebdomadaire), STEP, gaz et fioul, effacements, électrolyseurs qui consomment sous la valeur de
l'hydrogène, délestage au coût de la défaillance ; voisins résumés par leur prix horaire et une pente (€/MWh par GW
échangé), dans la limite des capacités d'échange. Calage sur le TYNDP 2026 NT+ 2035 (3 années météo) : le prix
français du modèle suit celui du TYNDP heure par heure (corrélation 0,95 ; moyenne 49,6 contre 51,5 €/MWh),
l'électrolyse aussi (34,7 contre 33,7 TWh) ; le solde exportateur est plus fort (41 contre 28 TWh). Deux pièges de
pommes (relevés en 0.9.0, toujours là en 0.11.0) y sont contournés : dès qu'un `NetImport` existe, toute ressource
sans `NetImport` à elle s'importe gratuitement ; une contrainte écrite sur un `groupby` de linopy prend une dimension `group` qui se croise avec les
autres si la clé n'est pas nommée.

Le coût d'une année est l'objectif complet : `bilan` donne `cout_systeme_meur` (le coût annualisé de pommes) et
`cout_objectif_meur`, qui y ajoute les primes des paliers d'échange (`primes_echange`) que `exchange_hook` met dans
l'objectif mais que pommes ne compte pas. Une flotte de VE non pilotée a deux profils (`Flotte.profil`) : le profil
« Fixed » du TYNDP, ou la recharge à l'arrivée des mêmes voitures que la flotte pilotée (`recharge_arrivee` : chacune
charge dès qu'elle se branche, à la puissance de sa borne) ; `recharge_fixe` en met plusieurs dans une résolution.
`recharge_peak_hook` rend unique la pointe d'une recharge pilotée (la plus basse à coût minimal). `ajouts=` (avec
`ressources=`) pose des composants en plus dans la zone France : les blocs d'industrie flexible du cas L.

## La France et ses voisins (multi-nœuds)

Le cas F (et tout cas qui a besoin de voisins qui réagissent) lit [`data/europe/`](data/europe/) : la France et ses six
voisins (BE, CH, DE, ES, IT Nord, GB) du TYNDP 2026 NT+, pour 2030, 2035 et 2040 et les trois années météo publiées de
chacune (5 Mo, CC BY 4.0 ; `data/construire_europe.py` les refait et contrôle que le bilan horaire de chaque zone se
referme).

```python
from pommes_cases import europe as E
from pommes_cases.solve import solve_with_extra_constraints
m = E.modele("eu", 2035, ["WS037"])                                 # les sept zones modélisées
lp = solve_with_extra_constraints(m, E.hooks(m))
E.prix_zones(m, lp)                                                 # {zone: {year_op: 8 760 prix}}
E.modele("fr", 2035, ["WS037"], statuts=E.statuts("FR"))            # la France seule, voisins aux prix publiés
E.modele("bat", 2030, ["WS003"], capacites={"FR": {"capacite_batterie": 5000, "capacite_batterie_gwh": 10000}})
```

Chaque zone prend un statut : modélisée (parc du TYNDP, dispatch horaire), au prix exogène (achats et ventes à son prix,
dans la limite des lignes) ou à flux imposés ; les échanges avec le reste de l'Europe sont ceux du TYNDP. Les
électrolyseurs suivent une courbe de demande lue dans les sorties du TYNDP : une valeur unique de l'hydrogène ferait un
plateau de prix dans toutes les zones et effacerait les écarts entre elles. Calage sur les prix publiés (année météo de
plus grand poids) : corrélation horaire 0,87 à 0,94 selon la zone en 2030, 0,80 à 0,91 en 2035 ; en 2040 le TYNDP a des
heures de rareté que le modèle n'a pas (0,46 à 0,87). Option `ve=` : une flotte de VE française de
`systeme_fr` à la place de la recharge du TYNDP (variante multi-nœuds du cas B).

## Installer

Python 3.12 ou 3.13, pip et venv suffisent ; pas besoin de conda ni de solveur commercial (HiGHS est installé par
`highspy`).

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` épingle pommes 0.11.0, pommes_craft 0.6.0, linopy 0.10.1, highspy 1.15.1, pommes-assistant 0.5.3
(avec ses options `[all]` : un seul environnement pour le cours), supplyforge 0.1.5, demandforge 0.2.3 et les briques
dont l'API bouge (pandas 3, polars 2) ; `requirements-lock.txt` est le relevé complet du venv de test (macOS arm64,
Python 3.12, 17/11/2026). Installation à froid (sans cache pip) : 43 s. Les grilles complètes versionnées
(`results.json`) ont été calculées en pommes 0.9.0 ; rejouées en 0.11.0, les grilles rapides redonnent les mêmes
résultats (voir le Journal du 17/11/2026). Sous macOS avec le Python de python.org, lancer une fois
`Install Certificates.command`, sinon les téléchargements de données échouent (`CERTIFICATE_VERIFY_FAILED`).

## Temps de calcul mesurés

Sur un MacBook Pro M3 Max (14 cœurs), HiGHS 1.15.1 par défaut, 8 760 h, pommes 0.11.0 (mesures du 17/11/2026, la
machine faisant aussi d'autres calculs) ; un portable plus modeste ira 2 à 3 fois moins vite. Tailles : celles que
HiGHS annonce avant le présolve. Mesures de 0.9.0 et détail : [`docs/S1_rapport.md`](docs/S1_rapport.md).

| modèle | taille du LP | résolution HiGHS |
|---|---|---|
| un pays (France), dispatch d'une année | 2,1 M lignes | 6 à 9 s |
| idem, avec un stockage à dimensionner | 1,4 à 2,4 M lignes | 12 à 52 s |
| quatre pays interconnectés, parc actuel | 1,4 M lignes | 7 à 9 s |
| quatre pays, 2050 renouvelable, stockage | 1,0 à 1,1 M lignes | 165 à 340 s |
| un site (électrolyseur, chaleur), 2030-2050 | 0,1 à 0,4 M lignes | 0,2 à 158 s (lent dès qu'il y a un stockage d'hydrogène) |
| une zone au prix exogène, batteries (cas A), une série | 0,04 à 0,22 M colonnes | 0,4 à 0,8 s (+ 1 s de construction) |
| idem, 25 séries empilées dans une résolution | 2,4 M colonnes | 61 s |
| un site de vapeur (cas E), cinq configurations | 0,48 M colonnes | 4 à 5 s (17 s le 18/11, machine chargée) |
| un site d'hydrogène sans règle (cas D), six configurations | 0,74 M colonnes | 49 s |
| un site d'hydrogène sous règle horaire (cas D), un site / trois sites | 0,11 / 0,34 M colonnes | 50 à 75 s / 2 à 10 min |
| la France de 2035, parc fixé, une année météo (cas B, C) | 0,35 M colonnes | ≈ 2 s |
| idem, 10 années météo empilées (cas C, avec le terme de pointe) | 3,5 M colonnes | ≈ 40 s |
| une voiture face à 23 à 26 séries de prix empilées (cas B) | 1,6 à 1,8 M colonnes | 12 à 13 s |
| la France de 2035, 3 années météo, flotte pilotée ou deux recharges non pilotées (cas B) | 1,1 à 2,1 M colonnes | 6 à 17 s |
| la France et six voisins, 2035, une année météo (cas F) | 3,2 M colonnes | 25 à 35 s (≈ 5 Go de mémoire) |
| idem, 3 années météo empilées (cas F) | 9,6 M colonnes | 100 à 190 s (≈ 12 Go de mémoire) |
| la France seule face aux prix de ses voisins, 1 ou 3 années météo (cas F) | 1,7 ou 5,2 M colonnes | 3 à 27 s |
| la France de 2035, 3 années météo, 0 à 12 GW d'industrie ruban ou flexible (cas L) | 1,1 à 1,2 M colonnes | 6 à 9 s |
| l'industrie française au pas annuel 2015-2050 (cas H, pommes-industry), une variante / 7 empilées | 34 000 / 238 000 variables | ≈ 5 s / 76 s (dont 27 s de construction) |
| un site autonome PV, éolien, batteries, électrolyseur, réservoirs (cas J), un site / quatre sites | 0,11 / 0,46 M colonnes | 55 à 65 s / 130 à 430 s (sept en parallèle ; 1 000 s avec le four à fer modulable) |

Par rapport à pommes 0.9.0, le même problème a 14 à 73 % de lignes en moins et se résout aussi vite ou plus vite,
sauf les sites d'hydrogène sous règle RFNBO, où le simplexe de HiGHS ralentit (cas D, grille rapide 278 s contre
161 s, même machine, l'une après l'autre). Le modèle 100 % renouvelable à quatre pays reste du même ordre (165 et
311 s contre 190 et 274 s, mesurés de même).

## Archive 2025

[`legacy_tp2025/`](legacy_tp2025/) reprend les neuf notebooks de
[tp-pommes](https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/tp-pommes) (édition 2025 du
cours), remis en marche avec l'environnement ci-dessus : les neuf tournent, en pommes 0.11.0 depuis le 17/11/2026,
avec les mêmes sorties qu'en 0.9.0 (le neuvième, cas J, sans jeton depuis le socle météo du 11/11/2026). Ce sont des
points de départ, pas des cas : leurs erreurs connues sont listées dans `docs/S1_rapport.md` et corrigées dans les
cas.

## Tranché

- 09/11/2026 — Pas de CI pour ce dépôt : module CI/CD désactivé dans les réglages du projet GitLab. Les tests
  se lancent en local ; le site se publie par la CI Pages du dépôt pommes. `.gitlab-ci.yml`
  reste en garde-fou, au cas où le module serait rallumé (l'Auto DevOps du groupe reviendrait sans lui).
- 11/11/2026 — Cas E : le site paie le CO₂ au prix de l'ETS2 (45 €/t) ; celui du SEQE et un CO₂ nul restent des
  variantes.
- 11/11/2026 — Cas D : convention du PPA retenue (prix au plus haut du coût complet et de la valeur de marché, surplus
  revendu au prix horaire, volume plafonné à deux fois la consommation de l'électrolyseur).
- 11/11/2026 — `cas_fos_h2_stockage/` supprimé : refait dans le cas D.
- 11/11/2026 — Socle météo : facteurs de charge PV, éolien terrestre et en mer par zone tirés du PECD 2026
  (paquet TYNDP 2026, CC BY 4.0), aux mêmes années climatiques (WS) que les prix tyndp2026 et etage1 ; température
  par WS tirée du PECD v4.2 (C3S) ; le WS par défaut d'un cas est celui de son prix.
- 11/11/2026 — Extrait météo versionné : France aux 30 WS (2030, 2035, 2040) et aux 3 WS pondérés en 2050 ; DE, BE,
  ES, IT, CH, GB aux 3 WS pondérés ; facteurs de charge arrondis à 1e-3, budget ≤ 15 Mo.
- 11/11/2026 — Prix tyndp2024 et fos_sur_mer : prix seuls ; un cas qui les croise avec des facteurs de charge
  imprime « météo des prix ≠ météo des facteurs de charge ». Pas de PECD du TYNDP 2024.
- 11/11/2026 — Cas J : renewables.ninja abandonné ; ERA5 point horaire téléchargé une fois par le script de
  préparation (CDS), 2015-2024 pour les 4 sites, 2015 par défaut ; PV par pvlib, éolien par une courbe de puissance
  publique.
- 11/11/2026 — Les cas D, E (S4), B, C (S5) et F (S6) attendent le socle météo.
- 12/11/2026 — Cas B : le mix N03 corrigé reste sur la page, présenté comme un ordre de grandeur (disponibilité du
  nucléaire et demande de 2050 non calées sur RTE).
- 12/11/2026 — Cas B et C : calage des échanges de `pommes_cases.systeme_fr` accepté (pente 0,25 €/MWh par GW, valeur de
  l'hydrogène 60 €/MWh ; solde exportateur 41 contre 28 TWh dans le TYNDP 2035).
- 12/11/2026 — Cas C : les voisins gardent le même prix pour les 30 hivers ; avec la France isolée, les deux bornes
  suffisent pour le cours.
- 23/11/2026 — Cas C : plafond de 63 résolutions au lieu de 30 (levier S), par `write_results(..., max_solves=…)` ;
  les autres cas gardent 30.
- 18/11/2026 — Pousser (boucle H ↔ L, S13) : oui (« on peut push ») ; `ff52c97`, `58c297a`, `686ffbc`, `371f0c1` poussés
  le 18/11 sur `origin/main`.

## Journal

- 05/11/2026 — Socle de l'environnement : `requirements.txt` épinglé (pommes 0.9.0) et testé dans un venv neuf ;
  les notebooks de tp-pommes copiés dans `legacy_tp2025/`, exécutés sous HiGHS (3 correctifs pour polars 2 et
  les données de supplyforge) ; temps et tailles mesurés ; un notebook exécuté hors réseau. Rapport :
  `docs/S1_rapport.md`.
- 06/11/2026 — Brique « prix » et cas 0. `pommes_cases/prices.py` : `load_prices(jeu, scenario, zone, annee,
  meteo)` renvoie le prix horaire au format de `NetImport` et refuse un fichier dont la SHA-256 diffère du
  datapackage. `data/prix/` : quatre jeux en Parquet long (TYNDP 2024 officiel, TYNDP 2026 NT+ officiel, POMMES
  sur le TYNDP 2026 version 2026.10.1-draft, fos-sur-mer), FR + DE, BE, ES, IT, CH, GB, 13 Mo en tout, avec
  `scenarios.csv`, `datapackage.json` (source, licence, attribution, empreinte) et le script qui les refait
  (`data/construire_prix.py`) ; les prix observés 2019-2025 ne sont publiés qu'en statistiques annuelles.
  Extrait TYNDP 2024 contrôlé contre une lecture indépendante des mêmes classeurs (écart ≤ 0,005 €/MWh). Cas
  [`00_prix/`](00_prix/) : notebook exécuté hors ligne, figure « les jeux de prix divergent » (FR/EN), artefacts
  de chaque jeu. Tests : `python tests/test_prices.py`.
- 06/11/2026 — Gabarit de cas et cas A. [`_gabarit/`](_gabarit/) : squelette d'un cas qui tourne tel quel (carte,
  hypothèses lues par le modèle, modèle pommes_craft + HiGHS, grille de 30 résolutions au plus, page autonome FR/EN,
  notebook) et son contrat (`_gabarit/README.md`). `pommes_cases/` gagne `blocks.py` (une zone au prix exogène,
  plusieurs séries par résolution ; marché de profondeur finie en paliers), `solve.py`
  (`solve_with_extra_constraints` : crochet avant le solve), `hypotheses.py`, `card.py` (`docs/cartes.json`, pour le
  site des cas), `results.py`, `page.py` ; `prices.CENTRAL` (série de référence de chaque jeu, reprise de
  `00_prix`). Cas [`A_batteries/`](A_batteries/) : revenu d'arbitrage d'une batterie de 1, 2 ou 4 h en France sous
  les 293 séries françaises 2030 et 2040 des quatre jeux, avec et sans les heures au plafond, face au coût annuel
  (TYNDP 2024 millésime 2030, ou prix BNEF 2025) ; le n-ième GW par un marché de profondeur finie (pente non
  calibrée, laissée au lecteur). Notebook exécuté, figures FR/EN, page. Tests : `python tests/test_cases.py`
  (dont une valeur analytique). Piège de pommes 0.9.0 relevé : sans composant `LoadShedding`, le délestage est
  gratuit et illimité.

- 07/11/2026 — Cartes de tous les cas. `docs/cartes/` : cartes du cas 0 et des cas B à J (B à F en construction,
  G à J en vague 2, « à construire en mini-projet »), écrites avant les cas eux-mêmes : la session qui construit un
  cas déplace sa carte dans son dossier (`card.yaml`) et la met à jour. `pommes_cases/card.py` lit les deux
  emplacements (la carte du dossier l'emporte) et accepte trois champs facultatifs : `vague` (1 ou 2), `prix` (les
  jeux de prix du cas) et `point_de_depart` ; `_gabarit/card.yaml` les documente ; la carte A gagne `vague` et
  `prix`. `docs/cartes.json` régénéré (11 cartes).
- 09/11/2026 — Pipeline GitLab coupé. Faute de `.gitlab-ci.yml`, l'Auto DevOps du groupe lançait build, test et
  code_quality, qu'aucun runner ne prenait (pipeline #2287 en échec, `stuck_pending_no_matching_runners`).
  `.gitlab-ci.yml` n'en crée plus aucun et garde un job `test` prêt, éteint : le seul runner du groupe est une
  machine de calcul réservée à d'autres travaux. Les tests passent en local (8, venv neuf sur `requirements.txt`).
- 11/11/2026 — Socle météo. Rapport : [`docs/socle_meteo.md`](docs/socle_meteo.md).
  - **`data/meteo/pecd2026.parquet`** (7,8 Mo, 165 séries). Facteurs de charge du PECD du TYNDP 2026 et
    température du PECD v4.2, aux WS des prix. Contrôlé contre les CSV de l'ENTSO-E, à l'arrondi de 1e-3 près.
  - **`data/meteo/sites_era5.parquet`** (2 Mo). ERA5 aux 4 sites du cas J, 2015-2024, téléchargé une fois par
    la CDS. PV par pvlib ; éolien par la courbe de la turbine de référence IEA 3,4 MW (Apache-2.0).
  - **`data/construire_meteo.py`** refait les deux jeux, aux mêmes SHA-256.
  - **`pommes_cases/meteo.py`** : `load_meteo`, `load_site`, `ws_poids`, `meteo_des_prix`, `availability`.
    Le contrôle SHA-256 est désormais commun aux prix et à la météo (`pommes_cases/_donnees.py`).
  - **Tests** : `tests/test_meteo.py`.
  - **Cas J** : le notebook de 2025 tourne sans jeton (renewables.ninja abandonné).
  - **Cartes** C, D, E, G et J mises à jour.

- 11/11/2026 — Cas E et D, et le cas Fos-sur-Mer repassé sur les jeux publiés.
  - **Briques de site** : `pommes_cases.blocks.site_model` (plusieurs sites indépendants dans une résolution, chaque
    ressource sans délestage ni écrêtement gratuits), `blocks.site_costs` (coût annuel ventilé de chaque site),
    `pommes_cases.combustibles.gaz_et_co2` (gaz et CO₂ du scénario qui a produit une série de prix : TYNDP 2024 pour
    TYNDP 2024 et fos-sur-mer, TYNDP 2026 NT+ pour TYNDP 2026 et POMMES, gaz du contexte « gXX »).
  - **Cas [`E_vapeur/`](E_vapeur/)** : remplacer une chaudière à gaz en fin de vie (vapeur à 180 °C, usine archétype)
    par une chaudière électrique, avec ou sans stockage de chaleur, ou un hybride ; coûts DEA 2026 et ADEME (PEPS5).
    CO₂ au prix de l'ETS2 (45 €/t, décision du 11/11/2026 ; en variante, celui du SEQE ou rien). 19 résolutions,
    346 sites, 9 min. L'hybride gagne partout ; au CO₂ de l'ETS2, le gaz bat le tout électrique en 2030 sous les
    quatre jeux, et l'électrique gagne dans 13 séries sur 28 en 2040 ; au CO₂ du SEQE, l'électrique fait jeu égal en
    2030 sous le TYNDP 2026 ; quand le gaz monte, l'électricité monte aussi (0,8 € par € de gaz en 2030).
  - **Cas [`D_electrolyseur/`](D_electrolyseur/)** : électrolyseur, réservoirs ou cavité saline, reformeur en appoint,
    PPA PV et éolien, et la règle RFNBO du règlement délégué (UE) 2023/1184 (relu dans le texte officiel) écrite comme
    contrainte avant le solve : corrélation mensuelle ou horaire, clause de prix bas, 100 % ou 42 % renouvelable. Coûts
    du TYNDP 2024. 22 résolutions, 96 sites, 23 min sur 6 cœurs (`--workers`). En 2030 le reformeur gagne partout ;
    l'horaire coûte 0,16 à 0,30 €/kg de plus que le mensuel (et 0,51 €/kg dans une autre année météo) ; en 2040, au
    CO₂ du TYNDP 2026, l'électrolyseur avec cavité devient le moins cher.
  - **`cas_fos_h2_stockage/`** : supprimé (décision du 11/11/2026 ; prix exclus du cours, résultats d'une modélisation
    hors dépôt, dépendance à un module extérieur) ; ses deux questions sont refaites dans le cas D.
  - **Cartes** D et E déplacées dans leur dossier et mises à jour ; `docs/cartes.json` régénéré.
  - **Tests** : valeurs analytiques des cas E (chaudières seules à prix constant) et D (reformeur ; la règle horaire
    ne coûte jamais moins que la mensuelle), ≈ 4 min en tout.

- 12/11/2026 — Cas B et C, et la brique « système français ».
  - **`data/systeme/`** (1,9 Mo) et **`data/construire_systeme.py`** : séries horaires, parc, combustibles, capacités
    d'échange, flotte de VE et COP des PAC du TYNDP 2026 NT+ (2030, 2035, 2040 ; 3 WS publiés chacune).
  - **`pommes_cases/systeme_fr.py`** : dispatch de la France à parc fixé, voisins au prix horaire et en paliers, lacs
    hebdomadaires, électrolyseurs, flotte de VE naturelle ou pilotée (`Flotte`, `add_ev`, `price_taker_model`) ; calé
    sur le TYNDP (corrélation horaire du prix 0,95).
  - **Cas [`B_ve_pilotes/`](B_ve_pilotes/)** : une voiture face aux 293 séries publiées (le pilotage fait gagner 44 à
    97 € par an sous les séries centrales), puis 0 à 33 millions de voitures dans la France de 2035 (les heures sous
    10 €/MWh passent de ≈ 600 à ≈ 300 avec les 16,6 millions pilotées du TYNDP, 70 à 140 avec 33 millions ; le gain par
    voiture baisse peu, de 54 à 47 €), et le mix N03 de RTE corrigé (51 GW de nucléaire, 43 + 22 GW d'éolien ; le
    notebook de 2025 avait 39 GW et l'éolien de N2). 28 résolutions, ≈ 7 min.
  - **Cas [`C_thermosensibilite/`](C_thermosensibilite/)** : la France de 2035 sur les 30 années météo du TYNDP 2026,
    demande reconstruite par une régression sur la température (R² 0,95) ; 25 à 100 % du chauffage fossile de 2023 en
    PAC au COP horaire du TYNDP : la pointe coûte de 2,9 à 13,1 Md€/an selon l'hiver pour 100 % (64 à 168 €/MWh de PAC).
    Le « 68 contre 56 TWh » de 2025 est tranché par la source : 169 / 3 = 56, mais la chaleur vaut 0,93 × 169 et le COP
    tombe à 2,3 par grand froid (44 à 81 TWh selon l'hiver). 18 résolutions, ≈ 9 min.
  - **Cartes** B et C déplacées dans leur dossier et mises à jour ; `docs/cartes.json` régénéré.
  - **Tests** : à prix constant, piloter ne rapporte rien ; la demande reconstruite retrouve celle du TYNDP ; les lacs
    respectent leur énergie hebdomadaire.

- 17/11/2026 — Montée en pommes 0.11.0, pommes_craft 0.6.0 et linopy 0.10.1, avec pommes-assistant 0.5.2 dans le même
  venv (décision du 17/11/2026, `CONCEPTION_PARCOURS.md`).
  - **Environnement** : `requirements.txt` et `requirements-lock.txt` refaits dans un venv neuf (43 s à froid, `pip
    check` propre) ; Python 3.12 au moins ; highspy reste en 1.15.1.
  - **Code** : `solve.py` suit `run()` de craft 0.6.0 (`build_pommes_parameters`, puis `pommes.solve_model` : plus de
    bannière HiGHS, journal dans un fichier). Les productions nettes et les émissions sont devenues des expressions :
    elles ne sont plus dans `lp.variables`, mais `lp.solution` les recalcule sous les mêmes noms, et aucune lecture
    de résultat ne change. `pommes_cases` tait les `LinopySemanticsWarning` de linopy 0.10. Le crochet RFNBO du cas D
    sélectionne avec `drop=True`.
  - **Grilles rapides de A à E**, rejouées et comparées, sur le même code, à pommes 0.9.0 et aux `results.json` :
    mêmes résultats (écart relatif ≤ 1,5e-5 ; D et E identiques à 1e-6). Seules bougent des grandeurs de dispatch
    non uniques, qui varient déjà entre deux calculs 0.9.0 : l'écrêtement, la pointe de recharge de la flotte
    pilotée (B, 52 à 54 GW selon le calcul), la pointe horaire délestée d'un hiver (C, 72,4 contre 75,6 GW pour
    WS060, à coût et énergie délestée identiques). Le coût de la pointe du cas C en dépend de ± 2,6 % : à revoir en
    S8. `results.json`, pages et cartes ne sont pas recalculés.
  - **Taille et temps** : le même LP a 14 à 73 % de lignes en moins. Il se résout aussi vite ou plus vite, sauf les
    sites sous règle RFNBO du cas D (≈ 1,7 fois plus lents). Tableau des temps remesuré.
  - **Notebooks** des cas 0, A à E et du gabarit réexécutés. Les neuf notebooks 2025 tournent avec les mêmes sorties ;
    ils taisent eux aussi les avertissements de linopy, et `run_notebooks.py` remet le journal HiGHS sur la sortie du
    noyau pour son relevé.
  - **Pièges revérifiés en 0.11** : délestage gratuit sans `LoadShedding` ; import gratuit d'une ressource sans
    `NetImport` ; `NetImport` unique ; pas de `before_solve=`. Un message à l'équipe pommes est rédigé, hors
    dépôt ; il n'est pas envoyé.
  - **Tests** : 19/19.

- 17/11/2026 — Cas F (interconnexions) et la brique multi-nœuds.
  - **`data/europe/`** (5 Mo) et **`data/construire_europe.py`** : la France et ses six voisins (BE, CH, DE, ES, IT Nord,
    GB) du TYNDP 2026 NT+, 2030, 2035 et 2040, 3 WS chacune : séries horaires, flux entre zones, parc (centrales une par
    une, effacements par bande, courbe de demande des électrolyseurs lue dans les sorties), échanges avec le reste de
    l'Europe. Le constructeur vérifie que le bilan horaire de chaque zone se referme.
  - **`pommes_cases/europe.py`** : modèle multi-nœuds pommes_craft (zones liées par des `Link` / `TransportTechnology`),
    chaque zone modélisée, au prix exogène ou à flux imposés ; lacs hebdomadaires ; `prix_zones`, `flux`,
    `rente_par_mw`, `bilan_zones` ; option `capacites=` (x GW de batteries en France, pour la pente `s` du cas A) et
    `ve=` (flotte de `systeme_fr`). Calage sur les prix publiés : corrélation horaire 0,87-0,94 en 2030, 0,80-0,91 en 2035,
    0,46-0,87 en 2040 (le TYNDP 2040 a des heures de rareté que le modèle n'a pas).
  - **Cas [`F_interconnexion/`](F_interconnexion/)** : la rente de congestion sur 166 séries publiées par frontière ; le
    multi-nœuds à sept zones contre la France seule (voisins aux prix du multi-nœuds, ou aux prix publiés) et un modèle à
    trois zones, −2,2 à +6 GW sur FR-ES et FR-DE en 2035. Le premier GW : 164 M€/an (multi-nœuds) contre 181 (France
    seule) ; +6 GW sur FR-ES : 626 contre 1 033, le prix espagnol passant de 52 à 45 €/MWh ; les trois derniers GW y
    rapportent 75 M€/an chacun, sous le coût de la ligne (85, golfe de Gascogne annualisé). Retirer le golfe de Gascogne
    coûterait 521 M€/an en 2035. 30 résolutions, 28 min ; notebook exécuté, page FR/EN, figures FR/EN ; carte déplacée
    dans le dossier et mise à jour, `docs/cartes.json` régénéré.
  - **Voisins du jeu POMMES (étage 1)** : les 3 contextes de gaz suffisent au cas F (la rente suit le gaz régulièrement
    entre eux) ; les 14 autres contextes (≈ 27 Mo) ne sont pas ajoutés.
  - **Cas B** : variante multi-nœuds (`B_ve_pilotes/multi_noeuds.py`, hors grille et page) : avec des voisins modélisés,
    les heures bon marché fondent plus vite (115 contre 301 heures sous 10 €/MWh pour 16,6 millions de voitures pilotées)
    et le gain par voiture baisse de ≈ 15 % (43 contre 52 €).
  - **Tests** : la rente par MW sur une valeur analytique ; la France seule au prix du multi-nœuds retrouve le même prix
    français, et +1 GW y rapporte entre le gain du multi-nœuds et le premier ordre (convexité).
- 17/11/2026 — Jeux de prix.
  - **`papier_tyndp`** rejoint `data/prix/` sous CC BY 4.0 (attribution « Girard et al. 2026 », article en
    préparation) : prix POMMES sur le TYNDP 2026 NT+, 1 897 séries, 7 zones, 2030-2040 ; scénarios décrits dans
    `data/prix/scenarios.csv`. Le cas 0 ne le montre pas (`analyse.jeux(locaux=True)` l'ajoute). Le Parquet (11 Mo)
    est hébergé sur le cloud des Mines, hors de l'historique git : le lecteur le télécharge au premier appel
    (`telechargement` dans le datapackage) et contrôle sa SHA-256.
  - **Prix day-ahead observés** : les séries horaires restent hors du dépôt. Les prix day-ahead ne sont pas dans la
    liste des données d'ENTSO-E réutilisables librement et les bourses en réservent la diffusion ; seules les
    statistiques dérivées sont publiées (`historique_stats.csv`). `data/telecharger_historique.py` les télécharge
    avec le jeton ENTSO-E de chacun, pour son usage, dans `data/prix_locaux/` (ignoré par git).
  - `ecrire_jeu` encode la colonne `hour` en `DELTA_BINARY_PACKED` (le Parquet du papier : 23,7 → 11,1 Mo).
- 17/11/2026 — Relecture critique des cas 0, A, B, C, D, E, F (S8). Rapport : [`docs/S8_relecture.md`](docs/S8_relecture.md),
  classé bloquant / à corriger / suggestion, avec l'ordre de reprise proposé.
  - **Vérifié** : depuis un clone neuf, installation 35 s, tests 24/24, grilles rapides de A à F (16 s à 5 min), gabarit
    tel quel ; les chiffres des pages, README et notebooks sont ceux de `results.json` ; rien d'interne dans l'arbre.
  - **Corrigé** (textes, statuts, légendes, un compteur, un défaut) : `price_stats.h_au_max` compte les heures à 1 €/MWh
    du maximum (il sous-comptait) ; plafonds et planchers réels de chaque jeu dans `data/prix/` (le TYNDP 2026 n'a pas
    de plafond fixe ; CH à −0,01 €/MWh) ; cas 0 (attribution causale du notebook, carte), A (le point NREL est un
    investissement NREL annualisé aux paramètres du TYNDP ; France seule 0,3-0,6 en médiane ; `year_dec` lu dans
    `duree_vie`), B et C (capacités d'échange 22,0 / 27,6 GW, celles que lit le modèle ; B : la recharge « naturelle »
    est le profil Fixed du TYNDP, pic à 13 h), E (1,25 MW ; 346 sites ; l'ETS2 est un seuil de déclenchement ;
    l'hybride gagne par construction ; accises et HTA dans les limites), F (83 séries par frontière ; rente au premier
    ordre ; « à 15 % près » ; figure des rentes non tronquée). Pages, figures et notebooks touchés reconstruits.
  - **Non corrigé, à reprendre** (grilles à relancer) : D (PV et éolien du PPA sans `must_run`, valeur du stockage
    portée par les heures à 3 000 €/MWh, 2040 non RFNBO), C (puissance manquante non unique, COP compté deux fois,
    « coût de la pointe » surtout de l'énergie), F (annualisation et combustibles non testés), A (n-ième GW avec les
    heures au plafond), B (recharge naturelle d'une autre flotte, primes d'échange hors du gain), 0 (section
    « Pourquoi »). Les six `results.json` ont été calculés sur un arbre modifié : à relancer sur un commit propre, avec
    les versions dans `meta` et dans les pieds de page.
- 17/11/2026 — Reprise du cas D après la relecture S8 (grille sur `2d297e3`, arbre propre ; page sur `f724d01`) :
  - **PPA imposé** : PV et éolien du contrat en `must_run=1.0` (pommes écrit production = capacité × disponibilité) ;
    le site achète toute la production, le plafond de 2 × porte sur l'énergie disponible (vérifié dans le test du cas
    et le notebook) ; frais de 10 €/MW/an pour choisir le plus petit PPA sous la règle mensuelle. Sans règle et
    mensuel inchangés ; horaire +0,01 à +0,07 €/kg : 0,24 à 0,31 €/kg de plus que le mensuel (5,0 à 6,8 %).
  - **Sensibilités** : plafond du PPA 1,5 / 2 / 3 × (surcoût de l'horaire 0,43-0,60 / 0,24-0,31 / 0,10-0,16 €/kg) ;
    prix écrêtés à 300 €/MWh (la cavité ne vaut plus rien en 2030 sous fos-sur-mer ; en 2040, 0,84-1,41 €/kg au lieu
    de 0,88-1,80, les réservoirs presque rien).
  - **2040** : horaire avec cavité ajouté ; l'électrolyseur le moins cher sans règle est au réseau (non RFNBO), le
    RFNBO horaire avec cavité coûte 2,6-2,9 €/kg sous le CO₂ du TYNDP 2026, sous le reformeur (4,4).
  - **RED III** relue dans le texte officiel (art. 22 bis) : 42 % en 2030, 60 % en 2040, lues dans `hypotheses.yaml` ;
    PCI de l'hydrogène (annexe III de la directive 2018/2001) et facteur du gaz (GIEC 2006, tableaux 2.2-2.3) vérifiés.
  - Grille de 30 résolutions (21 min 30 sur 6 cœurs), versions de pommes et pommes_craft dans `meta` et au pied de la
    page ; page (sections par année et part RED III, sensibilités, limites), figures, notebook, carte, README.
- 17/11/2026 — Reprise du cas C après la relecture S8 (code et grille sur `36fbddf`, arbre propre) :
  - **Puissance manquante unique** : `systeme_fr.peak_hook` (z ≥ délestage de chaque heure, ε = 0,01 €/MW dans
    l'objectif) ; mesurée contre une TAC à investir (`systeme_fr.tac_hook`, gardée pour les mini-projets) : WS042 et
    WS060 résolus quatre fois donnent 55,0 / 53,5 GW à chaque fois, coût identique à 1e-3 M€ (sans crochet : 68,0 /
    66,5 puis 68,0 / 63,4 GW). Test ajouté (deux graines HiGHS). Brique compatible avec B (tests verts).
  - **COP compté une fois** : la chaleur des PAC suit les degrés-heures seuls ; les pentes sous 5 et 0 °C (électriques)
    restent dans la demande native. Pointe des PAC 28-63 → 26-52 GW, électricité 45-75 TWh (moyenne 55,7).
  - **« Surcoût pour le système électrique »** séparé énergie / puissance, combustible évité en regard : tout le
    fossile en PAC coûte 3,0 à 10,9 Md€/an (méd. 5,9 ; avant « coût de la pointe » 2,9-13,1, méd. 6,5), 76 % d'énergie ;
    capacité ferme manquante 0-52 GW (méd. 26 ; avant 0-73, méd. 35) ; 64-146 €/MWh de PAC (avant 64-168) ; gaz et
    fioul évités 12,0 Md€/an, au-dessus du surcoût dans les 30 hivers.
  - Validation croisée de la régression (R² 0,960-0,973), extrapolation sous −4,1 °C dite ; hypothèses lues (pente des
    échanges, valeur de l'hydrogène, parts, seuils), « hiver » défini, `tac_variable` et combustible évité sourcés ;
    limites sur la page et dans le README ; versions dans `meta` lues par le pied de page ; figures, notebook, carte.
  - Sensibilités (grille de 27 résolutions sur `ed854ca`) : COP 1,9 à −10 °C, chaudières à 0,85, tertiaire à 64 TWh
    (30 années météo chacune) et TAC ± 30 % : surcoût médian 5,2 à 6,4 Md€/an (cas 5,9) ; section 4 de la page.
- 17/11/2026 — Reprise du cas F après la relecture S8 (code `7086dda` ; grille, calage et gaz calculés sur arbre propre,
  `e2ddb96`, `cca3bcd`, `a84c680`) :
  - **Annualisation sourcée et testée** : 4 % réel (ENTSO-E, *4th CBA Guideline*, 2024, p. 26), 40 ans (l'ENTSO-E
    évalue sur 25 ans ; durée réelle « plutôt vers 40 ans »), exploitation 1 % (fourchette 0,7-2,2 % du TYNDP 2024) ;
    curseurs taux 3-8 % et durée 25-50 ans sur la page : de 69 à 146 k€/MW/an, les séries FR-DE 2035 qui paient la ligne
    passent de 28 à 4 sur 30 (24 au défaut). « Le gain d'une seule année, 2035, comparé à une annuité » dit partout.
  - **Trois prix du gaz** (`combustibles.py`, +1 et +6 GW FR-ES au gaz 15, 30,3, 65 sur WS037) : le gain va de 0,84 à
    1,21 fois celui du gaz du TYNDP ; le rapport multi-nœuds / France seule reste 0,61-0,63 à +6 GW. Le verdict « la
    ligne paie » dépend du gaz et de l'annualisation ; le message du cas (le prix exogène surestime les gigawatts
    suivants) tient.
  - **Rente ≠ gain** : gain = Δrente + consommateurs + producteurs (`grid.partage`). FR-ES +6 GW : gain 626 M€/an, rente
    sur la frontière −296, consommateurs +3 873, producteurs −3 093 ; FR-DE +6 GW : le prix français monte, ses
    consommateurs paient 1,0 Md€/an de plus. Carte reformulée, figure `partage`.
  - **Calage** sur les trois années météo de 2030, 2035 et 2040, avec bilan d'énergie : 2035 FR-ES −2 %, FR-DE +32 %
    (≈ 5 TWh d'export français de trop), thermique DE 19,7 contre 40,8 TWh et ES 1,7 contre 11,7 ; 2040 non reproduit.
  - Hypothèses lues (gaz, CO₂, capacités FR-ES et FR-DE, rendements STEP et batterie, `hurdle`, retrait lu dans
    `gascogne_mw` ; `europe.modele` prend rendements et `hurdle` en paramètres, défauts inchangés) ou étiquetées « lu
    dans data/europe » et contrôlées par un test ; versions de pommes et pommes_craft dans `meta`, lues par le pied de
    page ; limites (sécurité d'approvisionnement, réserves, renforcements internes, pertes, flux non uniques, mémoire)
    sur la page, dans le README et le notebook. Gains de la grille inchangés.
- 17/11/2026 — Cas K (vague 2, point de départ d'un mini-projet) : [`K_acierie_dri/`](K_acierie_dri/), une aciérie
  DRI-EAF archétype de 2 Mt/an en ruban dont le four de réduction choisit heure par heure entre hydrogène (électrolyseur
  du site, taille fixée ou optimisée, réservoir en option), gaz, et gaz avec captage (consommations reprises de
  Benavides 2024, Zang 2023, Duarte 2010) ; rampe sur le changement de mélange balayée (figé, une semaine, un jour,
  six heures, libre), ajoutée par un crochet avant le solve ; quatre jeux de prix, 2030 et 2040, CO₂ du scénario, 0
  ou 150 €/t. Grille de 26 résolutions (304 sites), page, notebook, carte, test analytique.
- 18/11/2026 — Reprise des cas A et B après la relecture S8 (`docs/S8_relecture.md`, points barrés). Grilles relancées
  dans un arbre propre au commit du code (A : 30 résolutions, 16 min ; B : 28, 7 min), versions dans `meta`, lues par
  les pieds de page.
  - **A** : le n-ième GW est calculé avec et sans les heures au plafond, dans les mêmes résolutions. Au coût Europe
    2025, la flotte rentable du TYNDP 2024 passe de 8 GW à 3 GW sans ses deux heures au plafond (pommes en construit
    3,0) ; au coût NREL, celle de fos-sur-mer de 24 GW à rien. Les deux tailles sont sur la page (bascule), dans le
    README et le notebook. Facteurs BNEF et NREL calculés depuis les hypothèses ; `plafond` et les trois entrées de la
    calibration lus ; calibration relancée en entier (valeurs identiques, empreintes et versions dans `meta`). Coût
    relu à la source : le document du TYNDP 2024 donne 716 €/kW pour 4 h, 30 ans et 17 912 €/MW/an (et non 650), soit
    36,2 contre 34,8 €/kW/an pour 2 h. Limites sur la page : une année tenue 25 ans, l'usure (360 à 460 cycles),
    les taux de 7 % (46,5) et la durée de 15 ans (48,7), la prévision parfaite ; « part des séries du plan », pas une
    probabilité.
  - **B** : la recharge pilotée est comparée à deux références de même énergie, la recharge à l'arrivée des mêmes
    voitures (`systeme_fr.recharge_arrivee`, pic à 17 h, solution admissible du pilotage) et le profil Fixed du TYNDP
    (pic à 13 h, une autre flotte). Le coût est l'objectif complet (primes d'échange comprises,
    `systeme_fr.primes_echange`). Contre le profil du TYNDP, de 8 à 33 millions de voitures, la valeur pour le
    système passe de 51 à 44 € (−13 %) et l'économie sur la facture de 49 à 36 € (−26 %). Contre la recharge à
    l'arrivée, le parc de 2035 déleste dès 16,6 millions de voitures : 131 €, dont 40 € de défaillance évitée. Pointe
    minimale à coût optimal (`recharge_peak_hook`, 48 GW). Le gain suit le niveau des prix, la part économisée leur
    forme. Hypothèses lues (pente, hydrogène, rendements, tailles), limites sur la page.
- 18/11/2026 — Reprise des cas 0 et E après la relecture S8 (`docs/S8_relecture.md`, points barrés).
  - **0** : section « Pourquoi » (notebook, page, README, figure `pourquoi_{fr,en}.png`), sans optimisation : des séries
    publiées qui ne diffèrent que par un levier. Prix moyen français : météo 38-64 €/MWh en 2030, 16-72 en 2040 ; gaz
    de 15 à 65 €/MWh 38 → 79 (2030), 31 → 55 (2040) ; demande ±7,5 % 27 → 79 et 19 → 79 (asymétrique : +7,5 % crée 27 h
    de défaillance) ; trajectoire PPE contre TYNDP −10 et −4 ; modèle à hypothèses et météo égales 1,6 et 21 €/MWh
    (TYNDP 2026 65,3 contre POMMES 44,0 en 2040) ; les 42 heures ≥ 1 000 €/MWh du TYNDP 2024 NT 2040 font 11,6 €/MWh de
    sa moyenne et σ 176 → 47. Paliers de 2030 : 84,4 contre 90,9 €/MWh, gaz + CO₂ 16 % plus cher au TYNDP 2026,
    rendements implicites 0,55 et 0,60 ; nucléaire 15,63 commun au TYNDP 2026 et à POMMES. `00_prix/hypotheses.yaml`
    (lu par `analyse.py`, testé contre le cas D et `data/europe`). Datapackage : licences TYNDP relues (`licence_url`,
    `licence_releve`), fuseaux, version du TYNDP 2024, `traitements` et `conditions` de `historique_stats` ;
    `data/prix/README.md` dit jeu par jeu ce qui se refait. Page : sélecteur non collant sous 520 px, pied sans
    redondance.
  - **E** : variante « réseau et taxes » (TURPE 7 HTA par plage et part puissance, deux options ; réseau et taxes du
    gaz ; taxes de l'électricité, Eurostat 2025, tranche de la chaudière : 13,8 €/MWh, et non 22,5, qui est la tranche
    0,5-2 GWh). +34,6 €/MWh de vapeur à l'électrique, +25,0 au gaz : le « jeu égal » de 2030 devient +10-11 % pour
    l'électrique, 6 des 13 victoires de 2040 tiennent, la série centrale POMMES de 2040 bascule ; l'hybride garde 0 à
    18 k€/an en 2030, jusqu'à 92 en 2040. Stockage à 4 h de décharge (PEPS5), valeurs lues depuis `hypotheses.yaml`
    partout, GIEC vérifié, ETS2 en 2028, limites (année type, demande sans saison, heures à 3 000 €/MWh : 12-14 % du
    coût du tout électrique, sans effet sur les verdicts centraux). Grille de 23 résolutions (418 sites, 20 min) au
    commit `b90675d`, sur un arbre propre ; versions dans `meta` et le pied de page ; test analytique de la variante.
- 18/11/2026 — Cas L (vague 2, point de départ d'un mini-projet) : [`L_industrie_flexible/`](L_industrie_flexible/), de 0 à
  12 GW moyens d'industrie électrifiée dans la France de 2035 (`systeme_fr`, voisins au prix horaire), en ruban ou
  flexible : électrolyse 2 × le ruban avec réservoir de 24 h ou demande annuelle, chaudière hybride gaz ou chaudière
  2 × le ruban avec stockage de chaleur de 12 h (coûts des cas D et E). `systeme_fr.france_model` prend `ajouts=` et
  `ressources=`. Grille de 29 résolutions (5 min) au commit `11437cc`, sur un arbre propre. Les heures sous 10 €/MWh
  fondent (421 → ≈ 20 avec 12 GW flexibles), mais la valeur par MWh flexible baisse à peine avec la taille (le 12e GW
  vaut 93 à 95 % du premier MW) : elle tient au plateau du nucléaire qui module à 15,6 €/MWh et aux voisins inertes.
  Page, notebook, carte, test analytique ; la boucle H ↔ L reste une piste de mini-projet.
- 18/11/2026 — Cas H (vague 2, point de départ d'un mini-projet) : [`H_industrie_co2/`](H_industrie_co2/),
  pommes-industry réduit à la France (extrait versionné `data/industrie/`, CC BY 4.0 ; plafonds d'import d'H₂ d'une
  campagne non publiée mis à zéro), pas annuel 2015-2050 ; une variante = une zone (CO₂ par zone), électricité en trois
  tarifs annuels et gaz tirés des quatre jeux publiés ; balayage du CO₂ 0-300 €/t, aviation, prix de l'électricité,
  verrouillage (investissements imposés jusqu'en 2034) ; prix de bascule de l'outil Economie_routes aux prix du cas.
  Grille de 12 résolutions (83 variantes, ≈ 5 min sur 4 cœurs) au commit `39d9e99`, sur un arbre propre. L'acier
  primaire bascule à 125-150 €/t en 2030, 50-100 €/t en 2040 ; le verrouillage (200 €/t dès 2035 après 0 ou 50
  annoncés) coûte 14 à 26 Mt, surtout par le plafond de construction des fours à clinker avec captage. Page, notebook,
  carte, tests (`tests/test_cas_h.py`).
- 18/11/2026 — **Boucle H ↔ L, premier aller-retour** (point de départ des mini-projets ; convention de retour fausse,
  corrigée le même jour, voir l'entrée « Boucle H ↔ L, convention de retour corrigée » plus bas) : [`boucle_HL/`](boucle_HL/),
  commits locaux `ff52c97` (code, test, sections des pages et notebooks des cas H et L), `58c297a` (résultats sur
  `ff52c97` en worktree, arbre propre, 20 résolutions, 223 s ; notebooks exécutés) et `686ffbc` (pages reconstruites sur
  l'arbre propre, commit `58c297a`), pas de push. Pour CO₂ 0/100/200 €/t (jeu TYNDP 2026, 2035) : la demande
  d'électricité de H (`elec_<secteur>` de `H_industrie_co2/results.json`) moins celle de sa variante à CO₂ nul — pour
  ne pas compter deux fois la demande native du TYNDP et ses 8 GW d'électrolyseurs, conventions dans
  `boucle_HL/hypotheses.yaml` — est passée à `L_industrie_flexible` en GW moyens (TWh ÷ 8,76), en ruban /
  électrolyse annuelle / chaudière hybride ; le prix payé par l'industrie dans L revient à H comme `delta_elec`.
  **Tout bouge** : à 100 €/t, +1,6 GW dans L (prix moyen 50,2 €/MWh, payé 25,5 en flexible) → Δ −32 €/MWh → H passe de
  31,2 à 135,4 TWh (émissions 18,8 → 6,4 Mt, acier 92 % hydrogène) ; itération 2 à 13,4 GW (prix moyen 55,6 en ruban,
  Δ −25,7) → 127,0 TWh : la boucle se freine elle-même sans converger en 2 itérations. `results.json` versionné,
  tableaux aller/retour sur les pages et dans les notebooks des deux cas ; `tests/test_boucle_hl.py` (6 tests, 37/37
  avec `test_cas_h.py` et `test_cases.py`).

- 18/11/2026 — **Cas D : coût fixe du reformeur gardé sourcé** (étude du 11/11), commits `200d45e`, `ad957a1`,
  `b924b4b`, `5169a49`, `092db82`, poussés sur `origin/main` le 18/11 (avec `3ce4ad0`). Valeur retenue : **42,5 k€/MW_H2/an = 5 %/an × 850 k€/MW_H2** (CAPEX SMR du TYNDP 2024),
  statut « calculé » — ratio AIE lu dans les annexes « Hypothèses » du *Global Hydrogen Review* 2023, 2024 et 2026
  (tableau « Production pathways — Hydrogen » : reformage du gaz naturel, OPEX annuel = 5 % du CAPEX/an, vérifié dans
  les trois annexes) ; fourchette sourcée 37,4–42,5 k€/MW_H2/an (IEAGHG, rapport technique 2017-02, cas de base
  100 000 Nm³/h ≈ 300 MW_H2 : ≈ 4,4 % du TPC/an, à AIE 5 %). Unité existante gardée en appoint = OPEX fixe complet
  (personnel, maintenance, assurance, taxes), pas de coût de standby réduit dans les sources publiques. Le
  144 k€/MW/an de pommes-tyndp est le `fixed_cost` des entrées PLEXOS du TYNDP 2024 (scénario Global Ambition, publié
  CC BY 4.0), soit 16,9 %/an du CAPEX : hors littérature, non retenu, gardé comme borne haute analytique sur la page
  (≈ 0,39 €/kg de plus pour 100 MW gardés — assez pour renverser le verdict de 2040 sous fos-sur-mer, avance 0,06 €/kg).
  NREL H2A, catalogue DEA (EnR seulement), Hydrogen Europe CHM 2024, JRC CETO : pas de décomposition chiffrée de l'OPEX
  fixe SMR. Grille relancée sur `200d45e` en worktree (30 résolutions, 166 sites, 1 720 s sur 6 cœurs) : écart uniforme
  +0,0095 €/kg sur les configurations qui gardent le reformeur, aucun verdict ne change. Figures, page (arbre propre,
  `b924b4b`), notebook exécuté, README du cas, test analytique lit `smr_fixe` au lieu de 40 000 en dur.

- 18/11/2026 — **Cas G (vague 2) : un mix ~100 % EnR passe-t-il une semaine sans vent ?**
  [`G_mix_100_enr/`](G_mix_100_enr/), commits `1aefe59` à `f6d57e4`, pas de push. Socle météo étendu : les 30 WS de
  2040 extraits pour DE, ES, IT (`pecd2026.parquet` 11,9 Mo, 246 séries ; `data/meteo/` 14 Mo). `pommes_cases/europe.py`
  : repli moyenne horaire (demande, flux, lacs) pour un WS hors des trois publiés, noté dans `model.meta`, et
  paramètre `achat_h2` (achat d'hydrogène exogène). Le cas : 4 pays modélisés (FR, DE, ES, IT ; BE, CH, GB à flux
  imposés), parc TYNDP 2026 NT+ 2040 rendu ~100 % EnR (thermique, nucléaire, électrolyse à 0 ; EnR recalés par pays :
  FR 1,92, DE 0,84, ES 0,89, IT 2,16), pire semaine détectée sur les profils PECD (fenêtre 168 h, méthode Morin et
  al. 2025, DOI 10.1016/j.renene.2025.123392) et retrouvée dans le délestage du modèle ; grille de 21 résolutions en
  worktree au commit du code (1 106 s) : scan des 30 WS de 2040 + 9 leviers × (3 WS publiés + pire année). Page FR/EN
  autonome 154 ko, vérifiée à 390 px (Chrome sans tête, iframe 390 px) et reconstruite sur l'arbre propre ; notebook
  exécuté (une année résolue en direct, 8 s) ; figures FR/EN ; carte déplacée de `docs/cartes/G.yaml` (`etat: prêt`) ;
  tests 22/22 dont `test_mix_100_enr_*`. **Verdict** : le parc de base ne passe pas — 107,7 TWh/an délestés (3 WS
  pondérés ; médiane du scan 124 TWh), pire année WS076 semaine 1 (20,4 TWh délestés cette semaine, 140 GW au pire) ;
  batteries ×4 → 77,3, STEP ×4 → 97,2, +2 GW FR → 97,9 TWh/an (le stockage court et l'interconnexion aident peu) ;
  EnR ×2 → 11,2 et turbine H₂ 5 GW/pays → 54,5 TWh/an.
- 18/11/2026 — **Boucle H ↔ L, convention de retour corrigée** (tâche 3ccd5585, vérification adverse du parcours) :
  l'ancienne convention ajoutait aux trois tarifs de H le même `delta = prix payé par l'électrolyse flexible − (tarif +
  réseau)` (réseau effacé, tarifs des heures bon marché négatifs, flexibilité comptée deux fois, −7,8 €/MWh à CO₂ nul).
  Nouvelle convention (décision du 18/11, rubrique Tranché du plan du cours) : chaque tarif de H reçoit l'écart que la
  demande ajoutée provoque sur son équivalent calculé dans L (moyenne, 50 % et 25 % d'heures les moins chères), réseau
  gardé ; `Variante.delta_elec` du cas H accepte un dict (grille de H inchangée, non relancée : un float donne les mêmes
  prix). Commits `874098b` (code, test), `bf0fee4` (boucle relancée sur `874098b` en worktree : 3 itérations, 30
  résolutions, 293 s ; grille du cas L relancée pour `meta.cout_flexibilite`, désormais avec le tampon de cavité : 22,21
  €/MWh à 12 GW). **La boucle converge** en 2 itérations à 100 €/t et 3 à 200 €/t, vers la grille de H à moins de 2 TWh
  (écarts renvoyés +0,4 à +1,8 €/MWh ; 49,7 → 48,4 TWh à 200 €/t) : le saut à 135 TWh venait de la convention. Au
  passage : cas H, « usine contre parc » corrigé (l'outil compte aussi 51 kg d'H₂/t ; vraies raisons : tarif, hydrogène
  de gazéification de biomasse, cadre ; 141-205 €/t en 2030, 112-210 en 2040 ; 1,1 Mt sous POMMES en 2040 à 100 €/t) ;
  la page du cas H affichait le titre et l'aide de la boucle à la place de ceux de la section 2 (clés `b_titre` /
  `b_aide` en double), corrigé (`hl_*`) ; cas K, « cinq à vingt-sept fois (4,9 à 26,9) » ; cas L, piste « boucle » à
  jour.
- 19/11/2026 — **Cas J (vague 2) : produire l'hydrogène ou le fer réduit ailleurs dans le monde ?**
  [`J_h2_ailleurs/`](J_h2_ailleurs/), depuis le notebook 2025 `H2_production_location` (session S17). Site autonome
  pommes_craft + HiGHS (PV, éolien, batteries, électrolyseur, réservoirs ; fer préréduit d'un four à cuve en variante)
  sur les quatre sites ERA5 du dépôt, dix années météo ; coût du capital de 4 à 12 % et celui de chaque pays (IRENA
  2023) ; réseau d'appoint ; coût rendu à Rotterdam par gazoduc, ammoniac, hydrogène liquide ou fer (IRENA 2022, Devlin
  et al. 2023), calculé après coup. Grille de 23 résolutions (92 configurations, 34 min sur 7 cœurs) en worktree sur
  `74391a4`. Carte déplacée (`etat: prêt`), hypothèses sourcées, test analytique (`test_h2_ailleurs_analytique`),
  notebook exécuté, page FR/EN. Piège de pommes relevé : dès qu'une zone d'une résolution a un `NetImport`, les autres
  reçoivent un import gratuit et illimité de la même ressource ; chaque zone du cas J a donc ses `NetImport` nuls.
  Chiffres : 4,84 (Chili) à 5,76 €/kg (France) en 2019 à 8 % ; 83-84 % de plus de 4 à 12 % ; fer importé du Chili
  575 €/t rendu, contre 670 fait en France.
- 22/11/2026 — **Cas D : traitement réglementaire de l'hydrogène de raffinerie, relu dans les textes** (parcours ES
  2026). RED III, art. 22 bis, § 1, 5ᵉ alinéa : l'hydrogène des carburants d'une raffinerie sort du dénominateur et du
  numérateur de la part de 42 % ; renouvelable, il compte pour l'objectif transport (art. 25, § 2, a) i), compté double
  par l'art. 27, § 2, c)), en France par la TIRUERT puis l'IRICC ; raffinage et production d'hydrogène sont dans l'EU
  ETS (annexe I, seuil 5 t/jour depuis la directive 2023/959). README du cas (« Et une raffinerie ? »), remarque de
  `part_rfnbo_2030`, piste « canalisation vers des voisins » de la carte reformulée ; `docs/cartes.json` régénéré.
  Aucun calcul ne change.
- 22/11/2026 — **Cas N (vague 2) : un data center sur le réseau** [`N_data_center/`](N_data_center/), demandé pour le
  cours de décembre (conception du 22/11/2026). Deux étages. Le site : un data center de 100 MW (85 MW plats) preneur
  de prix sur six séries publiées, avec groupes de secours (360 €/MWh, ≤ 500 ou 50 h/an), onduleurs, batterie de 2 h en
  variante, report de 3 % du calcul, bridage au coût du calcul perdu et arrêt (`blocks.site_model`, une zone par
  configuration) ; le raccordement flexible (import ≤ C pendant les 85, 177 ou 366 h de plus forte demande résiduelle
  française, durées de Duke 2025) posé par un crochet. Le système : la France de 2035 du cas L avec 2 à 10 GW de data
  centers en ruban, avec groupes ou avec calcul flexible ; profondeur demandée (critère de l'EPRI, 90 %). Grille de
  28 résolutions (≈ 5 min, ≤ 3,3 Go par résolution de site, 2,6 Go par résolution du système), page FR/EN, notebook
  exécuté, test analytique (`test_data_center_analytique`), note de fond et ses six volets (`note_data_centers.md`,
  `note_volets/`). Chiffres : aux prix de 2035, groupes 6 h/an et 0,4 M€/an pour tous les leviers existants, contre
  2,4 M€/an de capacité s'ils étaient certifiés ; raccordement à 80 % : 0,03 à 0,17 M€/an pour 0,73 M€/an évités ;
  10 GW dans la France de 2035 : heures ≥ 300 €/MWh de 5 à 16, profondeur demandée 65 à 78 %, jamais plus de 90 %.
- 23/11/2026 — **Cas N relu et repris** (relecture critique, contrôle des résultats et sources primaires du 23/11 ;
  décisions de la rubrique Tranché du plan du cours). Le modèle n'avait pas de bogue, trois conclusions ne tenaient pas.
  - **Raccordement flexible en trois couches** : « demander juste » (100 → 85 MW, sans limitation) séparé de la
    flexibilité (85 → C aux heures limitées) ; renforcement amont évité au prix des quotes-parts de la CRE (100 k€/MW,
    60-132 ; l'ancien 300 k€/MW était le raccordement complet, statut `mémoire`) ; variante « délai gagné » à la part
    capacitaire (CRE 2025-166, 20-40 k€/MW/an) ; TURPE compté seulement si les heures limitées couvrent toute sa pointe
    (elles en couvrent 8 à 30 %) ; renforcement d'équilibre affiché par case ; écart couvert attribué par différence avec
    le site sans limitation. Verdict : la limitation ne paie guère qu'à 85 h au prix de la CRE (équilibre de 11 à
    182 k€/MW à 85 h, 49 à 430 à 177 h, 209 à 950 à 366 h), mais souvent comptée en délai gagné.
  - **Groupes au fioul et au CO₂ du scénario des prix** (241 / 326 / 410 €/MWh en 2030 / 2035 / 2040) au lieu de
    360 €/MWh partout, à 0,2 € du fioul du TYNDP qu'ils remplaçaient dans le système : les « 78 % » de profondeur étaient
    cet artefact. **Profondeur** = délestage du ruban rigide rapporté à sa taille = 1 − marge / GW (marge de 3,49 GW à
    l'heure critique de WS037 : 65 % à 10 GW) ; sensibilité à l'import (−25 %) : la France déleste déjà 2 GW sans data
    centers et manque, dès 6 GW, de plus que toute leur consommation. « Jamais plus de 90 % » retiré.
  - **Verdict capacité** sous plusieurs jeux : la capacité vaut 7 fois l'énergie sous le TYNDP 2026 de 2030-2035, 1,4 à
    2,6 fois sous la PPE et le TYNDP 2024, moins sous la série 2040 et fos-sur-mer ; lignes « sans heures au plafond »
    (comme le cas A) : l'essentiel du gain des groupes disparaît sous le TYNDP 2024, la PPE et fos-sur-mer.
  - Onduleurs avec une usure de 30 €/MWh rendu et énergie comptée après rendement ; calcul perdu à 1 200 €/MWh en
    variante ; raccordement aussi sous trois contextes etage1_tyndp2026 de 2035 (WS037). Sources relues (CRE, Duke,
    directive MCP, loi 2026-403, Ofgem, Enedis) dans `hypotheses.yaml` et la note ; cas M : ancrage HTB en remarque.
  - Grille de 29 résolutions (≈ 5 min, ≈ 8 Go au plus dans un seul processus) relancée sur le commit `13918dc`, arbre
    propre ; retirés de la grille : les groupes plafonnés à 50 h dans le système (10 GW) et le raccordement à C = 90 % ;
    les variantes du raccordement ne tournent plus que sur la série centrale.
- 23/11/2026 — **Cas 3 (méthodologique) : ce que le modèle ne voit pas** [`03_simplifications/`](03_simplifications/).
  La France de 2035 face aux prix publiés pour la même année météo (TYNDP 2026 NT+ et étage 1) ; quatre
  interrupteurs (pente des échanges, production minimale et rampe du nucléaire, lacs au jour, à la semaine ou à
  l'année) ; sonde : le revenu d'une batterie de 2 h ; 27 résolutions avec empreintes et versions ; part de l'écart
  laissée vide sous un seuil de 10 % de l'écart. Relu par un relecteur adverse avant la fusion.
- 23/11/2026 — **Cas 1 (méthodologique) : le contrat qui fait construire le solaire et l'éolien** [`01_contrat/`](01_contrat/).
  Sans optimisation : valeur captée à météo égale, coûts RTE 2026 à l'année de mise en service (cas D en second axe),
  TRI sur trajectoire, contrat pour différence à prix d'exercice fixé d'avance et ses formes (`evaluer`), marge de
  chaque verdict ; classeur pour le tableur ; second étage précalculé (multi-nœuds du cas F, +10 à +40 GW, dix
  résolutions de 5 à 11 Go). Relu par un relecteur adverse avant la fusion.
- 23/11/2026 — **Cas N : valeurs des groupes sourcées, grille relancée, chiffres mis à jour.** PCI du gazole du JEC
  (9,96 kWh/l), CO₂ du gazole du GIEC 2006 (0,69 t/MWh électrique au lieu de 0,73), fioul du TYNDP 2024 pour ses séries
  (11,7 €/GJ), usure des onduleurs tirée du PNNL 2022 (30 €/MWh, inchangée) ; coût de marche des groupes 238 / 318 /
  399 €/MWh (TYNDP 2026, 2030 / 2035 / 2040) et 187 €/MWh (TYNDP 2024, fos-sur-mer), au lieu de 241 / 326 / 411 et 253.
  Grille de 29 résolutions relancée sur le commit `89aaa45`, puis sur `b1e7689` après deux remarques d'hypothèses (coûts et gains identiques), arbre propre (≈ 5 min, ≈ 9,4 Go au plus dans un seul
  processus) ; README, carte et récit du notebook mis à jour depuis `results.json`. Chiffres : groupes ≤ 500 h de 574 à
  667 k€/an sous le TYNDP 2024, 82 à 92 sous la série centrale ; 174 h de groupes en 2040 (167) ; raccordement à 80 MW
  pendant 177 h, 68 k€/an (72) ; renforcement d'équilibre de 10 à 175 k€/MW à 85 h, 45 à 416 à 177 h, 194 à 919 à
  366 h. Aucune conclusion ne change. Cas M : grille relancée sur `89aaa45` (remarque HTB de ses hypothèses), résultats identiques.
- 23/11/2026 — **Cas 2 (méthodologique) : résoudre plus vite sans changer la décision** [`02_resoudre/`](02_resoudre/).
  France 2035 : turbine de pointe et batteries partagées par trois années météo, résolues d'un bloc, par blocs
  d'heures, par Benders et Benders multi-fidélité, et par la méthode graphique (feuille Excel) ; chaque décision
  rejouée au pas horaire face à la bande des décisions presque optimales ; coupure à 3 000 ou 20 000 €/MWh ;
  30 résolutions avec empreintes et versions ; Benders maison et critères « pire année » et CVaR en ouverture.
  Relu par un relecteur adverse avant la fusion.
- 23/11/2026 — **Cas C : levier « thermosensibilité nationale S », COP corrigé.** Le lien avec l'outil « parc bâti »
  du parcours est S (GW/°C, pente journalière sous 15 °C comme RTE ; 2,2 pour la demande TYNDP 2035) : la part
  chauffage de la demande est mise à l'échelle pour chaque S (1,5 à 5,0), voisins moyens et France isolée (Tranché du
  README du cas). COP des PAC ajusté en float64 (`data/construire_systeme.py` : 2,50 au lieu de 2,33 à −10 °C), tenu à
  son minimum sous −12,3 °C. `write_results` prend un plafond par cas : C en a 63 (29 min, 11,3 Go au plus). Sans PAC,
  rien ne change ; tout le fossile en PAC : 3,0 à 10,6 Md€/an (médiane 5,8), 0 à 49 GW ; surcoût convexe en S (≈ 2 puis
  ≈ 5 Md€/an par GW/°C, ≈ 22 GW de capacité ferme par GW/°C).

- 24/11/2026 — L'aide `%%craft` (session de conception, tâche 2bd220ef ; mémo et Tranché dans
  `Enseignement/ES-Elec-System/2026_12_ES/_brouillons/essai_craft_hub/DESIGN_CRAFT.md`). `pommes_cases/craft/` :
  une commande de cellule qui demande à un modèle de langage local (Ollama, gemma4:26b ; API Anthropic en secours si
  une clé est réglée) une cellule pommes_craft et la pose sous la demande sans l'exécuter ; vérifications avant la pose
  (syntaxe, `A_RENSEIGNER`, nombres non sourcés) ; contrôle après chaque cellule des valeurs laissées au défaut qui
  pèsent (`finance_rate` à 0 avec un investissement, durée de vie à 5 ans, composant sans coût, délestage ou import
  gratuit, coût nul). Aide v4 et 20 exemples (13 envoyés au modèle). Tests sans serveur : `tests/test_craft.py`
  (9). Banc : `tests/banc_craft.py` (16 demandes en 4 séquences, vérificateur de sens) ; sur gemma4:26b, Mac M3 Max,
  3 passages : 94 % des cellules s'exécutent, 90 % sont justes au sens, 96 % sans nombre inventé, 24 s par demande
  en médiane (`docs/craft/banc/v4_gemma4_26b/synthese.md`) ; le modèle n'a plus oublié `finance_rate` une seule fois.
  Deux demandes faibles (vendre au réseau, prix de 2040) : deux lignes ajoutées à l'aide après la mesure, à
  remesurer. Mode d'emploi : `docs/craft.md`.
- 24/11/2026 (nuit) — `%%craft` remesuré et corrigé (tâche 58b99902). Après les deux lignes ajoutées à l'aide, le banc
  complet (3 passages, 16 demandes) donne 100 % de cellules qui s'exécutent et 100 % de cellules justes au sens du banc,
  en 22 s par demande (`docs/craft/banc/v4.1_gemma4_26b/synthese.md`). Les prix de 2040 passent désormais à chaque
  fois. Mais la vente au réseau était fausse sans que le banc le voie : le modèle écrivait un plafond d'export de 0,
  ce qui interdit justement la vente. Quatre corrections : l'aide le dit en une ligne de même longueur, l'exemple
  « revendre » passe le plafond en argument, un plafond recopié de l'exemple est signalé comme nombre non sourcé, et le
  contrôle après la cellule signale un réseau qui a un prix d'export mais un plafond à 0. Le banc attend maintenant
  qu'une demande sans plafond laisse la valeur à renseigner. Il accepte une cellule qui s'arrête faute de cette
  valeur : c'est ce que l'élève doit compléter. Mesure finale des séquences touchées (3 passages,
  `docs/craft/banc/v4.5_gemma4_26b/synthese.md`) : 96 % justes ; la vente au réseau est juste 2 fois sur 3, et la
  troisième fois le contrôle signale l'erreur. Les étapes intermédiaires (v4.2 à v4.4) sont gardées dans le même
  dossier. La clé de l'API de secours peut aussi s'écrire seule dans le fichier `~/.config/pommes_craft/cle`.
  Tests sans serveur : 10.

## Licence

Code : MIT (voir `LICENSE`). Données : le système français et les sept zones du multi-nœuds sont sous CC BY 4.0
(`data/systeme/datapackage.json`, `data/europe/datapackage.json`, « TYNDP 2026 Scenarios ») ; la licence de chaque jeu de prix est dans `data/prix/datapackage.json`
(CC BY 4.0 pour les jeux TYNDP et POMMES, attribution à reproduire ; MIT pour fos-sur-mer) ; celle de chaque
profil météo dans `data/meteo/datapackage.json` (CC BY 4.0 : TYNDP 2026, Copernicus ; courbe de puissance IEA
sous Apache-2.0) ; l'extrait France de pommes-industry (`data/industrie/`, cas H) est sous CC BY 4.0, attribution dans son
`datapackage.json`.
