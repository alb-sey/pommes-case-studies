# Cas 1 — Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ?

**Le récit : [`notebook.ipynb`](notebook.ipynb)** (en anglais, exécuté avec ses sorties). Pour qui ne code pas :
[`tableur.xlsx`](tableur.xlsx) (heures, coûts, contrat, verdicts, en formules).

En France, les parcs solaires et éoliens des appels d'offres de l'État sont payés par une forme de contrat pour
différence : un prix d'exercice fixé d'avance ; quand le prix du marché est plus bas, l'État verse l'écart, quand il est
plus haut, le producteur le rend. Le contrat rend le financement moins cher, mais l'État prend le risque du prix. Sous
les futurs de prix publiés pour la France, ce contrat coûte-t-il à l'État plus ou moins, en moyenne, que ce qu'il fait
gagner en financement ? Et quel risque reste au producteur ?

**Périmètre.** Un MW de solaire au sol, d'éolien terrestre ou d'éolien en mer posé, en France, mis en service en 2030
ou en 2040 ; le parc ne change pas le prix (preneur de prix) ; revenus de l'énergie seule (ni mécanisme de capacité, ni
garanties d'origine, ni services système) ; profils de production nationaux, de la même année météo que les prix ; taux
de rentabilité avant impôt. **Pas d'optimisation** : des sommes heure par heure. Un cas d'école, pas une prévision.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le code les lit |
| `analyse.py` | la valeur captée (`valeur`, `meteo_croisee`), le coût de l'année de mise en service (`couts`, `annuite`), la trajectoire de revenus et le TRI (`annuel`, `trajectoire`, `tri`), le contrat (`prix_exercice`, `verdict`, `annees_meteo`), ses formes (`REGLES`, `evaluer`), le témoin (`temoin_pointe`), le classeur (`export_tableur`) |
| `grid.py` → `results.json`, `results.csv`, `tableur.xlsx` | tous les nombres du notebook et du README (aucune résolution) ; `results.csv` : les 112 verdicts |
| `etage2.py` → `etage2.json` | le second étage, pour les groupes rapides : du solaire ou de l'éolien ajouté dans le modèle à plusieurs pays du cas F (résolutions HiGHS précalculées) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |
| `page_modele.html` | le squelette du gabarit ; pas de page « jouer » avant le cours |

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python 01_contrat/grid.py            # results.json, results.csv, tableur.xlsx : 7 s (5,3 s de calcul)
python 01_contrat/make_notebook.py
jupyter nbconvert --to notebook --execute --inplace 01_contrat/notebook.ipynb    # 11 s
python tests/test_cas_1.py           # ou : pytest tests/test_cas_1.py
python 01_contrat/etage2.py          # facultatif : le second étage, résolutions une par une (voir plus bas)
```

Temps mesurés le 23/11/2026 sur un MacBook Pro M3 Max (36 Go) chargé par d'autres calculs. Le test commun
(`tests/test_cases.py`, tous les cas) prend environ 20 min ; `tests/test_cas_1.py` seul, 3 s.

## La méthode, en quatre étapes

1. **La valeur captée.** Le prix capté d'une filière est la moyenne des prix pondérée par sa production ; divisé par le
   prix moyen, il donne le facteur de valeur. Prix : TYNDP 2026 National Trends+ (NT+, le scénario central du plan
   décennal du réseau européen, version provisoire de juin 2026) et POMMES sur les mêmes hypothèses (étage 1). Profils :
   PECD 2026, la même année météo que les prix (`data/meteo`).
2. **Le coût de l'année de mise en service.** RTE (2026) donne des coûts de 2024 (€ 2025, hors raccordement) et de
   premières estimations de leur évolution d'ici 2050 (−15 % sur le matériel du solaire, −50 % sur celui de l'éolien
   terrestre, −30 % en mer) ; le cas les interpole en ligne droite. Les coûts du cas D (TYNDP 2024) forment un second
   axe, pour le solaire et l'éolien terrestre.
3. **Le taux de rentabilité.** Un parc vit 25 ans : le revenu pondéré de chaque année cible d'un futur (2030, 2035,
   2040, et 2050 pour le TYNDP 2026) est relié en ligne droite et tenu ensuite. Le taux de rentabilité interne (TRI)
   est le taux auquel ces revenus, moins les OPEX, remboursent juste l'investissement.
4. **Le contrat.** Prix d'exercice = annuité à 4 % ÷ production moyenne des 90 profils français (30 années météo ×
   2030, 2035, 2040). Chaque année, l'État paie Σ (prix d'exercice − prix) × production, positif ou négatif. Son coût
   moyen sur la vie du parc (lissé à 4 %) est comparé à l'**économie de financement** : l'annuité à 8 % (un parc vendu
   au marché) moins l'annuité à 4 % (sous contrat). En dessous, le contrat agit surtout comme une assurance qui rend le
   financement moins cher ; au-dessus, il est d'abord une subvention.

Sept futurs : TYNDP 2026 NT+, et l'étage 1 avec les hypothèses du TYNDP ou la trajectoire française (PPE), gaz à 15, 30
ou 65 €/MWh. Les jeux TYNDP 2024 et fos-sur-mer n'ont pas de profil de même météo : ils montrent le piège, pas le
verdict.

## Ce que donne le calcul

**Valeur captée.** Sous le TYNDP 2026 NT+, le facteur de valeur pondéré du solaire passe de 0,578 en 2030 à 0,459 en
2040, celui de l'éolien terrestre de 0,835 à 0,733, celui de l'éolien en mer de 0,909 à 0,852. C'est en partie la
cannibalisation (le solaire double) ; l'éolien et le nucléaire grandissent aussi, et les heures sous 5 €/MWh passent de
208–357 à 898–989.

**Le piège des météos croisées.** Sur les 30 années météo de l'étage 1, croiser chaque série de prix avec le profil
d'une autre année fait passer le facteur de valeur médian de l'éolien terrestre de 0,874 à 1,057 en 2030, et de 0,757
à 1,133 en 2040 ; le solaire bouge à peine (0,660 → 0,682).

**Le verdict, parcs mis en service en 2030, coûts de RTE** (€/kW/an lissés à 4 % sur 25 ans) :

| | solaire au sol | éolien terrestre | éolien en mer |
|---|---:|---:|---:|
| CAPEX en 2030 (€/kW) | 789 | 1 515 | 3 845 |
| annuité à 4 % / 8 % | 71,7 / 97,0 | 137,1 / 185,7 | 341,7 / 465,0 |
| économie de financement | 25,3 | 48,6 | 123,3 |
| prix d'exercice (€/MWh) | 58,6 | 54,3 | 82,8 |
| coût du contrat pour l'État, TYNDP 2026 NT+ | 36,7 | 24,1 | 130,7 |
| idem, étage 1, hypothèses du TYNDP, gaz 15 / 30 / 65 | 49,3 / 43,4 / 30,2 | 68,7 / 51,0 / 11,0 | 218,5 / 184,8 / 109,2 |
| idem, étage 1, trajectoire PPE, gaz 15 / 30 / 65 | 50,9 / 46,1 / 34,6 | 74,3 / 60,4 / 26,4 | 229,4 / 202,1 / 136,0 |
| TRI sans contrat, TYNDP 2026 NT+ | −4,6 % | 1,1 % | −2,7 % |

- **Éolien terrestre** : le contrat coûte moins que l'économie de financement sous le TYNDP 2026 NT+ et au gaz à
  65 €/MWh, plus au gaz à 15 et 30. Mis en service en 2040 (1 252 €/kW), il ne coûte plus que 0,5 €/kW/an sous le
  TYNDP 2026 NT+, et ne dépasse l'économie (40,2) qu'au gaz à 15 €/MWh. **Solaire** : au-dessus dans tous les futurs.
  **Éolien en mer** : au-dessus, sauf au gaz à 65 €/MWh (hypothèses du TYNDP).
- **La source des coûts décide autant que les prix** : avec les coûts du cas D (solaire à 376,2 €/kW sur 40 ans,
  éolien terrestre à 1 029,6 €/kW sur 30 ans), le TRI sans contrat sous le TYNDP 2026 NT+ vaut 6,2 % pour le solaire et
  8,1 % pour l'éolien terrestre. Avec les coûts de 2024 figés, l'éolien terrestre tombe à 0,2 %.
- **Le risque qui reste au producteur** : éolien terrestre mis en service en 2030, année 2040, 30 années météo de
  l'étage 1 (gaz du TYNDP) : le contrat coûte à l'État de 0,7 à 109,3 €/kW/an selon l'année, et le producteur encaisse
  de 110,8 à 156,7 pour une annuité de 137,1.
- **Les formes du contrat** (même cas, même prix d'exercice) : payé sur la production réelle, il coûte en moyenne
  66,2 €/kW/an à l'État ; sans paiement aux heures à prix nul, 61,0 ; « financier », sur une production de référence
  fixée d'avance, 23,5, mais la recette du producteur va alors de 21,6 à 131,9.
- **Le témoin** : sous le TYNDP 2026 NT+ de 2030 (WS003), une turbine de pointe à 110 €/MWh ne gagne que 2 843 €/MW/an
  sur 199 heures, pour une annuité de 32 006 ; aucune heure à 1 000 €/MWh ou plus. Le parc NT+ est imposé par les
  politiques nationales, pas choisi par un marché : le revenu manque à toutes les filières, pas seulement aux
  renouvelables.

## Le second étage : et si les parcs faisaient baisser le prix ?

Pour les groupes rapides. Le cœur suppose que le parc ne change pas le prix, alors que le contrat sert à en faire
construire beaucoup. `etage2.py` ajoute 10, 20 puis 40 GW de solaire, d'éolien terrestre ou d'éolien en mer en France
dans le modèle à plusieurs pays du cas F (sept zones modélisées, parc du TYNDP 2026 NT+, 2035, année météo WS037), et
relit le paiement du contrat d'un parc mis en service en 2035 (prix d'exercice : 57,3 €/MWh pour le solaire, 50,3 pour
l'éolien terrestre, 80,0 en mer). Dix résolutions HiGHS précalculées dans `etage2.json` (3,2 millions de variables
chacune, 45 s à 2 min, 9 min en tout ; ≈ 5 Go de mémoire d'après le README du cas F) :

| ajout en France | solaire : facteur de valeur | solaire : paiement (€/kW/an) | éolien terrestre : facteur de valeur | éolien terrestre : paiement | éolien en mer : facteur de valeur | éolien en mer : paiement |
|---|---:|---:|---:|---:|---:|---:|
| + 0 GW | 0,605 | 40,8 | 0,783 | 54,6 | 0,877 | 201,3 |
| + 10 GW | 0,552 | 44,3 | 0,751 | 66,4 | 0,843 | 234,0 |
| + 20 GW | 0,514 | 46,7 | 0,721 | 75,6 | 0,821 | 253,7 |
| + 40 GW | 0,441 | 51,0 | 0,693 | 87,4 | 0,799 | 278,3 |

À +40 GW, le contrat coûte 25 % de plus pour le solaire, 60 % pour l'éolien terrestre, 38 % pour l'éolien en mer : le
prix moyen français tombe de 39,1 à 34,5 €/MWh avec le solaire, à 27,1 avec l'éolien terrestre, à 21,0 avec l'éolien en
mer. On lit des écarts, pas des niveaux : le multi-nœuds de départ n'est pas le prix publié (39,1 contre 42,0 €/MWh ;
215 heures sous 5 €/MWh contre 673). Le paiement est compté sur la production possible, sans retirer ce que le modèle
écrête. Ne pas faire ce calcul avec la brique France seule (`pommes_cases.systeme_fr`) : son prix recopie celui des
voisins, et le parc ajouté n'y ferait presque rien bouger.

## Limites

- **Preneur de prix** : les parcs ajoutés ne changent pas le prix (le second étage lève cette hypothèse).
- **Prix de modèle** : plancher à 0 €/MWh (aucune heure négative, quand le marché en a eu 513 en 2025), peu d'heures de
  rareté, prévision parfaite d'une année.
- **Profils nationaux** : pas un site ; un parc réel capte un peu plus ou un peu moins.
- **Coûts** : les évolutions de RTE sont des propositions soumises à consultation, appliquées ici à toute une catégorie
  (CAPEX matériel, OPEX) ; durée de vie de 25 ans et chantier d'un an (conventions AIE-AEN).
- **Euros** : les jeux de prix ne disent pas toujours leur année d'euros, les coûts sont en € 2025 ; ± 5 % de revenu
  déplacent le TRI de l'éolien terrestre (TYNDP 2026 NT+, 2030) de 1,15 % à 0,54 ou 1,73 %.
- **TRI avant impôt**, comparé à des taux de référence après impôt ; revenus de l'énergie seule.
- **Futurs** : l'étage 1 s'arrête en 2040, son revenu est ensuite tenu constant.

## Pistes

Celles de la carte (`card.yaml`) : le second étage (`etage2.py`), les heures négatives, le prix d'exercice d'un
contrat financier, le nucléaire (EPR2), le solaire avec batterie (cas A). Liens : cas 2 (prix d'un parc choisi par un
modèle d'investissement), cas 3 (le verdict tient-il sur le prix d'un modèle simplifié ?), cas A, D et F.

## Sources

- Prix : ENTSO-E & ENTSOG, TYNDP 2026 Scenarios (version provisoire de juin 2026) et TYNDP 2024 Scenarios, CC BY 4.0 ;
  R. Girard, prix de l'électricité, modèle POMMES sur les scénarios TYNDP 2026 NT+ (étage 1), CC BY 4.0 ; étude
  fos-sur-mer (Jodry et al., Energy Policy 2026), MIT. Profils : PECD 2026 (ENTSO-E & ENTSOG, CC BY 4.0).
- Coûts : RTE (avril 2026), actualisation des Futurs énergétiques 2050, consultation publique, annexes, onglet « Coûts
  hors nucléaire » ; AIE-AEN (2020), *Projected Costs of Generating Electricity* (durées) ; cas D (TYNDP 2024 via
  pommes-tyndp).
- Contrats : règlement (UE) 2024/1747, article 19 quinquies inséré dans le règlement (UE) 2019/943 (contrats sur
  différence bidirectionnels pour les contrats conclus à partir du 17 juillet 2027).
- Heures négatives : RTE, Bilan électrique 2025 (513 heures).
