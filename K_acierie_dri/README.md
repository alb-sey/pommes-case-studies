# Cas K — Une aciérie DRI qui choisit son gaz heure par heure : que vaut sa flexibilité, que lui retire une rampe ?

Une aciérie à réduction directe et four à arc (DRI-EAF) peut réduire son minerai à l'hydrogène, au gaz naturel, ou au
gaz en captant son CO₂. Si elle change de mélange au gré du prix de l'électricité, combien épargne-t-elle par tonne
d'acier ? Que lui reste-t-il si son four ne peut basculer qu'en six heures, un jour ou une semaine ? Et quand un
réservoir d'hydrogène remplace-t-il cette flexibilité ?

**Un cas de vague 2 : un point de départ qui tourne, pas un cas fini.** La carte, les hypothèses sourcées, le
modèle, une grille, un notebook exécuté et une page sont là ; les groupes construisent la suite pendant la semaine
(pistes en fin de fichier et sur la page).

**Périmètre.** Une aciérie archétype de 2 Mt d'acier par an en ruban (ordre de grandeur des projets publics :
réduction directe de thyssenkrupp à Duisbourg, 2,5 Mt/an ; four électrique d'ArcelorMittal à Dunkerque, 2 Mt/an),
aucun site réel ; le modèle est linéaire, les coûts par tonne ne dépendent pas de la taille. Électricité au prix horaire
de gros d'un jeu de prix, sans tarif d'acheminement, taxes ni subvention ; gaz du scénario qui a produit ces prix ; CO₂
du scénario, 0 ou 150 €/t. Prévision parfaite de l'année. Un cas d'école, pas une prévision.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : trois modes du four, électrolyseur, réservoir, `crochet_rampe` (la rampe du mélange ajoutée avant le solve), `seuil_hydrogene`, `valeur_flexibilite` |
| `grid.py` → `results.json` | les 26 résolutions (304 sites) de la page et du notebook (`--workers` : en parallèle) |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

Le four de réduction et le four à arc forment un bloc qui produit de l'acier. Trois modes, par tonne
(`hypotheses.yaml`, statut « repris » : valeurs relevées dans la littérature par une étude antérieure, sources
primaires citées, non relues ici) :

| mode | hydrogène | gaz (PCI) | électricité | CO₂ émis | CO₂ capté | source |
|---|---|---|---|---|---|---|
| `four_h2` | 80 kg (2,667 MWh) | — | 1,231 MWh | 0 | — | Benavides et al. 2024 (réchauffage du gaz réducteur à l'hydrogène) ; Zang et al. 2023 (même électricité pour les deux voies) |
| `four_gaz` | — | 2,975 MWh | 1,231 MWh | 0,601 t (calculé) | — | Zang et al. 2023 ; GIEC 2006 |
| `four_captage` | — | 3,003 MWh | 1,271 MWh | 0,25 t | 0,404 t | Duarte, Tavano & Zendejas 2010 (ENERGIRON, document constructeur) |

Chaque mode est une `ConversionTechnology` qui produit la ressource `acier` ; la demande d'acier est plate, les trois
modes se la partagent heure par heure. Le CO₂ est un coût variable de chaque mode (et 20 €/t pour transporter et
stocker le CO₂ capté, ordre de grandeur de l'AIE). Le captage n'a **aucun coût d'investissement** : aucun n'est publié
pour un DRI au gaz ; le mode est avantagé par construction (lacune déclarée).

**La rampe** est un choix du cas : aucune source publiée ne dit à quelle vitesse un four de réduction change de gaz
réducteur. pommes a des rampes par technologie, pas sur un mélange : `crochet_rampe` ajoute avant le solve
`|P_m(t) − P_m(t−1)| ≤ r × D` pour chaque mode `m` (`D` : production horaire ; l'année boucle), avec `r` = 1/168,
1/24, 1/6 par heure (une semaine, un jour, six heures pour basculer complètement), plus deux bornes : **figé**
(`r = 0`, mélange constant toute l'année) et **libre** (sans rampe).

**L'électrolyseur** (TYNDP 2024 via pommes-tyndp : 1 961 €/kWe en 2030, 1 277 en 2040 ; 58 et 61 % ; annuités à 8 %)
est de **taille fixée** (de quoi tout faire à l'hydrogène en ruban : 609 MW d'hydrogène, 1 053 MWe en 2030) ou
**optimisée** par pommes. **Le réservoir** (réservoirs sous pression du TYNDP 2024, 10,7 k€/MWh) est dimensionné par
pommes quand la configuration en a un.

**La valeur de la flexibilité** d'une configuration est ce qu'elle épargne, en €/t d'acier, par rapport au four figé
sans réservoir, à série de prix, CO₂ et électrolyseur égaux (`valeur_flexibilite`). Avec l'électrolyseur fixé,
l'annuité de l'électrolyseur est la même des deux côtés : la valeur est celle de l'exploitation.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python K_acierie_dri/model.py                # un point : TYNDP 2026 2030, dix sites, ≈ 2 min
python K_acierie_dri/grid.py --rapide        # contrôle d'installation : quatre sites, ≈ 30 s
python K_acierie_dri/grid.py --workers 4     # la grille : 26 résolutions, ≈ 10 min avec 4 cœurs (36 min de calcul en tout)
python K_acierie_dri/build_page.py           # → page.html, à ouvrir dans un navigateur
python K_acierie_dri/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace K_acierie_dri/notebook.ipynb
python tests/test_cases.py
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille (le notebook refait en direct une
résolution de quatre sites, ≈ 15 s). Temps mesurés (MacBook Pro, pommes 0.11.0 / pommes_craft 0.6.0, HiGHS, 17/11/2026) :
10 sites = 1,3 M variables, 1,5 M contraintes, 45 à 120 s de résolution ; ≈ 3 Go de mémoire par résolution.

## Ce que dit le point de départ

Valeur de la flexibilité (€/t d'acier épargnés par rapport au four figé), électrolyseur fixé, CO₂ du scénario, série
centrale de chaque jeu (`results.json`) :

| jeu de prix | année | CO₂ (€/t) | prix de bascule (€/MWh) | figé + réservoir | 1 semaine | 1 jour | 6 h | libre | 1 semaine + réservoir |
|---|---|---|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | 2030 | 113,4 | 23 | 0 | 0,1 | 0,7 | 2,5 | **4,1** | 0,1 |
| TYNDP 2026 NT+ | 2030 | 97,5 | 29 | 0 | 1,6 | 6,1 | 11,6 | **15,0** | 8,6 |
| POMMES sur le TYNDP 2026 | 2030 | 97,5 | 29 | 0 | 1,2 | 4,7 | 8,7 | **11,5** | 5,0 |
| fos-sur-mer | 2030 | 113,4 | 23 | 0 | 1,2 | 6,0 | 14,2 | **22,3** | 15,8 |
| TYNDP 2024 (NT) | 2040 | 147 | 25 | 0 | 1,0 | 3,7 | 7,7 | **9,6** | 4,6 |
| TYNDP 2026 NT+ | 2040 | 297,5 | 45 | 7,1 | 50,0 | 60,0 | 65,5 | **68,6** | 58,2 |
| POMMES sur le TYNDP 2026 | 2040 | 297,5 | 45 | 14,8 | 67,1 | 72,0 | 74,2 | **75,4** | 68,2 |
| fos-sur-mer | 2040 | 147 | 25 | 0 | 13,7 | 25,6 | 34,0 | **39,3** | 29,7 |

- **Le four libre suit le prix en tout ou rien** : tout hydrogène sous le prix de bascule (le prix de l'électricité
  sous lequel l'hydrogène bat le meilleur mode au gaz, l'électrolyseur existant), gaz avec captage au-dessus, aucune
  heure de mélange. Au CO₂ des scénarios, le gaz sans captage n'est jamais retenu (le captage gagne dès ≈ 30 €/t de
  CO₂, puisqu'il ne coûte rien à construire).
- **La valeur dépend d'abord du jeu de prix et du CO₂** : 4 à 22 €/t en 2030, 10 à 75 €/t en 2040. Le prix de bascule
  est bas en 2030 (23-29 €/MWh) : l'hydrogène ne sert qu'aux 480 à 2 300 heures les moins chères. En 2040, au CO₂ de
  297,5 €/t du TYNDP 2026, il monte à 45 €/MWh et l'hydrogène fait la moitié de l'acier ou plus.
- **Ce que la rampe retire dépend du rythme des prix.** En 2030, les heures sous le prix de bascule viennent
  par séquences de 4 à 10 h en moyenne (heures sous le seuil ÷ nombre de bascules du four libre) : basculer en un jour
  ne garde que 17 à 41 % de la valeur, en une semaine 2 à 11 %. En 2040 sous les jeux du TYNDP 2026, les séquences
  durent 29 à 54 h en moyenne : une rampe d'une semaine garde 73 à 89 % de la valeur. Six
  heures gardent 61 à 77 % en 2030, 80 à 98 % en 2040.
- **Le réservoir remplace la flexibilité des rampes lentes, pas celle d'un four figé.** Avec une rampe d'une semaine,
  un réservoir de quelques heures de consommation (0,4 à 12 h) remonte la valeur de 1,2 à 15,8 €/t (fos-sur-mer 2030) ou de 1,6 à
  8,6 (TYNDP 2026 2030). Avec un four figé, il ne rend rien en 2030 : tenir une part d'hydrogène constante
  demanderait de stocker l'hydrogène sur des semaines, et les réservoirs sous pression sont trop chers pour cela ; en
  2040, sous les deux jeux du TYNDP 2026, un réservoir de ≈ 20 h rend 7 à 15 €/t.
- **Le CO₂** : à 0 €/t, la valeur du four libre tombe à 2-13 €/t en 2030 (le gaz sans captage devient le mode
  d'appoint) ; à 150 €/t, elle monte à 5-25 €/t.
- **L'année météo** (TYNDP 2026 NT+, trois années publiées) : 15,0 à 17,8 €/t en 2030 ; 52,7 à 68,6 en 2040.
- **Mais l'électrolyseur fixé ne se paie pas en 2030.** Le four figé avec électrolyseur coûte 290 à 314 €/t ; sans
  électrolyseur, au gaz avec captage, 181 à 205 €/t (CO₂ du scénario) : l'annuité et le coût fixe de l'électrolyseur fixé
  pèsent ≈ 109 €/t, cinq à vingt-sept fois (4,9 à 26,9) ce que sa flexibilité rapporte. Laissé libre de dimensionner, pommes ne construit **aucun**
  électrolyseur en 2030, ni en 2040 sous le TYNDP 2024 et fos-sur-mer (CO₂ de 147-150 €/t) ; il n'en construit (≈ 1 GW)
  qu'en 2040 au CO₂ de 297,5 €/t des jeux TYNDP 2026, pour un gain de 0,4 à 12 €/t sur le four au captage. La valeur
  de la flexibilité est donc celle d'un électrolyseur qui existe : ce qu'elle rapporte ne justifie pas de le construire,
  sous ces hypothèses (et avec un captage gratuit à construire).

## Limites

Captage sans investissement ni coût d'exploitation hors transport et stockage (aucun publié) : le mode « gaz +
captage » est avantagé, et le verdict de la section « électrolyseur optimisé » en dépend. Consommations du four
reprises d'une seule source par mode, non relues ; 80 kg d'hydrogène par tonne supposent un réchauffage du gaz
réducteur à l'hydrogène (les usines en construction le font à l'électricité : ≈ 55 kg/t de DRI + 0,7 MWh). Rampe sans
source. Électrolyseur sans charge minimale ni coût de démarrage. Sans tarif d'acheminement : un site de ≈ 1 GW paierait
une puissance souscrite et un raccordement au réseau de transport. Prix de modèle (plancher à 0 €/MWh, paliers,
plafond de défaillance) ; l'usine ne fait pas bouger les prix qu'elle suit, alors qu'elle pèse ≈ 1 GW. Les prix
fos-sur-mer et TYNDP 2024 n'ont pas la météo du TYNDP 2026 (sans effet ici : le cas n'utilise aucun profil météo).

## Pistes de mini-projet

- Surdimensionner l'électrolyseur (`elec_taille_fixe`) ou lui donner une cavité saline : à partir de quand le stockage
  remplace-t-il la flexibilité du four ?
- Le prix du CO₂ qui fait basculer l'usine de l'hydrogène au captage et au gaz, avec un coût de captage encadré.
- L'effacement rémunéré : ce que vaut ≈ 1 GW de consommation pilotable sur un marché de capacité ou d'ajustement.
- La ferraille et le four électrique, ou un stock de fer préréduit briqueté entre le four de réduction et le four à arc.
- Le réchauffeur électrique (≈ 55 kg d'H₂ par tonne de DRI + 0,7 MWh) à la place des 80 kg/t.
- L'effet de l'usine sur les prix : la boucle H ↔ L des cas H et L.
