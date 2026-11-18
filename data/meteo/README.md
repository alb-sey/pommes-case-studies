# Profils météo horaires

Facteurs de charge et température horaires, gelés pour que chaque cas tourne hors ligne et sans jeton. Deux jeux
Parquet, inscrits dans `datapackage.json` (source, licence, attribution, SHA-256, scénario météo par défaut, poids,
traitements) ; le lecteur `pommes_cases/meteo.py` refuse un fichier dont l'empreinte diffère.

```python
from pommes_cases.meteo import load_meteo, load_site, availability, meteo_des_prix
m = load_meteo("FR", 2035)                       # WS037 : le scénario météo par défaut des prix TYNDP 2026 de 2035
availability(m, "eolien_terrestre")              # hour, year_op, availability pour pommes_craft
load_meteo("FR", 2035, "WS045")                  # un autre des 30 scénarios météo de la France
load_site("chili", 2019)                         # cas J : ERA5 et facteurs de charge d'un site
```

## Une même année météo pour les prix et les profils

Les prix `tyndp2026` et `etage1_tyndp2026` de `data/prix/` sont calculés sur les **scénarios météo (WS)** du PECD
publié avec les scénarios TYNDP 2026. `pecd2026` donne les profils de ces mêmes WS : un cas qui passe le même
`meteo` à `load_prices` et à `load_meteo` (ou aucun : le défaut est le même) garde ensemble le vent, le soleil, la
température et le prix de la même heure.

Les prix `tyndp2024` (années historiques 1995, 2008, 2009) et `fos_sur_mer` (année inconnue) n'ont pas de profil de
même météo ici : `meteo_des_prix("tyndp2024", 2030)` avertit « météo des prix ≠ météo des facteurs de charge » et
renvoie le WS par défaut ; un cas qui les croise avec des profils l'écrit sur sa page.

**Un WS n'est pas une année du calendrier.** C'est une année simulée par un modèle climatique (scénario SSP2-4.5)
autour de l'année cible : `WS = 30·k + 10·m + j + 1`, où `k` est l'année cible (2030, 2035, 2040, 2050), `m` le
modèle (CMR5, ECE3, MEHR) et `j` l'année simulée moins (année cible − 5). Exemple : WS037 = CMR5, 2036. Le TYNDP en
retient trois par année cible, avec des poids (tableau 36 de sa méthodologie) :

| année cible | WS retenus (poids) |
|---|---|
| 2030 | WS003 (0,63) · WS021 (0,07) · WS029 (0,30) |
| 2035 | WS032 (0,24) · WS037 (0,43) · WS059 (0,33) |
| 2040 | WS065 (0,20) · WS071 (0,40) · WS077 (0,40) |
| 2050 | WS091 (0,23) · WS092 (0,57) · WS106 (0,20) |

## Les jeux

| jeu | contenu | source | licence |
|---|---|---|---|
| `pecd2026` | `zone, annee, meteo, hour, pv, pv_toiture, eolien_terrestre, eolien_mer, temperature` ; FR : 30 WS en 2030, 2035, 2040 et 3 WS en 2050 ; DE, ES, IT : 30 WS en 2040 (cas G, 18/11) et 3 WS sinon ; BE, CH, GB : 3 WS par année ; 246 séries de 8 760 h | facteurs de charge : ENTSO-E & ENTSOG, TYNDP 2026 Scenarios, version provisoire du 10/06/2026, paquet PECD ; température pondérée par la population : Copernicus C3S, Pan-European Climate Database v4.2 (`sis-energy-pecd`), même modèle et même année que le WS | CC BY 4.0 — « TYNDP 2026 Scenarios » ; C3S PECD v4.2 |
| `sites_era5` | `site, annee, hour, ghi, t2m, vent_100m, fc_pv, fc_eolien` ; 4 sites (france, maroc, chili, australie) × 2015-2024 | Copernicus C3S, ERA5 hourly time-series on single levels, point de grille le plus proche ; conversion par `construire_meteo.py` | CC BY 4.0 — « Contains modified Copernicus Climate Change Service information » |
| `courbes_puissance.csv` | courbe de puissance de la turbine de référence terrestre IEA-3.4-130-RWT, par unité | IEA Wind TCP Task 37 (Bortolotti et al., 2019), dépôt `IEAWindSystems/IEA-3.4-130-RWT` | Apache-2.0 |

Licences contrôlées le 11/11/2026 sur le catalogue de la CDS (ERA5 timeseries : CC-BY-4.0 ; PECD : « Creative
Commons Attribute 4.0 International ») et sur la page de téléchargement des scénarios TYNDP 2026 (CC BY 4.0).

## Artefacts à connaître

- **Zones** : Italie = zone Nord (`ITN1`), toutes années ; GB = `UK00`. Les profils absents du PECD restent vides,
  sans substitut : pas de PV au sol en Belgique, pas de PV en toiture en Suisse ni en Grande-Bretagne, pas d'éolien en
  mer en Suisse.
- **Température en 2050** : vide. La fenêtre 2045-2054 du PECD v4.2 n'a pas été téléchargée.
- **Calendrier** : 8 760 h. Les profils du PECD 2026 n'ont pas de 29 février ; pour la température d'une année
  simulée bissextile, le 29 février est gardé et le 31 décembre coupé, comme le fait le TYNDP 2026 (son COP horaire
  des pompes à chaleur est une fonction cubique exacte de cette température, R² ≥ 0,9999, sans décalage).
- **Fuseau** : non indiqué par l'ENTSO-E pour les facteurs de charge, UTC pour le PECD v4.2. L'heure 0 est indexée
  comme dans le modèle de marché du TYNDP 2026, qui a produit les prix sur ces profils.
- **Arrondis** : facteurs de charge à 1e-3, température à 0,1 °C.
- **Profil de zone, pas de site** : pour un site (cas D, E, I), le PV de la zone FR est un profil moyen français,
  pas celui d'une toiture précise ; il garde en revanche la corrélation heure par heure avec le prix.
- **Sites ERA5** : maille de 0,25° (≈ 25 km), point de grille le plus proche (une maille côtière peut être en
  partie en mer) ; PV fixe incliné, sans suivi ; éolien à 100 m (le moyeu de la turbine de référence est à 110 m),
  sans lissage de la courbe, sans correction de densité de l'air ni pertes de sillage : facteurs de charge bruts,
  plutôt hauts. Heures UTC, 29 février retiré.

## Refaire les jeux

```bash
python data/construire_meteo.py pecd2026            # depuis Code/Data/Data_TYNDP2026 et Code/Data/Meteo/PECD_v42
python data/construire_meteo.py sites --telecharger # ERA5 par la CDS (compte gratuit, ~/.cdsapirc), ≈ 2,6 Mo par site
python data/construire_meteo.py sites               # depuis data/brut/era5_sites/ (non versionné)
```

Dépendances en plus de `requirements.txt` : le paquet
[`tyndp2026`](https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026) (lecteur du PECD) et `cdsapi`.
Le détail des choix et des mesures : [`docs/socle_meteo.md`](../../docs/socle_meteo.md).
