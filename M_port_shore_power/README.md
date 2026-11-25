# Cas M — Port : jusqu'où électrifier les quais (shore power) ?

Vague 2 : point de départ des mini-projets de la semaine du 30/11-04/12/2026. Périmètre posé par Eliot Southon
(doctorant IMT Mines Albi, projet européen ORION) : **vecteur électricité seul**, ports d'**Ålesund** (Norvège,
croisière) et de **Mindelo** (Cap-Vert, porte-conteneurs), investissements sur 15 à 25 ans face à un trafic qui varie
d'une année à l'autre, arbitrage entre coût total annualisé (ATC) et émissions totales annualisées (ATE).
Un cas d'école, pas une prévision.

## Reproduire

```bash
python M_port_shore_power/model.py              # un point par port (≈ 1 min Ålesund, 1 à 2 min Mindelo)
python M_port_shore_power/grid.py               # 25 résolutions → results.json (≈ 30 min)
python M_port_shore_power/build_page.py         # results.json → page.html
python M_port_shore_power/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace M_port_shore_power/notebook.ipynb
python M_port_shore_power/grid.py --rapide && python M_port_shore_power/build_page.py --rapide   # contrôle (2 résolutions)
```

Données : `data/prix/tyndp2026_no3.parquet` (coût marginal horaire du TYNDP 2026 NT+ en Norvège centre, nœud NOM1,
CC BY 4.0 ; `data/construire_prix.py tyndp2026_no3`) et `donnees/pv_pvgis.csv` (PVGIS 5.3, 2023, figé une fois par
`construire_donnees.py`, empreinte contrôlée par le modèle) ; `donnees/alesund_orion/fixed_2024.csv` : la
consommation propre du port d'Ålesund en 2024 (colonne `residual_load_kWh`), transmise par le projet ORION le
25/11/2026, données publiques gardées telles que reçues (`construire_donnees.py conso <fichier>`) ;
`donnees/alesund_zenodo/` : les escales de croisière
d'Ålesund publiées par le projet ORION, gardées telles que publiées (`construire_donnees.py escales`, contrôle MD5 de
Zenodo, empreinte dans `donnees/sources.json`) :

> Southon, E. (2026). *Synthetic cruise-ship call scenario for the port of Ålesund (Norway), 2030–2050* (Version 1.0)
> [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24473920 — licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
> projet ORION (Horizon Europe, convention n° 101158432). Modifiées par le cas : heure d'hiver (UTC+1), 29 février
> retiré, escales rangées aux postes, cinq années retenues (`escales.depuis_zenodo`).

Rien n'est téléchargé à l'exécution.

## Le modèle (`model.py`)

Une zone « port », cinq années d'exploitation (2030, 2035, 2040, 2045, 2050), chacune simulée heure par heure et de
poids 1 dans l'objectif ; pommes investit chaque année (`year_inv`) et la capacité reste en service toute sa durée de vie.

| ressource / composant | rôle |
|---|---|
| `quai_k` | demande horaire du poste k, tirée par `escales.py` |
| `ops_quai_k`, `ops_existant_quai_k` | shore power du poste : neuf (CAPEX CE Delft 2022, 25 ans) ou existant (Ålesund : 16 MW aux deux premiers postes, gratuit) |
| `aux_quai_k` | groupes du navire au MGO (rendement 40 %, 3 200 kg CO₂/t, 670 €/t : Saeedi 2026) |
| `raccordement_existant`, `renforcement` | réseau → port : l'existant (Ålesund 32 MW pour tout le port, Mindelo 2 MW) et le renforcement à construire |
| `conso_port` | Ålesund : consommation propre du port, profil horaire 2024 du projet ORION (moyenne 1,14 MW, pointe 2,20 MW en janvier), répété chaque année, sur le même raccordement |
| `pv`, `batterie` | sur le site ; Ålesund aux coûts du projet ORION (batterie de 4 h, coût variable de 10 €/MWh déchargé), Mindelo aux coûts du TYNDP 2024 comme le cas J |
| `achat_reseau`, `achat_mgo` | achats au prix horaire (Ålesund : NO3 + acheminement + taxe de Linja) ou au tarif plat (Mindelo), et au prix du MGO, CO₂ compris |
| `hook_tarifs` | Ålesund : tarif de puissance de Linja sur la pointe de chaque mois (heures ouvrées, 6 h-23 h ; 2 666 €/MW l'été, 5 848 l'hiver) et coût variable de la batterie, ajoutés à l'objectif |

Objectif : coûts annuels (annuités à 8 %, coûts fixes, achats) plus le prix du CO₂ fois les émissions. Les navires en
rade (aucun poste libre) restent sur leurs groupes : leur coût et leurs émissions sont ajoutés hors optimisation, au
scénario comme au contrefactuel. Variante réglementaire : part minimale de 90 % de la demande à quai servie par le
shore power (`hook_part_ops`).

## Les escales (`escales.py`)

Ålesund : le scénario publié par le projet ORION (ci-dessus), lu par `depuis_zenodo` ; les variantes « autre tirage »
prennent les années voisines du jeu, la variante « trafic ×1,5 » y ajoute au hasard des escales d'une année voisine.

Mindelo : un générateur grossier : niveau annuel `n₀ (1+g)^(a−2025)` avec un aléa log-normal (σ = 0,15), escales
de Poisson réparties selon une saison mensuelle, arrivée, durée et puissance uniformes entre bornes, premier poste
libre à l'arrivée (allocation « par contrat » de Saeedi 2026, §6). Pour le remplacer, il suffit de rendre pour chaque
année un tableau `arrivee, duree_h, puissance_mw, poste`.

## Temps mesurés

Voir `results.json` (`resolutions`) : Ålesund ≈ 45 s par résolution depuis le 24/11/2026 (PV, batterie et tarif de
puissance, 1,2 M de colonnes), Mindelo 1 à 2 min (PV et batterie, 0,9 M de colonnes), sur un MacBook Pro M3 Max,
HiGHS 1.15.1.

## Limites

- **Escales** : à Ålesund, un scénario de trafic stable publié (pas une prévision), et la consommation propre du port
  de 2024 répétée chaque année ; à Mindelo, des escales simulées, dont le nombre de postes, les durées, la distribution
  des puissances, la tendance du trafic et le raccordement sont des choix du cas (`hypotheses.yaml` le dit, ligne par
  ligne).
- **Coût du renforcement** sans source relue (300 k€/MW, statut « mémoire ») ; CAPEX du shore power tiré de devis du
  port de Rotterdam (CE Delft 2022), 1 USD pris égal à 1 €, 1 MVA à 1 MW.
- **Émissions** : réseau norvégien à sa moyenne 2024 (Statnett), réseau cap-verdien en cycle de vie (Ember), constant
  jusqu'en 2050 ; MGO du réservoir à l'hélice.
- **Une année de trafic par année modélisée, prévision parfaite** ; 2045 et 2050 reprennent les prix NO3 de 2040 ;
  fenêtre du tarif de puissance lue en heure d'hiver ; pas de tarif de revente.

## Littérature

Fiches de lecture de Saeedi et al. 2026 et Gabrielii et al. 2025 : [`lectures.md`](lectures.md).
