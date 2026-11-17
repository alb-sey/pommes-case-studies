# La France et ses six voisins du TYNDP 2026 NT+

Les entrées du modèle multi-nœuds (`pommes_cases/europe.py`, cas F), gelées pour tourner hors ligne. Quatre fichiers
Parquet inscrits dans `datapackage.json` (source, licence, attribution, SHA-256) ; le lecteur refuse un fichier dont
l'empreinte diffère.

Sept zones : FR, BE, CH, DE, ES, IT (zone Nord, `ITN1`) et GB (`UK00`), chacune avec ses prosommateurs (`XX00RETE`) ;
2030, 2035 et 2040, les trois années météo (WS) publiées de chacune.

| fichier | contenu |
|---|---|
| `eu_horaire.parquet` | par année, WS, zone et heure (MW) : demande native, recharge nette des VE, pompes à chaleur, productions prises telles quelles (fil de l'eau, autres EnR et non EnR, solaire à concentration, bioénergies, EnR dédiées à l'hydrogène, unités d'adéquation), **solde des échanges avec l'extérieur des sept zones** (y compris les parcs en mer raccordés à un nœud à part) ; pour contrôle : électrolyse, production thermique, énergie non servie, écrêtement |
| `eu_hebdo.parquet` | par semaine de 168 h : production nucléaire maximale (d'où la disponibilité) et énergie turbinée des lacs (budget hebdomadaire) |
| `eu_flux.parquet` | flux horaires entre les sept zones (colonne `A>B`, > 0 de A vers B) |
| `eu_parc.parquet` | par année et par zone : capacités (nucléaire, PV au sol et en toiture, éolien, lacs, STEP, batteries, électrolyseurs), centrales thermiques une par une (`th:<élément>:mw`, rendement, CO₂, coût variable, combustible), réservoirs des STEP, effacements par bande de prix (`dsr:k`), **courbe de demande des électrolyseurs** (`ely:k`, part de la capacité et seuil de prix) ; zone `EU` : prix des combustibles et du CO₂, capacités d'échange entre les sept zones (`ntc_A_B`) |

**Source.** ENTSO-E & ENTSOG, *TYNDP 2026 Scenarios*, National Trends +, version provisoire du 10/06/2026
(https://2026.entsos-tyndp-scenarios.eu/download/) : sorties horaires du modèle de marché, PEMMDB, CommonData, prix des
combustibles. Licence CC BY 4.0 — « TYNDP 2026 Scenarios ». Le prix horaire de chaque zone n'est pas répété ici : c'est
le jeu `tyndp2026` de `data/prix` (identique à 0,005 €/MWh près).

**Contrôles du constructeur.** Le bilan horaire de chaque zone se referme (production + énergie non servie − charges −
échanges, à 1 MW près) ; les flux entre deux zones sont les mêmes vus des deux fichiers pays.

**Artefacts à connaître.**
- Ce sont des *sorties* d'un modèle : la production nucléaire module, et son maximum hebdomadaire sous-estime la
  disponibilité des semaines où il module ; les capacités d'échange sont les flux extrêmes observés sur 3 WS, pas les
  NTC déclarées.
- **Courbe des électrolyseurs.** Le TYNDP valorise l'hydrogène heure par heure (réseau et stockage) ; ses
  électrolyseurs tournent presque à plein sous 40 €/MWh, à moitié entre 40 et 80, jamais au-delà de 100. Une valeur
  unique de l'hydrogène ferait un plateau de prix dans toutes les zones à la fois, et effacerait les écarts de prix entre
  elles — ce que lit une interconnexion. La courbe est le taux d'utilisation moyen par classe de prix (3 WS réunis),
  rendu décroissant, découpé en tranches (`data/construire_europe.py`, `courbe_electrolyse`).
- Les STEP à boucle ouverte n'ont pas leurs apports naturels ; la Suisse a son PV en toiture dans sa demande (le TYNDP
  l'y met, en « Fixed Demand » négative).

**Refaire.** `python data/construire_europe.py` depuis le paquet TYNDP 2026 converti par le paquet public
[`tyndp2026`](https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026) (`tyndp2026 hourly`, `pemmdb`, `fuels`) ;
≈ 3 s.
