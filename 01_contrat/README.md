# Cas 1 — Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ?

**Le récit : [`notebook.ipynb`](notebook.ipynb)** (en anglais, exécuté avec ses sorties). Pour qui ne code pas :
[`tableur.xlsx`](tableur.xlsx) (paramètres, heures, coûts, contrat, trajectoire et TRI, années météo, verdicts, en
formules).

En France, les parcs solaires et éoliens des appels d'offres de l'État sont payés par une forme de contrat pour
différence : un prix d'exercice (le prix garanti au producteur) est fixé d'avance ; quand le prix du marché est plus
bas, l'État verse l'écart, quand il est plus haut, le producteur le rend. Le contrat rend le financement moins cher,
mais l'État prend le risque du prix. Sous les futurs de prix publiés pour la France, ce contrat coûte-t-il à l'État
plus ou moins, en moyenne, que ce qu'il fait gagner en financement ? Et quel risque reste au producteur ?

**Périmètre.** Un MW de solaire au sol, d'éolien terrestre ou d'éolien en mer posé, en France, mis en service en 2030
ou en 2040 ; le parc ne change pas le prix (preneur de prix) ; revenus de l'énergie seule (ni mécanisme de capacité, ni
garanties d'origine, ni services système) ; profils de production nationaux, de la même année météo que les prix ; taux
de rentabilité avant impôt. **Pas d'optimisation** : des sommes heure par heure. Un cas d'école, pas une prévision.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le code les lit |
| `analyse.py` | la valeur captée (`valeur`, `meteo_croisee`), le coût de l'année de mise en service (`couts`, `annuite`), la trajectoire de revenus et le TRI (`annuel`, `trajectoire`, `tri`), le contrat (`prix_exercice`, `verdict`, `taux_equilibre`, `robustesse`, `annees_meteo`), ses formes (`REGLES`, `evaluer`), le témoin (`temoin_pointe`), le classeur (`export_tableur`) |
| `grid.py` → `results.json`, `results.csv`, `tableur.xlsx` | tous les nombres du notebook et du README (aucune résolution) ; `results.csv` : les 112 verdicts |
| `etage2.py` → `etage2.json` | le second étage, pour les groupes rapides : du solaire ou de l'éolien ajouté dans le modèle à plusieurs pays du cas F (dix résolutions HiGHS précalculées) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |
| `page_modele.html` | le squelette du gabarit ; pas de page « jouer » avant le cours |

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python 01_contrat/grid.py            # results.json, results.csv, tableur.xlsx : 6 s, 2 Go de mémoire
python 01_contrat/make_notebook.py
jupyter nbconvert --to notebook --execute --inplace 01_contrat/notebook.ipynb    # 7 s
python tests/test_cas_1.py           # 2 s
python 01_contrat/etage2.py          # facultatif : les dix résolutions du second étage, une par une : 5 min 23 s
```

Temps mesurés le 23/11/2026 sur un MacBook Pro M3 Max (36 Go) chargé par d'autres calculs. `results.json` et
`etage2.json` notent le commit sur lequel ils ont été calculés (suffixé de « + modifs » si `01_contrat/` avait des
changements non commités) et l'empreinte des fichiers dont ils dépendent : le test vérifie qu'ils viennent d'un arbre
commité et que ces fichiers n'ont pas changé depuis.

## La méthode, en quatre étapes

1. **La valeur captée.** Le prix capté d'une filière est la moyenne des prix pondérée par sa production ; divisé par le
   prix moyen, il donne le facteur de valeur. Prix : TYNDP 2026 National Trends+ (NT+, le scénario central du plan
   décennal du réseau européen, version provisoire de juin 2026) et l'étage 1 (les prix que calcule le modèle POMMES,
   à 16 zones, sur les hypothèses du TYNDP 2026 NT+). Profils : PECD 2026, la même année météo que les prix
   (`data/meteo`).
2. **Le coût de l'année de mise en service.** RTE (2026) donne des coûts de 2024 (€ 2025, hors raccordement) et de
   premières estimations de leur évolution d'ici 2050 (−15 % sur le matériel du solaire, −50 % sur celui de l'éolien
   terrestre, −30 % en mer) ; le cas les interpole en ligne droite. Les coûts du cas D (TYNDP 2024, lus dans
   `D_electrolyseur/hypotheses.yaml`) forment un second axe, pour le solaire et l'éolien terrestre.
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

**Valeur captée.** Sous le TYNDP 2026 NT+, le facteur de valeur pondéré du solaire passe de 0,578 en 2030 à 0,458 en
2040, celui de l'éolien terrestre de 0,835 à 0,733, celui de l'éolien en mer de 0,909 à 0,852. C'est en partie la
cannibalisation (le solaire double) ; l'éolien et le nucléaire grandissent aussi, et les heures sous 5 €/MWh passent de
208–357 à 898–989.

**Le piège des météos croisées.** Sur les 30 années météo de l'étage 1, croiser chaque série de prix avec le profil
d'une autre année fait passer le facteur de valeur médian de l'éolien terrestre de 0,874 à 1,057 en 2030, et de 0,757
à 1,133 en 2040 ; le solaire bouge à peine (0,660 → 0,682).

**Coûts et prix d'exercice** (coûts de RTE, €/kW/an lissés à 4 % sur 25 ans) :

| | solaire au sol | éolien terrestre | éolien en mer |
|---|---:|---:|---:|
| CAPEX en 2030 / en 2040 (€/kW) | 789 / 756 | 1 515 / 1 252 | 3 845 / 3 569 |
| annuité à 4 % / 8 %, mise en service 2030 | 71,7 / 97,0 | 137,1 / 185,7 | 341,7 / 465,0 |
| annuité à 4 % / 8 %, mise en service 2040 | 68,4 / 92,7 | 116,8 / 157,0 | 318,3 / 432,8 |
| économie de financement, 2030 / 2040 | 25,3 / 24,3 | 48,6 / 40,2 | 123,3 / 114,5 |
| prix d'exercice, 2030 / 2040 (€/MWh) | 58,6 / 55,9 | 54,3 / 46,3 | 82,8 / 77,2 |
| TRI sans contrat, TYNDP 2026 NT+, 2030 / 2040 | −4,6 % / −3,7 % | 1,1 % / 3,3 % | −2,7 % / −2,1 % |

**Le verdict.** Coût moyen du contrat pour l'État (€/kW/an lissés à 4 %), sur la production des trois années météo
pondérées de chaque futur, et à production moyenne (le prix capté du futur, multiplié par la production moyenne des 90
profils). En gras : sous l'économie de financement (assurance).

Mise en service en 2030 :

| | solaire : années pondérées | solaire : production moyenne | éolien terrestre : années pondérées | éolien terrestre : production moyenne | éolien en mer : années pondérées | éolien en mer : production moyenne |
|---|---:|---:|---:|---:|---:|---:|
| économie de financement (le seuil) | 25,3 | | 48,6 | | 123,3 | |
| TYNDP 2026 NT+ | 36,7 | 36,3 | **24,1** | **24,8** | 130,7 | 135,9 |
| étage 1, hypothèses du TYNDP, gaz 15 | 49,3 | 49,0 | 68,7 | 72,7 | 218,5 | 225,2 |
| étage 1, hypothèses du TYNDP, gaz 30 | 43,4 | 43,1 | 51,0 | 54,3 | 184,8 | 190,7 |
| étage 1, hypothèses du TYNDP, gaz 65 | 30,2 | 29,9 | **11,0** | **12,5** | **109,2** | **113,4** |
| étage 1, trajectoire PPE, gaz 15 | 50,9 | 50,6 | 74,3 | 78,5 | 229,4 | 236,3 |
| étage 1, trajectoire PPE, gaz 30 | 46,1 | 45,8 | 60,4 | 63,9 | 202,1 | 208,2 |
| étage 1, trajectoire PPE, gaz 65 | 34,6 | 34,4 | **26,4** | **28,2** | 136,0 | 140,5 |

Mise en service en 2040 :

| | solaire : années pondérées | solaire : production moyenne | éolien terrestre : années pondérées | éolien terrestre : production moyenne | éolien en mer : années pondérées | éolien en mer : production moyenne |
|---|---:|---:|---:|---:|---:|---:|
| économie de financement (le seuil) | 24,3 | | 40,2 | | 114,5 | |
| TYNDP 2026 NT+ | 32,9 | 32,5 | **0,5** | **0,6** | **97,2** | **106,7** |
| étage 1, hypothèses du TYNDP, gaz 15 | 47,5 | 47,1 | 48,1 | 53,6 | 189,8 | 201,9 |
| étage 1, hypothèses du TYNDP, gaz 30 | 43,1 | 42,8 | **35,6** | **39,7** | 164,6 | 175,0 |
| étage 1, hypothèses du TYNDP, gaz 65 | 33,6 | 33,4 | **7,6** | **8,5** | **108,5** | 115,4 |
| étage 1, trajectoire PPE, gaz 15 | 48,2 | 47,9 | 51,0 | 56,8 | 196,6 | 209,0 |
| étage 1, trajectoire PPE, gaz 30 | 43,8 | 43,5 | **38,4** | 42,8 | 171,2 | 182,1 |
| étage 1, trajectoire PPE, gaz 65 | 34,5 | 34,2 | **11,3** | **12,6** | 116,8 | 124,2 |

- **Deux colonnes, un effet de volume.** Le prix d'exercice est calé sur la production moyenne des 90 profils, parce
  qu'il est fixé avant la construction. Le coût du contrat porte, lui, sur la production des trois années météo
  pondérées de chaque futur. En 2040, ces trois années donnent à l'éolien terrestre une production plus basse que la
  moyenne (−10 %) ; la plus calme, WS077, pèse 40 % (−19 %). L'écart entre les deux colonnes est cet effet de volume :
  quand le parc produit moins, l'État paie l'écart de prix sur moins de MWh.
- **Éolien terrestre** : en 2030, le contrat coûte moins que l'économie de financement sous le TYNDP 2026 NT+ et au gaz
  à 65 €/MWh, plus au gaz à 15 et 30. Mis en service en 2040, il ne coûte plus que 0,5 €/kW/an sous le TYNDP 2026 NT+.
  Sur les années pondérées, il ne dépasse l'économie (40,2) qu'au gaz à 15 €/MWh (48,1 et 51,0) ; à production
  moyenne, il la dépasse aussi sous la trajectoire PPE au gaz à 30 (42,8 contre 40,2). **Solaire** : au-dessus dans
  tous les futurs, dans les deux colonnes. **Éolien en mer** : au-dessus, sauf au gaz à 65 €/MWh (hypothèses du TYNDP)
  et, en 2040, sous le TYNDP 2026 NT+ ; à production moyenne, le gaz à 65 de 2040 passe au-dessus (115,4 contre 114,5).
- **Des camps plus ou moins solides.** `results.csv` donne, pour chaque verdict, la marge (l'économie de financement
  moins le coût du contrat) et le taux de marché d'équilibre (le taux auquel l'économie égale le coût). 5 verdicts sur
  42 ont une marge plus petite que 5 % du revenu lissé : l'incertitude sur l'année des euros peut suffire à les faire
  changer de camp. Si le parc vendu au marché se finançait à 7 %, 5 camps changeraient ; à 9 %, 8 camps changeraient.
  L'éolien en mer sous le TYNDP 2026 NT+ et l'éolien terrestre au gaz à 30 (hypothèses du TYNDP), mis en service en
  2030, basculent à 8,2 %.
- **La source des coûts décide autant que les prix** : avec les coûts du cas D (solaire à 376,2 €/kW sur 40 ans,
  éolien terrestre à 1 029,6 €/kW sur 30 ans), le TRI sans contrat sous le TYNDP 2026 NT+ vaut 6,2 % pour le solaire et
  8,1 % pour l'éolien terrestre. Avec les coûts de 2024 figés, l'éolien terrestre tombe à 0,2 %.
- **Le risque qui reste au producteur** : éolien terrestre mis en service en 2030, année 2040, 30 années météo de
  l'étage 1 (gaz du TYNDP) : le contrat coûte à l'État de 0,7 à 109,3 €/kW/an selon l'année, et le producteur encaisse
  de 110,8 à 156,7 pour une annuité de 137,1.
- **Les formes du contrat** (même cas, même prix d'exercice) : payé sur la production réelle, il coûte en moyenne
  66,2 €/kW/an à l'État ; sans paiement aux heures à prix nul, 61,0 ; « financier », sur une production de référence
  fixée d'avance, 23,5. Mais à prix d'exercice égal, la recette moyenne du producteur tombe alors de 136,7 à
  94,1 €/kW/an : même sa meilleure année (131,9) reste sous son annuité de 137,1, et sa pire descend à 21,6.
- **Le témoin** : sous le TYNDP 2026 NT+ de 2030 (WS003), une turbine de pointe à 110 €/MWh ne gagne que
  2 843 €/MW/an sur 199 heures, pour une annuité de 32 006 €/MW/an au taux du contrat (4 %), 46 839 au taux de marché
  (8 %) ; aucune heure à 1 000 €/MWh ou plus. Le parc NT+ est imposé par les politiques nationales, pas choisi par un
  marché, et ses prix n'ont pas d'heures de rareté.

## Le second étage : et si les parcs faisaient baisser le prix ?

Pour les groupes rapides. Le cœur suppose que le parc ne change pas le prix, alors que le contrat sert à en faire
construire beaucoup. `etage2.py` ajoute 10, 20 puis 40 GW de solaire, d'éolien terrestre ou d'éolien en mer en France
dans le modèle à plusieurs pays du cas F (sept zones modélisées, parc du TYNDP 2026 NT+, 2035, année météo WS037), et
relit le prix capté, le facteur de valeur et le paiement du contrat d'un parc mis en service en 2035 (prix d'exercice :
57,3 €/MWh pour le solaire, 50,3 pour l'éolien terrestre, 80,0 en mer). L'année et l'année météo se changent dans
`hypotheses.yaml` (bloc `etage2`).

Dix résolutions HiGHS précalculées dans `etage2.json` : le multi-nœuds sans ajout, puis chaque filière à +10, +20 et
+40 GW. Chacune a 3,2 millions de variables, prend 30 s à 2 min selon la charge de la machine et demande **5 à 11 Go
de mémoire par résolution** : pas sur un portable de 8 Go ; résultats précalculés. La commande `python 01_contrat/etage2.py` les refait toutes, une par une, dans un
seul processus (`--reprendre` garde les points déjà faits sur le même commit après une interruption).

On lit des écarts, pas des niveaux : le multi-nœuds de départ n'est pas le prix publié (39,1 contre 42,0 €/MWh ;
215 heures sous 5 €/MWh contre 673). Le paiement est compté sur la production possible, sans retirer ce que le modèle
écrête. Ne pas faire ce calcul avec la brique France seule (`pommes_cases.systeme_fr`) : son prix recopie celui des
voisins, et le parc ajouté n'y ferait presque rien bouger.

## Limites

- **Preneur de prix** : les parcs ajoutés ne changent pas le prix (le second étage lève cette hypothèse).
- **Prix de modèle** : plancher à 0 €/MWh (aucune heure négative, quand le marché en a eu 513 en 2025), peu d'heures de
  rareté, prévision parfaite d'une année.
- **Profils nationaux** : pas un site ; un parc réel capte un peu plus ou un peu moins. Pour l'éolien en mer, les
  profils du PECD donnent 47,1 % de facteur de charge en France, contre 39 % dans les hypothèses de RTE : à 39 %, son
  seul camp « assurance » de 2030 (109,2 contre 123,3, gaz à 65, hypothèses du TYNDP) passerait à environ 147, une
  subvention (`cout_etat_fc_rte` dans `results.csv` : profil mis à l'échelle, même forme).
- **Coûts** : les évolutions de RTE sont des propositions soumises à consultation, appliquées ici à toute une catégorie
  (CAPEX matériel, OPEX) ; durée de vie de 25 ans et chantier d'un an (conventions AIE-AEN).
- **Contrat** : un contrat réel dure 20 ans ; le cas le lisse sur les 25 ans de la vie du parc. Le prix d'exercice est
  en euros constants, sans indexation.
- **Économie de financement** : ce n'est pas un gain net pour la collectivité. Une partie est un risque transféré du
  producteur à l'État, qui le porte à son tour.
- **Euros** : les jeux de prix ne disent pas toujours leur année d'euros, les coûts sont en € 2025 ; ± 5 % de revenu
  déplacent le TRI de l'éolien terrestre (TYNDP 2026 NT+, 2030) de 1,15 % à 0,54 ou 1,73 %.
- **TRI avant impôt**, comparé à des taux de référence après impôt ; revenus de l'énergie seule.
- **Futurs** : l'étage 1 s'arrête en 2040, son revenu est ensuite tenu constant.

## Pistes

Celles de la carte (`card.yaml`) : le second étage (`etage2.py`), les heures négatives, le prix d'exercice d'un
contrat financier, le nucléaire (EPR2), le solaire avec batterie (cas A). Liens : cas 2 (prix d'un parc choisi par un
modèle d'investissement), cas 3 (le verdict tient-il sur le prix d'un modèle simplifié ?), cas A, D et F.

## Sources et licences

- Prix : ENTSO-E & ENTSOG, TYNDP 2026 Scenarios (version provisoire de juin 2026) et TYNDP 2024 Scenarios, CC BY 4.0 ;
  R. Girard, prix de l'électricité, modèle POMMES sur les scénarios TYNDP 2026 NT+ (étage 1), CC BY 4.0 ; étude
  fos-sur-mer (Jodry et al., Energy Policy 2026), MIT.
- Profils : « TYNDP 2026 Scenarios », ENTSO-E & ENTSOG (version provisoire, juin 2026), CC BY 4.0 ; Copernicus Climate
  Change Service (C3S), Pan-European Climate Database v4.2, CC BY 4.0.
- Coûts : RTE (avril 2026), actualisation des Futurs énergétiques 2050, consultation publique, annexes, onglets « Coûts
  hors nucléaire » et « Mix de production - 2050 » ; AIE-AEN (2020), *Projected Costs of Generating Electricity*,
  § 2.2 (durées de vie et de chantier) ; cas D (TYNDP 2024 via pommes-tyndp).
- Taux : AIE, *World Energy Outlook 2020*, citée par RTE, *Futurs énergétiques 2050*, chapitre 11 (2022), § 11.2.3 ;
  Commission européenne, Communication C/2025/6701 sur les contrats pour différence bidirectionnels (JO C du
  19/12/2025), p. 7.
- Contrats : règlement (UE) 2024/1747, article 19 quinquies inséré dans le règlement (UE) 2019/943 (contrats sur
  différence bidirectionnels pour les contrats conclus à partir du 17 juillet 2027).
- Heures négatives : RTE, Bilan électrique 2025 (513 heures).
