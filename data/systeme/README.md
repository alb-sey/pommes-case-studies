# Le système électrique français du TYNDP 2026 NT+

Les entrées des cas B et C (et de tout cas qui dispatche la France), gelées pour tourner hors ligne. Trois fichiers
Parquet inscrits dans `datapackage.json` (source, licence, attribution, SHA-256) ; le lecteur
`pommes_cases/systeme_fr.py` refuse un fichier dont l'empreinte diffère.

| fichier | contenu |
|---|---|
| `fr_horaire.parquet` | 2030, 2035, 2040 × les 3 années météo (WS) publiées de chacune × 8 760 h : demande native (FR00 + prosommateurs), recharge des VE (dont la part « Fixed », non pilotée), électrolyse, PAC hybrides, production nucléaire, fil de l'eau, lacs, STEP, autres EnR et non EnR, gaz, fioul, effacements, PV, éolien, batteries, solde des échanges, énergie non servie, écrêtement, coût marginal (MW ; €/MWh) |
| `fr_parc.parquet` | par année cible : capacités installées, réservoirs des lacs et des STEP, prix des effacements, rendement des électrolyseurs, prix des combustibles et du CO₂, rendements, facteurs d'émission et coûts variables des centrales, capacités d'échange par frontière (flux extrêmes des sorties horaires), flotte de voitures électriques (nombre, énergie, batterie, bornes, part flexible), COP des PAC (cubique de la température) ; chaque ligne porte sa source |
| `fr_ve_profils.parquet` | profils sur 24 h des VE : conduite (semaine, week-end), part des voitures branchées (domicile, voirie, navetteurs ou non) |

**Source.** ENTSO-E & ENTSOG, *TYNDP 2026 Scenarios*, National Trends +, version provisoire du 10/06/2026
(https://2026.entsos-tyndp-scenarios.eu/download/) : sorties horaires du modèle de marché (« hourly dashboards »), PEMMDB,
CommonData, prix des combustibles, classeurs `Electric-Vehicle/*.xlsx` et `Heat/COP_<année>.xlsx`. Licence CC BY 4.0 —
« TYNDP 2026 Scenarios ». La version finale (attendue en 2027) peut changer ces valeurs.

**Artefacts à connaître.** Ce sont des *sorties* d'un modèle : la production nucléaire module, et son maximum hebdomadaire
(dont `pommes_cases.systeme_fr` tire une disponibilité) sous-estime la disponibilité des semaines où il module. Les
capacités d'échange sont les flux extrêmes observés sur 3 WS, pas les NTC déclarées. La demande n'existe que pour les
3 WS publiés ; le cas C la reconstruit pour les 27 autres.

**Refaire.** `python data/construire_systeme.py` depuis le paquet TYNDP 2026 converti par le paquet public
[`tyndp2026`](https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026) (`tyndp2026 hourly`, `pemmdb`, `fuels`).
