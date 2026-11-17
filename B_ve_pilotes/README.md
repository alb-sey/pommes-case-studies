# Cas B — VE pilotés : que deviennent les heures à prix bas ?

Une voiture électrique peut recharger quand l'électricité est bon marché. Que rapporte ce pilotage, par voiture et par
an ? Et quand des millions de voitures visent les mêmes heures, restent-elles bon marché, ou la flotte crée-t-elle sa
propre pointe ?

**Périmètre.** Des voitures électriques en France, recharge « naturelle », non pilotée (le profil « Fixed » du TYNDP 2026, qui culmine à 13 h et met 42 % de
son énergie entre 10 h et 16 h : plutôt des heures creuses tarifaires que « chacun branche en rentrant ») ou pilotée (aux
heures les moins chères, tant que la voiture est branchée et que sa batterie couvre les trajets). Recharge simple
(V1G) : aucune voiture ne réinjecte. Coût de l'énergie seul : ni tarif d'acheminement, ni contrainte du réseau de
distribution, ni usure des batteries ; prévision parfaite de l'année. Un cas d'école, pas une prévision. Repart du
notebook `electric_vehicle_flexibility` de tp-pommes (2025), sur l'année 2021 et un « N03 » faux (voir plus bas).

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `preneur_de_prix` (une voiture face aux prix publiés), `france` (0 à 33 millions de voitures dans la France de 2035), `n03` (le mix N03 de RTE en 2050), `capacites_n03` |
| `grid.py` → `results.json` | les 28 résolutions de la page et du notebook |
| `figures.py` → `figures/` | `gain_{fr,en}.png`, `heures_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

**La flotte** (`pommes_cases.systeme_fr.Flotte`, données du TYNDP 2026 dans `data/systeme/`) : 16,6 millions de
voitures en 2035, 2 911 kWh par voiture et par an à la borne, 7,4 kW à domicile (70 %) ou 16 kW en voirie (30 %, une
borne pour deux voitures), rendement de charge 94 %, profils horaires de conduite et de connexion du TYNDP (semaine,
week-end). En pommes, une flotte pilotée est trois composants sur une ressource « énergie des VE » : une recharge
(électricité → énergie des VE) bornée heure par heure par les voitures branchées, une batterie (16 kWh par voiture que
le pilotage peut décaler, ≈ deux jours de trajets), la conduite (demande). La recharge naturelle est une demande fixe,
au profil de recharge non pilotée du TYNDP. Même énergie dans les deux cas.

**1. Preneur de prix.** Une voiture face aux 293 séries françaises de 2030 et 2040 des quatre jeux publiés (comme le
cas A), empilées par paquets de 25 dans une résolution. Gain = coût de la recharge naturelle − coût de la recharge
pilotée.

**2. La France de 2035.** La brique commune `pommes_cases.systeme_fr` (voir le cas C) : parc du TYNDP 2026 NT+ fixé,
trois années météo publiées (WS032, WS037, WS059), électrolyseurs qui consomment sous la valeur de l'hydrogène, voisins
au prix horaire du TYNDP (même année météo) avec une pente de 0,25 €/MWh par GW échangé, calée : le prix français du
modèle suit celui du TYNDP heure par heure (corrélation 0,95). De 0 à 33 millions de voitures, naturelles ou pilotées.
Gain par voiture = (coût du système en recharge naturelle − coût en recharge pilotée) / nombre de voitures. Variante :
voisins quatre fois moins profonds (1 €/MWh par GW).

**3. N03 de RTE en 2050**, corrigé (Futurs énergétiques 2050, rapport complet, février 2022, ch. 5, p. 204) : 51 GW de
nucléaire (24 historique + 27 nouveau), 70 GW de solaire, 43 GW d'éolien terrestre et 22 GW en mer, 13 GW de
flexibilités de la demande, 1 GW de batteries, 8 GW de STEP, 39 GW d'interconnexion ; consommation de 645 TWh dont
35,9 millions de VE et 50 TWh d'électrolyse (ch. 3, figure 3.22). Faute de demande horaire de 2050 dans `data/systeme`,
N03 est placé dans les trois années météo du TYNDP 2040 (forme de la demande, facteurs de charge, hydraulique,
disponibilité du nucléaire, prix des voisins), la demande ramenée au niveau de RTE.

**L'erreur du notebook de 2025.** Son « N03 » avait 39 GW de nucléaire (au lieu de 51) et 88 GW d'éolien terrestre :
88 GW est l'éolien total de N2 (52 terrestre + 36 en mer). Il avait aussi 7 GW de biomasse (≈ 2 chez RTE) et pas
d'éolien en mer.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python B_ve_pilotes/grid.py --rapide    # contrôle d'installation : séries centrales 2030, flotte du TYNDP, 3 résolutions, ≈ 30 s
python B_ve_pilotes/grid.py             # la grille : 28 résolutions, ≈ 7 min (MacBook Pro M3 Max)
python B_ve_pilotes/figures.py
python B_ve_pilotes/build_page.py       # → page.html, à ouvrir dans un navigateur
python B_ve_pilotes/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace B_ve_pilotes/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : la page et le notebook n'ont pas besoin de la grille. Temps mesurés (HiGHS, pommes 0.11.0,
17/11/2026) : 25 séries de prix empilées, 1,75 M variables, 16 s ; la France de 2035, trois années météo, 1,2 M
variables, 7 à 10 s.

## Ce que dit le cas

**Une voiture face aux prix publiés** (preneuse de prix) :

| jeu de prix | 2030, série centrale | 2040, série centrale | toutes les séries 2030 et 2040 |
|---|---|---|---|
| TYNDP 2024 | 59 € (56 → 36 €/MWh) | 97 € (65 → 31 €/MWh) | 25 à 98 € |
| TYNDP 2026 NT+ | 57 € (53 → 34 €/MWh) | 79 € (60 → 32 €/MWh) | 57 à 84 € |
| POMMES sur le TYNDP 2026 | 47 € (52 → 36 €/MWh) | 44 € (41 → 25 €/MWh) | 10 à 176 € |
| fos-sur-mer | 88 € (53 → 24 €/MWh) | 82 € (51 → 22 €/MWh) | 81 à 101 € |

(gain du pilotage par voiture et par an ; entre parenthèses, le prix moyen payé, naturel → piloté)

- Le pilotage économise **des dizaines d'euros par voiture et par an**, ≈ 40 % de la facture d'énergie au prix de
  gros. Le gain tient à la forme des prix (la profondeur et la fréquence des heures bon marché) plus qu'à leur niveau :
  fos-sur-mer, avec beaucoup d'heures au plancher, donne les gains les plus forts.

**Des millions de voitures dans la France de 2035** (moyenne des trois années météo) :

| voitures | recharge | heures sous 10 €/MWh | prix payé par les VE (€/MWh) | pointe de la recharge (GW) | gain par voiture (€/an) |
|---|---|---|---|---|---|
| 0 | – | 591 | – | – | – |
| 8 millions | naturelle / pilotée | 536 / 452 | 44,5 / 27,7 | 12 / 32 | 54 |
| 16,6 millions (TYNDP) | naturelle / pilotée | 452 / 301 | 45,6 / 30,4 | 25 / 51 | 52 |
| 25 millions | naturelle / pilotée | 376 / 169 | 46,6 / 33,2 | 38 / 68 | 49 |
| 33 millions | naturelle / pilotée | 286 / 93 | 47,9 / 35,5 | 51 / 76 | 47 |

- **Les heures bon marché fondent** : ≈ 600 heures sous 10 €/MWh sans VE, ≈ 300 avec les 16,6 millions de voitures
  pilotées du TYNDP, 70 à 140 avec 33 millions. Le prix payé par la flotte pilotée monte de 28 à 36 €/MWh.
- **La valeur du pilotage baisse peu** : de 54 à 47 € par voiture et par an (37 à 65 € selon l'année météo). Les
  voitures prennent la place des exports et des électrolyseurs, qui voulaient aussi ces heures, et le prix des voisins
  fait encore le prix français la plupart du temps. Avec des voisins quatre fois moins profonds, il ne reste que 12
  heures sous 10 €/MWh à 33 millions de voitures pilotées, et le gain tombe à 43 €.
- **La flotte pilotée crée sa propre pointe** : ≈ 50 GW de recharge simultanée pour 16,6 millions de voitures, deux fois
  la recharge naturelle, aux heures bon marché. Le système l'absorbe ; le réseau de distribution, que le cas ne voit
  pas, beaucoup moins.

**N03 corrigé** : le pilotage y vaut 63 à 84 € par voiture et par an, et les heures sous 10 €/MWh passent de ≈ 340 à
≈ 140. Ordre de grandeur seulement : ce N03 importe 130 à 160 TWh par an et déleste certaines années (jusqu'à 0,3 TWh),
parce que sa disponibilité du nucléaire (l'enveloppe de production du TYNDP 2040) et sa demande de 2050 ne
sont pas calées sur celles de RTE.

**Variante multi-nœuds** (`multi_noeuds.py` → `multi_noeuds.json`, ajoutée le 17/11/2026 avec le cas F ; hors de la
grille et de la page). Les mêmes flottes dans le multi-nœuds du cas F (`pommes_cases.europe` : la France et ses six
voisins modélisés, trois années météo de 2035 ; la recharge française du TYNDP retirée et remplacée par la flotte),
cinq résolutions de ≈ 2 min. Moyenne des trois années météo :

| voitures | recharge | heures sous 10 €/MWh | prix moyen FR (€/MWh) | gain par voiture (€/an) | prix moyen DE / ES (€/MWh) |
|---|---|---|---|---|---|
| 0 | – | 401 | 39,0 | – | 46,8 / 50,1 |
| 16,6 millions | naturelle / pilotée | 202 / 115 | 47,6 / 44,4 | 43 | 48,2 / 52,9 (pilotée) |
| 33 millions | naturelle / pilotée | 98 / 23 | 58,8 / 53,5 | 42 | 50,2 / 57,8 (pilotée) |

Les voisins modélisés réagissent : la flotte française relève leurs prix (l'Espagne de 50 à 53 €/MWh avec 16,6 millions
de voitures pilotées), et les heures bon marché fondent plus vite qu'avec des voisins au prix exogène (115 contre 301
avec la flotte du TYNDP pilotée) ; le gain du pilotage par voiture est ≈ 15 % plus bas (43 contre 52 €). Le multi-nœuds
part aussi de moins d'heures sous 10 €/MWh (401 contre 591 sans VE). Les deux modèles en ont moins que le TYNDP lui-même
(786 en moyenne des trois années météo, avec sa flotte de 16,6 millions de voitures, contre 115 à 452 ici) : ils
sous-estiment les heures à prix nul. Le message — la flotte remplit les heures bon marché, le gain par voiture résiste
— tient dans les deux.

## Limites

Prévision parfaite : la flotte sait à l'avance le prix et ses trajets de l'année. Une fenêtre de 16 kWh par voiture (choix
du cas ; le TYNDP laisse aux voitures pilotées l'essentiel de leurs 81 kWh). Pas de V2G ni de tarif d'acheminement ; le
calendrier (le 1er janvier est un vendredi) et la répartition navetteurs / non-navetteurs ne sont pas publiés par le
TYNDP. Dans le système de 2035, les voisins sont résumés par un prix horaire et une pente ; leur parc ne réagit pas
autrement à la flotte française. N03 : voir ci-dessus.
