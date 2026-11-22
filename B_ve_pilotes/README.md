# Cas B — VE pilotés : que deviennent les heures à prix bas ?

Une voiture électrique peut recharger quand l'électricité est bon marché. Que rapporte ce pilotage, par voiture et par
an ? Et quand des millions de voitures visent les mêmes heures, restent-elles bon marché, ou la flotte crée-t-elle sa
propre pointe ?

**Périmètre.** Des voitures électriques en France, recharge **pilotée** (aux heures les moins chères, tant que la voiture
est branchée et que sa batterie couvre les trajets) comparée à **deux recharges non pilotées** de même énergie, qui ne
représentent pas la même chose (voir « Les deux références »). Recharge simple (V1G) : aucune voiture ne réinjecte ;
pas de recharge au travail. Coût de l'énergie seul : ni tarif d'acheminement, ni contrainte du réseau de distribution,
ni usure des batteries ; prévision parfaite de l'année. Un cas d'école, pas une prévision. Repart du notebook
`electric_vehicle_flexibility` de tp-pommes (2025), sur l'année 2021 et un « N03 » faux (voir plus bas).

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | `preneur_de_prix` (une voiture face aux prix publiés), `france` (0 à 33 millions de voitures dans la France de 2035), `n03` (le mix N03 de RTE en 2050), `capacites_n03` |
| `grid.py` → `results.json` | les 28 résolutions de la page et du notebook (dont les deux références non pilotées) |
| `multi_noeuds.py` → `multi_noeuds.json` | la variante multi-nœuds (voisins modélisés), 15 résolutions d'une année météo chacune, sur la page |
| `figures.py` → `figures/` | `gain_{fr,en}.png`, `heures_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

**La flotte** (`pommes_cases.systeme_fr.Flotte`, données du TYNDP 2026 dans `data/systeme/`) : 16,6 millions de
voitures en 2035, 2 911 kWh par voiture et par an à la borne, 7,4 kW à domicile (70 %) ou 16 kW en voirie (30 %, une
borne pour deux voitures), rendement de charge 94 %, profils horaires de conduite et de connexion du TYNDP (semaine,
week-end). Ce que compte le TYNDP (`EV_ETM_DATA.xlsx`) : les voitures particulières seulement, 16 900 km par voiture
et par an à 17,2 kWh/100 km, plus qu'une voiture française moyenne (≈ 12 000 km, statut mémoire) ; les gains sont
donc aussi donnés en €/MWh. En pommes, une flotte pilotée est trois composants sur une ressource « énergie des VE » :
une recharge (électricité → énergie des VE) bornée heure par heure par les voitures branchées, une batterie (16 kWh
par voiture que le pilotage peut décaler, ≈ deux jours de trajets), la conduite (demande). Toute la flotte est
pilotée, ou aucune ; le TYNDP n'en pilote que 15 % en 2035.

**Les deux références** (même énergie que la flotte pilotée ; `systeme_fr.recharge_naturelle`, profil `arrivee` ou
`tyndp`) :

- **la recharge à l'arrivée** (`systeme_fr.recharge_arrivee`) : les mêmes voitures, mêmes profils de conduite et de
  branchement, mêmes bornes ; chacune charge dès qu'elle se branche, à pleine puissance, jusqu'à avoir rendu
  l'énergie de ses trajets. Quatre groupes (domicile ou voirie, navetteurs ou non) ; les arrivées sont les hausses de
  la part branchée d'une heure à l'autre ; l'énergie de conduite d'une journée (5 h → 5 h) est partagée entre ses
  arrivées. Pic à 17 h, 71 % de l'énergie entre 17 h et 23 h, 39 GW au plus pour 16,6 millions de voitures. C'est une
  solution admissible de la flotte pilotée (0 heure hors de l'enveloppe des voitures branchées, état de charge dans une
  amplitude de 106 GWh pour une fenêtre de 265) : le gain contre elle est ce que le pilotage seul rapporte. Une borne
  haute de la recharge spontanée : toutes les voitures ne se branchent pas chaque soir ;
- **le profil « Fixed » du TYNDP 2026** : la recharge non pilotée du scénario, pic à 13 h, 42 % de l'énergie entre
  10 h et 16 h, des heures creuses tarifaires plutôt que « chacun branche en rentrant ». Ce n'est pas la même flotte :
  il sort 43 h (0,06 TWh) de l'enveloppe des voitures branchées de la flotte pilotée et demande à leurs batteries une
  amplitude de 860 GWh, contre une fenêtre de 265 GWh. C'était la seule référence avant la relecture de novembre 2026.

Les deux références tiennent dans une même résolution (six années d'exploitation : trois années météo × deux profils).

**Le coût du système** est l'objectif complet du solveur : le coût annualisé de pommes (`annualised_totex`) plus les
primes des paliers d'échange que le crochet `exchange_hook` ajoute à l'objectif (`systeme_fr.primes_echange`,
`cout_objectif_meur` de `bilan`) ; la grille vérifie que leur somme redonne la valeur de l'objectif. Le coût
annualisé seul oubliait ces primes (sur WS032, 62,7 € par voiture au lieu de 59,5).

**La pointe de la recharge pilotée** n'est pas unique : à coût égal, la flotte peut charger plus ou moins fort aux mêmes
heures. Le crochet `systeme_fr.recharge_peak_hook` ajoute 1 € par MW de pointe à l'objectif : parmi les solutions de
coût minimal, le solveur prend celle dont la pointe est la plus basse (le coût ne peut bouger de plus de 1 € × la
pointe, < 0,1 M€).

**1. Preneur de prix.** Une voiture face aux 293 séries françaises de 2030 et 2040 des quatre jeux publiés (comme le
cas A), empilées par paquets de 25 dans une résolution. Gain = coût de la recharge de référence − coût de la recharge
pilotée.

**2. La France de 2035.** La brique commune `pommes_cases.systeme_fr` (voir le cas C) : parc du TYNDP 2026 NT+ fixé,
trois années météo publiées (WS032, WS037, WS059), électrolyseurs qui consomment sous la valeur de l'hydrogène (60 €/MWh),
voisins au prix horaire du TYNDP (même année météo) avec une pente de 0,25 €/MWh par GW échangé, calée : le prix français
du modèle suit celui du TYNDP heure par heure (corrélation 0,95). De 0 à 33 millions de voitures (`tailles`), pilotées
ou non. Deux grandeurs par voiture : la **valeur pour le système** (coût du système avec la référence − coût avec la
flotte pilotée, divisé par le nombre de voitures, avec la part de **défaillance évitée**, comptée à 3 000 €/MWh) et
l'**économie sur la facture** ((prix payé avec la référence − prix payé pilotée) × électricité de la voiture). Variante :
voisins quatre fois moins profonds (`pente_forte`, 1 €/MWh par GW).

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

`results.json` est versionné : la page et le notebook n'ont pas besoin de la grille. Temps mesurés (HiGHS, pommes
0.11.0, 17/11/2026, grille de 28 résolutions en 7 min, 9,5 Go de mémoire au plus) : 23 à 26 séries de prix empilées,
1,6 à 1,8 M variables, 12 à 13 s ; la France de 2035, trois années météo, 1,1 M variables, 6 à 10 s ; les deux références
ensemble (six années d'exploitation), 2,1 M variables, 15 à 17 s.

## Ce que dit le cas

**Une voiture face aux prix publiés** (preneuse de prix) : gain du pilotage par voiture et par an, contre le profil
Fixed du TYNDP (contre la recharge à l'arrivée entre parenthèses) :

| jeu de prix | 2030, série centrale | 2040, série centrale | toutes les séries 2030 et 2040 |
|---|---|---|---|
| TYNDP 2024 | 61 € (116 €) | 96 € (185 €) | 25 à 96 € (45 à 185 €) |
| TYNDP 2026 NT+ | 54 € (98 €) | 67 € (136 €) | 54 à 80 € (98 à 150 €) |
| POMMES sur le TYNDP 2026 | 45 € (81 €) | 40 € (75 €) | 11 à 171 € (21 à 300 €) |
| fos-sur-mer | 82 € (175 €) | 79 € (152 €) | 77 à 95 € (146 à 197 €) |

- Le pilotage économise **des dizaines d'euros par voiture et par an** : 33 % de la facture d'énergie au prix de gros en
  médiane contre le profil du TYNDP, 47 % contre la recharge à l'arrivée (le prix payé passe de ≈ 53, ou ≈ 71 à
  l'arrivée, à ≈ 35 €/MWh pour les séries centrales de 2030).
- **Le gain en euros suit surtout le niveau des prix** : sur les 293 séries, il est corrélé à 0,87 avec le prix moyen
  et à 0,02 seulement avec le nombre d'heures sous 10 €/MWh. La **part** de la facture économisée suit la forme des prix
  (corrélation 0,73 avec leur coefficient de variation horaire). fos-sur-mer donne les gains les plus forts parmi les
  séries centrales de 2030 ; le jeu POMMES va de 11 € (gaz à 15 €/MWh) à 171 € (gaz à 65 €/MWh) : le niveau, encore.

**Des millions de voitures dans la France de 2035** (moyenne des trois années météo ; gains contre le profil Fixed du
TYNDP) :

| voitures | recharge | heures sous 10 €/MWh | prix payé par les VE (€/MWh) | pointe de la recharge (GW) | valeur pour le système (€/voiture/an) | économie sur la facture (€/voiture/an) |
|---|---|---|---|---|---|---|
| 0 | – | 591 | – | – | – | – |
| 8 millions | Fixed / pilotée | 536 / 443 | 44,5 / 28,6 | 12 / 27 | 49 (16,7 €/MWh) | 46 |
| 16,6 millions (TYNDP) | Fixed / pilotée | 452 / 275 | 45,6 / 31,1 | 25 / 50 | 46 (15,9 €/MWh) | 42 |
| 25 millions | Fixed / pilotée | 376 / 132 | 46,6 / 33,6 | 38 / 69 | 44 (15,2 €/MWh) | 38 |
| 33 millions | Fixed / pilotée | 286 / 64 | 47,9 / 36,0 | 51 / 77 | 42 (14,6 €/MWh) | 34 |

- **Les heures bon marché fondent** : ≈ 590 heures sous 10 €/MWh sans VE, ≈ 275 avec les 16,6 millions de voitures du
  TYNDP pilotées, 34 à 98 avec 33 millions. Le prix payé par la flotte pilotée monte de 29 à 36 €/MWh.
- **La valeur pour le système baisse de 14 %** de 8 à 33 millions de voitures (49 → 42 €, 36 à 56 € selon l'année
  météo à 16,6 millions), **l'économie sur la facture de 26 %** (46 → 34 €) : le pilotage reste utile au système, mais
  le conducteur en voit de moins en moins, parce que la flotte relève elle-même le prix des heures où elle charge.
- **Les voitures prennent la place des exports et appellent des imports** : de 0 à 33 millions de voitures pilotées, les
  exports passent de 95 à 64 TWh, les imports de 15 à 46 TWh ; l'électrolyse ne cède presque rien (36,4 → 34,0 TWh).
  Avec des voisins quatre fois moins profonds, il ne reste que 6 heures sous 10 €/MWh à 33 millions de voitures
  pilotées, et la valeur tombe à 38 €.
- **Contre la recharge à l'arrivée, le pilotage vaut bien plus**, parce que le parc de 2035 ne sert pas une recharge du
  soir de cette taille : 101 € par voiture à 8 millions (dont 5 € de défaillance évitée, 0,01 TWh délestés par an avec la
  recharge à l'arrivée), 172 € à 16,6 millions dont 70 € (0,4 TWh délestés), 1 067 € à 33 millions dont 953 € (10,5 TWh
  délestés, une pointe de recharge de 78 GW à 17 h). Hors défaillance évitée, 96 à 114 €. L'économie sur la facture
  contre cette référence (118 à 3 520 €) n'a pas de sens au-delà de 8 millions : elle compte des heures payées au
  plafond.
- **La flotte pilotée crée sa propre pointe** : 50 GW de recharge simultanée au moins pour 16,6 millions de voitures
  (la plus basse des solutions de coût minimal ; une autre solution de même coût peut charger plus fort), deux fois le
  profil du TYNDP, aux heures bon marché. Le système l'absorbe ; le réseau de distribution, que le cas ne voit pas,
  beaucoup moins.

**N03 corrigé** : contre le profil du TYNDP, le pilotage y vaut 64 à 82 € par voiture et par an, dont 0 à 20 € de
défaillance évitée (WS065 : 0,24 TWh délestés en moins), et les heures sous 10 €/MWh passent de ≈ 340 à ≈ 95. Contre la
recharge à l'arrivée, ce N03 déleste 14 à 16 TWh par an : le gain (1 329 à 1 494 €, dont 1 196 à 1 370 € de défaillance
évitée) ne dit que cela. Ordre de grandeur seulement : ce N03 importe 126 à 157 TWh par an et déleste certaines années
même piloté, parce que sa disponibilité du nucléaire (l'enveloppe de production du TYNDP 2040) et sa demande de 2050 ne
sont pas calées sur celles de RTE.

**Variante multi-nœuds** (`multi_noeuds.py` → `multi_noeuds.json`, sur la page depuis le 22/11/2026). Les mêmes
flottes dans le multi-nœuds du cas F (`pommes_cases.europe` : la France et ses six voisins modélisés ; la recharge
française du TYNDP est retirée de la demande et remplacée par la flotte). Comme la grille, le gain est mesuré
**contre la recharge à l'arrivée** et sur l'**objectif complet** du solveur ; une année météo par résolution (15
résolutions d'environ 25 à 35 s, ≈ 9 min au total), pour que l'objectif vaille exactement le coût de cette année.
Moyenne des trois années météo de 2035 :

| voitures | recharge | heures sous 10 €/MWh | prix moyen FR (€/MWh) | prix moyen DE / ES (€/MWh) | gain par voiture (€/an) |
|---|---|---|---|---|---|
| 0 | – | 401 | 39,0 | 46,8 / 50,1 | – |
| 16,6 millions | à l'arrivée | 354 | 69,4 | 50,6 / 58,4 | – |
| 16,6 millions | pilotée | 85 | 44,4 | 48,1 / 52,7 | 190 |
| 33 millions | à l'arrivée | 323 | 249,0 | 53,4 / 64,8 | – |
| 33 millions | pilotée | 11 | 53,4 | 50,2 / 57,7 | 1 136 |

Les voisins modélisés réagissent : la flotte française relève leurs prix, et les heures bon marché fondent plus vite
qu'avec des voisins au prix exogène (à 16,6 millions de voitures pilotées : 85 heures sous 10 €/MWh en multi-nœuds
contre 275 en France seule à pente calée ; la recharge à l'arrivée y coûte aussi plus cher — 69,4 €/MWh de prix moyen
et de la défaillance — donc le gain contre elle y est un peu plus haut : 190 contre 172 €/voiture/an). Le multi-nœuds
part aussi de moins d'heures sous 10 €/MWh (401 contre 591 sans VE en France seule). Les deux modèles en ont moins
que le TYNDP lui-même (786 en moyenne des trois années météo, avec sa flotte de 16,6 millions de voitures) : ils
sous-estiment les heures à prix nul. Le message — la flotte remplit les heures bon marché — tient dans les deux.

## Limites

- Prévision parfaite : la flotte sait à l'avance le prix et ses trajets de l'année.
- Pas de recharge au travail : en semaine, de 6 h à 15 h, 10 % des voitures seulement sont branchées (profils du TYNDP).
- Toute la flotte pilotée ou aucune (le TYNDP en pilote 15 % en 2035) ; une fenêtre de 16 kWh par voiture (choix du cas ;
  le TYNDP laisse aux voitures pilotées l'essentiel de leurs 81 kWh) ; 16 900 km par voiture et par an (TYNDP).
- Les prix du modèle ne descendent jamais sous 0 €/MWh (écrêtement gratuit) et plafonnent à 3 000 €/MWh (défaillance) :
  la défaillance évitée est comptée à ce prix.
- La demande hors VE est fixe ; les voisins sont résumés par un prix horaire et une pente : leur parc ne réagit pas
  autrement à la flotte française (la variante multi-nœuds ci-dessus le montre : les heures bon marché y fondent plus
  vite).
- Le modèle a moins d'heures à prix bas que le TYNDP lui-même (452 heures sous 10 €/MWh avec la flotte du TYNDP au profil
  Fixed, contre 786 dans les prix du TYNDP 2026 de 2035) : il sous-estime la valeur des heures à prix nul.
- Pas de V2G ni de tarif d'acheminement ; le jour de la semaine du 1er janvier (un lundi, déduit de la demande native
  du TYNDP) et la répartition navetteurs / non-navetteurs ne sont pas publiés par le TYNDP. N03 : voir ci-dessus.
