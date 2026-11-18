# Socle météo des cas (11/11/2026)

**Le problème.** Les profils météo des cas venaient de cinq sources, dont aucune n'avait l'année météo des prix :
- renewables.ninja pour le cas J, avec un jeton personnel et une licence non commerciale ;
- PVGIS TMY pour D et E, appelé à chaque exécution ;
- les facteurs de charge historiques ENTSO-E de supplyforge pour A, B, F et I (2020-2024) ;
- l'ERAA 2024 WS20 pour G ;
- demandforge 2023 pour C.

Or les prix des cas (`tyndp2026`, `etage1_tyndp2026`) sont calculés sur les scénarios météo (WS) du PECD publié avec le TYNDP 2026. La règle « une même année météo par cas pour les prix, les facteurs de charge et le profil nucléaire » n'était donc tenue nulle part.

**Ce qui est fait.**
- Les profils viennent de nos propres données et de la même base que les prix : `data/meteo/`, lu par `pommes_cases/meteo.py`.
- Le cas J tourne sans jeton.
- Décisions : rubrique « Tranché » du `README.md`, 11/11/2026. Mode d'emploi : [`data/meteo/README.md`](../data/meteo/README.md).

`[M]` = mesuré dans cette session.

## 1. Les sources examinées

| source | couverture | grandeurs | licence | retenue pour |
|---|---|---|---|---|
| **PECD 2026** (paquet des scénarios TYNDP 2026, version provisoire du 10/06/2026) | ≈ 65 zones ; années cibles 2030, 2035, 2040, 2050 ; 30 WS chacune | FC PV au sol, PV toiture, éolien terrestre, éolien en mer | CC BY 4.0 | FC de tous les cas par pays ou par zone |
| **PECD v4.2** (Copernicus C3S, `sis-energy-pecd`) | 65 zones ; projections CMR5, ECE3, MEHR (SSP2-4.5) 2025-2044 sur le disque ; ERA5 1982-2019 | température pondérée par la population ; pas de FC éolien | CC BY 4.0 (catalogue CDS, vérifié le 11/11) | température des mêmes WS |
| ERA5 (nos cutouts atlite, `Data/Meteo/ERA5`) | France seule, 0,25°, 1950-2025 | vent à 100 m, rayonnement, température | CC BY 4.0 | — (rien hors de France) |
| **ERA5 timeseries** (CDS, point) | monde, 1940 → aujourd'hui | u/v à 10 et 100 m, rayonnement, T2m | CC BY 4.0 (catalogue CDS, vérifié le 11/11) | sites du cas J (téléchargés une fois) |
| CERRA (`Data/Meteo/CERRA`) | Europe, 5,5 km, extrait France, 1984-2024 | vent seul | Copernicus | — |
| SL-TYNDP (PECD 3.1 du TYNDP 2024) | 149 nœuds, 1982-2019 | FC PV, éolien | accord de redistribution limité à un cas | — |
| windpowerlib_fr | centrales du registre français, CERRA ou ERA5 | éolien ; PV lié à BDPV | MIT | — : pour un site, la conversion revient à interpoler une courbe de puissance, refaite en deux lignes |
| EnRCommonTools | rayonnement (R/C++) | pas de modèle PV | GPL-3 | — |
| renewables.ninja | monde, MERRA-2 | PV, éolien | **CC BY-NC 4.0** (page « about », vérifié le 11/11) : non commerciale | abandonné |

**Pourquoi le PECD 2026 et pas nos modèles éoliens (CERRA, windpowerlib_fr) pour les cas par pays.**
- Ils produiraient des années historiques, alors que les prix sont calculés sur des WS : la règle « même météo » serait rompue.
- Ils ne sont pas validés publiquement à l'échelle d'un pays.
- Les comparer au PECD est une bonne piste de mini-projet.

**Un WS n'est pas une année du calendrier.** C'est une année simulée par un modèle climatique autour de l'année cible : `WS = 30·k + 10·m + j + 1` (année cible k, modèle m ∈ CMR5, ECE3, MEHR, année j de la fenêtre qui commence 5 ans avant). Exemple : WS037 = CMR5, 2036. La correspondance est contrôlée par la température :
- en 2035 et 2040, le COP horaire des pompes à chaleur du TYNDP est une fonction cubique exacte de la température du PECD v4.2 du même WS ;
- en 2030 `[M]`, R² = 0,99998 sur WS003, WS021 et WS029, sans décalage horaire, la température étant arrondie à 0,1 °C.

## 2. Source de chaque grandeur, cas par cas

| cas | FC (PV, éolien) | température | météo cohérente avec |
|---|---|---|---|
| 0, A, H | — | — | — |
| B (VE) | `load_meteo("FR", …)` | — | prix tyndp2026 / etage1 du même WS |
| C (thermosensibilité) | FR, 30 WS | FR, 30 WS (pondérée population) | nuage etage1 FR (30 WS) |
| D, E (sites) | PV FR du WS du prix, à la place de PVGIS TMY | — | prix tyndp2026 / etage1 |
| F (interconnexion) | FR + voisins, 3 WS | — | prix tyndp2026 / etage1 |
| G (100 % EnR) | PECD 2026, 30 WS × 4 pays en 2040 (fait le 19/11 : DE, ES, IT rejoignent FR) | jusqu'en 2040 | prix endogènes |
| I (e-kérosène) | PV et éolien FR du WS du prix | — | prix tyndp2026 / etage1 |
| J (H₂ ailleurs) | ERA5, 4 sites, 2015-2024 | T2m (rendement PV) | sans prix |

**Prix `tyndp2024` et `fos_sur_mer`.**
- Ils servent de prix seuls.
- `meteo_des_prix()` avertit « météo des prix ≠ météo des facteurs de charge » quand un cas les croise avec des profils.

## 3. Ce qui est gelé `[M]`

| fichier | lignes | taille | contenu |
|---|---|---|---|
| `pecd2026.parquet` | 2 154 960 | 11,86 Mo | 246 séries de 8 760 h : FR 30 WS × 2030/2035/2040 + 3 WS en 2050 ; DE, ES, IT 30 WS en 2040 (cas G, 19/11) + 3 WS × 2030/2035/2050 ; BE, CH, GB 3 WS × 4 années |
| `sites_era5.parquet` | 350 400 | 2,03 Mo | 4 sites × 10 ans × 8 760 h |
| `courbes_puissance.csv` | 54 points | 1,2 ko | turbine de référence IEA-3.4-130-RWT (Apache-2.0) |

- **Taille totale** : `data/meteo/` pèse 14 Mo (11,9 Mo pour `pecd2026` depuis le 19/11 : les 30 WS de 2040 de DE, ES
  et IT ont rejoint ceux de FR pour le cas G ; le budget de 15 Mo du socle est tenu).
- **Reconstruction** : refaire les deux jeux donne des SHA-256 identiques (vérifié).
- **Sources** : celles de chaque jeu ont leur empreinte dans `datapackage.json` (`sha256_sources`).

**Contrôles contre les sources `[M]`.**
- **CSV de l'ENTSO-E.** Éolien terrestre FR00, 2035, WS037 : moyenne 0,3162 dans le CSV comme dans l'extrait. Écart horaire maximal 0,0005, l'arrondi. PV au sol FR00, 2030, WS003 : 0,138 des deux côtés.
- **Température.** Écart ≤ 0,05 °C avec une extraction indépendante des mêmes zip du PECD v4.2 (30 WS × 2035 et 2040, FR00).

**Moyennes annuelles FR, minimum et maximum sur les 30 WS `[M]`.**

| année cible | PV au sol | éolien terrestre | éolien en mer | température moyenne (°C) | minimum horaire (°C) |
|---|---|---|---|---|---|
| 2030 | 0,129 – 0,157 | 0,235 – 0,317 | 0,421 – 0,516 | 11,2 – 14,4 | −10,6 – 0,3 |
| 2035 | 0,130 – 0,149 | 0,246 – 0,323 | 0,433 – 0,517 | 11,2 – 13,9 | −10,6 – 0,3 |
| 2040 | 0,130 – 0,150 | 0,233 – 0,329 | 0,423 – 0,510 | 11,2 – 14,1 | −10,5 – −2,6 |

Pour le cas C, en 2035 :
- la moitié des 30 WS n'a aucune heure sous −5 °C ;
- WS060 (MEHR 2039) en compte 104, avec un éolien terrestre d'hiver (décembre à février) à 0,26 contre 0,38 en médiane : c'est l'hiver froid et sans vent du jeu.

**Sites du cas J, ERA5 2015-2024 `[M]`.**

| site | point ERA5 | FC PV moyen (min – max par an) | FC éolien moyen (min – max par an) |
|---|---|---|---|
| france (Aude) | 43,00 N ; 3,00 E | 0,179 (0,171 – 0,186) | 0,423 (0,373 – 0,459) |
| maroc | 28,50 N ; 10,00 O | 0,235 (0,230 – 0,238) | 0,379 (0,322 – 0,443) |
| chili (Atacama) | 23,75 S ; 67,50 O | 0,302 (0,299 – 0,307) | 0,247 (0,198 – 0,277) |
| australie | 26,00 S ; 137,25 E | 0,228 (0,216 – 0,237) | 0,338 (0,312 – 0,358) |

Le pic moyen du PV tombe à l'heure du midi solaire de chaque site, ce qui contrôle le traitement du temps : 12 h UTC pour la France, 3 h pour l'Australie, 17 h pour le Chili.

**Limites des facteurs de charge des sites.** Ce sont des valeurs brutes, plutôt hautes :
- vent à 100 m pour un moyeu à 110 m ;
- courbe de puissance sans lissage, sans correction de densité de l'air (sensible au Chili, à 4 000 m), sans pertes de sillage ni indisponibilité ;
- maille de 25 km : le point « france » (43,00 N ; 3,00 E) est sur la côte du golfe du Lion et peut couvrir de la mer.

Calibrer ces pertes est une piste de mini-projet du cas J.

## 4. Ce que deviennent renewables.ninja et le cas J

- **renewables.ninja sort des cas.** Il demande un jeton, sa licence est non commerciale (CC BY-NC 4.0, gênant pour une formation payante) et ses profils ne sont pas les nôtres.
- **Le notebook `legacy_tp2025/notebooks/H2_production_location.ipynb` tourne sans jeton.** Il lit `load_site(...)`, année 2015 par défaut. Les cellules modifiées portent la mention `# socle météo (2026)`.
- **Changer de site** : `SITES` dans `data/construire_meteo.py`, puis `python data/construire_meteo.py sites --telecharger`. Il faut un compte CDS gratuit ; c'est l'étape de préparation, jamais l'exécution d'un cas.

## 5. Limites et suites

- **Statut provisoire.** Le PECD 2026 est celui de la version provisoire du TYNDP 2026. La version finale (début 2027) peut le changer, et les prix avec : `construire_meteo.py pecd2026` et `construire_prix.py` se refont ensemble.
- **Pas de température en 2050.** La fenêtre 2045-2054 du PECD v4.2 n'est pas sur le disque ; elle se télécharge par `download_pecd_v42.py` (`Code/Data/Meteo/PECD_v42`).
- **Absents du socle :**
  - la demande par WS (le TYNDP 2026 ne publie la demande que pour les 3 WS retenus) ;
  - les apports hydrauliques par WS (dans le paquet TYNDP 2026, hebdomadaires) ;
  - le profil de disponibilité du nucléaire.

  Les sessions des cas qui en ont besoin les ajoutent par le même script.
- **Profil national appliqué à un site** (D, E, I) : le PV de la zone FR remplace l'année type PVGIS d'un site précis. On y perd la géographie du site, on y gagne la corrélation heure par heure avec le prix.
