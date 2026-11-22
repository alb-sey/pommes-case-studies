# Cas D — Électrolyseur : hybridation, stockage, et que coûte la corrélation horaire de 2030 ?

Un site industriel consomme de l'hydrogène jour et nuit, produit aujourd'hui par un vaporeformeur au gaz. Faut-il un
électrolyseur seul, un électrolyseur et un stockage (réservoirs, ou cavité saline), ou garder le reformeur en
appoint ? Et que coûte la règle européenne qui impose, à partir de 2030, de produire l'hydrogène renouvelable dans la
même heure que l'électricité renouvelable achetée, au lieu du même mois ?

**Périmètre.** Un site archétype, aucun site réel : 100 MW d'hydrogène en ruban (≈ 26 kt/an). Électricité au prix
horaire de gros d'un jeu de prix, sans tarif d'acheminement (TURPE), taxes ni subvention ; gaz et CO₂ du scénario qui
a produit ces prix. Prix de modèle : plancher à 0 €/MWh (jamais de prix négatif), plafond de défaillance (jusqu'à
3 000 €/MWh). Coûts du TYNDP 2024 (ENTSO-E). Règle de l'hydrogène renouvelable (RFNBO) du règlement délégué (UE)
2023/1184, simplifiée ; part de RED III (directive 2023/2413, art. 22 bis, § 1, 5ᵉ alinéa) appliquée au site, qui est
donc une usine d'ammoniac ou de méthanol plutôt qu'une raffinerie (voir plus bas). Prévision parfaite de
l'année. Un cas d'école, pas une prévision. Repart du notebook `value_of_hybridation_and_storage_for_hydrogen_production`
de tp-pommes (2025) et du premier cas Fos-sur-Mer du dépôt (octobre 2026, retiré depuis, dans l'historique git),
repassés sur les jeux de prix publiés.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `CONFIGS` (douze configurations), `resoudre(sites)`, `crochet_regle` (la règle RFNBO ajoutée avant le solve), `prix_ppa` |
| `grid.py` → `results.json` | les 30 résolutions de la page et du notebook (`--workers` : en parallèle) ; versions de pommes, pommes_craft, linopy, highspy dans `meta` |
| `figures.py` → `figures/` | `hybridation_{fr,en}.png`, `regle_{fr,en}.png`, `sensibilites_{fr,en}.png` |
| `build_page.py` + `page_modele.html` → `page.html` | la page « jouer », autonome, FR/EN (`?lang=en`) |
| `make_notebook.py` → `notebook.ipynb` | le récit, en anglais, exécuté avec ses sorties |

## Le modèle

Chaque configuration est un site pommes indépendant (`pommes_cases.blocks.site_model`), dimensionné au moindre coût
annuel (annuités à 8 %, exploitation, électricité, gaz et CO₂, moins la revente du surplus d'un PPA) :

| configuration | composants | règle |
|---|---|---|
| `reformeur` | le reformeur existant (gaz + CO₂ + coût fixe de ce qu'on garde) | — |
| `electrolyseur` | électrolyseur (1 961 €/kWe en 2030, 58 %) | — |
| `electrolyseur_reservoir` | + réservoirs sous pression (10,7 k€/MWh) | — |
| `electrolyseur_cavite` | + cavité saline (80 €/MWh, sans canalisation) | — |
| `hybride`, `hybride_reservoir` | électrolyseur + reformeur gardé en appoint (+ réservoirs) | — |
| `rfnbo_mensuelle`, `rfnbo_horaire` | électrolyseur + réservoirs + PPA PV et éolien | 100 % RFNBO, mois ou heure |
| `rfnbo_horaire_sans_clause` | idem | heure, sans la clause de prix bas |
| `rfnbo_horaire_cavite` | électrolyseur + cavité + PPA | 100 % RFNBO, heure |
| `rfnbo_red3_mensuelle`, `rfnbo_red3_horaire` | électrolyseur + reformeur + réservoirs + PPA | part de RED III (42 % en 2030, 60 % en 2040), mois ou heure |

**La règle**, relue dans le texte officiel (JO L 157 du 20/06/2023, p. 11) : art. 4(2) (zone de moins de
18 gCO₂e/MJ : PPA au moins égal à l'électricité déclarée renouvelable, corrélations temporelle et géographique),
art. 6 (même mois civil jusqu'au 31/12/2029, même heure dès le 01/01/2030 ; corrélation « toujours réputée
respectée » aux heures où le prix day-ahead est ≤ 20 €/MWh ou < 0,36 × prix du quota de CO₂), art. 7 (PPA en France).
pommes ne sait pas l'écrire : `crochet_regle` ajoute avant le solve l'électricité comptée comme renouvelable `q_t`,
bornée par la consommation de l'électrolyseur, par la production du PPA sur l'année, et par celle du même mois ou de
la même heure hors heures de prix bas ; la part d'hydrogène renouvelable exigée fixe `Σ q_t`.

**La part de RED III**, relue dans le texte officiel (directive (UE) 2023/2413, JO L du 31/10/2023, art. 1(12), nouvel
art. 22 bis, § 1) : les RFNBO font « au moins 42 % de l'hydrogène utilisé à des fins énergétiques finales et non
énergétiques dans l'industrie d'ici à 2030, et 60 % d'ici à 2035 », hors hydrogène intermédiaire des carburants
classiques et des biocarburants (raffineries), hydrogène tiré de gaz résiduaires et hydrogène fatal. Un objectif de
l'État membre, appliqué ici au site : 42 % pour 2030, 60 % pour 2040 (le dernier objectif de la directive) ; valeurs
lues dans `hypotheses.yaml` (`part_rfnbo_2030`, `part_rfnbo_2040`).

**Et une raffinerie ?** L'hydrogène qui sert à faire ses carburants sort du dénominateur comme du numérateur de cet
objectif (art. 22 bis, § 1, 5ᵉ alinéa, a) i) et b)) : la part de 42 % ne la vise pas. Ce même hydrogène, s'il est
renouvelable, compte pour l'objectif **transport** (art. 25, § 2, a) i) : 29 % de renouvelable ou −14,5 % d'intensité
carbone en 2030, dont au moins 1 point de RFNBO, compté double par l'art. 27, § 2, c)) ; en France, par la TIRUERT
(code des douanes, art. 266 quindecies) puis, à partir de 2027, par l'IRICC, qui obligent les metteurs à la
consommation de carburants. L'hydrogène gris d'un reformeur paie déjà le CO₂ : raffinage et production d'hydrogène
sont dans le marché européen du carbone (EU ETS, directive 2003/87, annexe I ; seuil de 5 t/jour depuis la directive
2023/959). Le cas D ne modélise que le prix du quota, pas l'allocation gratuite (en raffinerie, le référentiel « CWT »
de 0,0232 quota par tonne pondérée, 2026-2030, règlement d'exécution 2026/1412).

**Le PPA** (PV au sol et éolien terrestre, profils PECD du TYNDP 2026 dans l'année météo des prix ; année par défaut
pour TYNDP 2024 et fos-sur-mer) se paie au plus haut de son coût complet (TYNDP 2024, 8 %) et de la valeur de marché de
sa production dans la série ; le site achète toute la production et revend au prix horaire ce qu'il n'utilise pas ;
son volume est plafonné à deux fois la consommation de l'électrolyseur. Sans cette convention, pommes construirait du
PV ou de l'éolien sans limite dès que leur valeur de marché dépasse leur coût, et le coût de l'hydrogène inclurait le
bénéfice d'un producteur d'électricité.

**La production du PPA est imposée** (`must_run=1.0`) : pommes traite une disponibilité comme une borne supérieure et,
sans cela, jetterait le PV et l'éolien aux heures sans valeur, le plafond ne portant alors que sur l'énergie injectée
(jusqu'au 17/11/2026). Avec `must_run=1.0`, pommes 0.11 écrit l'égalité production = capacité × disponibilité à chaque
heure (`operation_conversion_must_run_constraint_equality`) : le plafond porte sur l'énergie disponible du contrat
(vérifié dans le test du cas et dans le notebook). Des frais de 10 €/MW/an (`ppa_epsilon`) font choisir le plus petit
PPA quand plusieurs tailles coûtent net zéro (règle mensuelle).

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python D_electrolyseur/grid.py --rapide     # contrôle d'installation : TYNDP 2026 2030, six configurations, ≈ 3 min 30
python D_electrolyseur/grid.py --workers 6  # la grille : 30 résolutions, ≈ 22 min avec 6 cœurs (MacBook Pro M3 Max)
python D_electrolyseur/figures.py
python D_electrolyseur/build_page.py        # → page.html, à ouvrir dans un navigateur
python D_electrolyseur/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace D_electrolyseur/notebook.ipynb
python tests/test_cases.py                  # dont un test du cas D, ≈ 1 min 15
```

`results.json` est versionné : le notebook (≈ 1 min 30) et la page n'ont pas besoin de la grille pour tourner. La
grille compte 30 résolutions (le plafond d'une grille) : 2030 et 2040 sous les quatre jeux, le coût bas de
l'électrolyseur, deux autres années météo, le plafond du PPA à 1,5 et 3, les prix écrêtés à 300 €/MWh. Les sites sans
règle se résolvent en une minute (six configurations ensemble) ; un site à règle horaire demande 50 à 75 s de HiGHS
(0,11 M variables), et trois dans une même résolution 2 à 10 min (avec cavité, les plus longs) : le simplexe ralentit
plus vite que la taille du programme. Grille du 17/11/2026 : 120 min de solveur au total, 21 min 30 sur 6 cœurs
(pommes 0.11.0, pommes_craft 0.6.0, linopy 0.10.1, highspy 1.15.1).

## Ce que dit le cas

Coût de l'hydrogène (€/kg), série centrale de chaque jeu, 2030 (`results.json`, tableaux du notebook) :

| jeu de prix | reformeur | électrolyseur (réseau) | + cavité (réseau) | RFNBO mensuel | RFNBO horaire | horaire − mensuel | horaire avec cavité | RED III 42 % mensuel | 42 % horaire |
|---|---|---|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | **2,15** | 4,83 | 4,75 | 4,83 | 5,08 | +0,25 (5,3 %) | 4,89 | 3,25 | 3,31 |
| TYNDP 2026 NT+ | **2,47** | 4,68 | 4,44 | 4,68 | 4,94 | +0,26 (5,5 %) | 4,60 | 3,29 | 3,37 |
| POMMES sur le TYNDP 2026 | **2,47** | 4,59 | 4,48 | 4,59 | 4,90 | +0,31 (6,8 %) | 4,63 | 3,31 | 3,38 |
| fos-sur-mer | **2,15** | 4,91 | 4,65 | 4,70 | 4,93 | +0,24 (5,0 %) | 4,72 | 3,21 | 3,24 |

- **Sans règle, en 2030, le reformeur existant gagne partout** (2,1 à 2,5 €/kg contre 4,4 à 4,9 pour l'électrolyseur) :
  avec un électrolyseur à 1 961 €/kWe et 58 %, l'hybride n'en construit même pas.
- **La cavité saline** fait gagner à l'électrolyseur 0,08 à 0,25 €/kg en 2030, 0,5 à 1,3 €/kg au coût bas de
  l'électrolyseur (≈ 890 €/kWe) et 0,9 à 1,8 €/kg en 2040 : elle tient des semaines de demande (40 à 210 GWh pour
  2,4 GWh/jour) et sert de stockage saisonnier ; l'électrolyseur passe à 195 à 280 MWe en 2030. Les réservoirs
  (10,7 k€/MWh) ne servent presque pas en 2030 (0 à 0,21 €/kg) ; en 2040 ils valent jusqu'à 0,75 €/kg, presque tout
  venu des heures de défaillance (ci-dessous).
- **La corrélation horaire coûte 0,24 à 0,31 €/kg (5,0 à 6,8 %) de plus que la mensuelle**, qui, elle, ne coûte rien
  ici : l'éolien vaut plus sur le marché qu'il ne coûte sous les quatre jeux en 2030 (le PV sous TYNDP 2024 et POMMES
  seulement), le PPA payé à sa valeur de marché et le surplus revendu s'annulent. L'électrolyseur suit alors le PV et
  l'éolien : 214 à 231 MWe au lieu de 173 à 183, 2,6 à 2,9 GWh de réservoirs. Les deux séries dont la météo est celle
  des profils PV et éolien (TYNDP 2026, POMMES) donnent 0,26-0,31 €/kg ; TYNDP 2024 et fos-sur-mer, dont la météo des
  prix n'est pas celle des profils, 0,24-0,25. **Avec une cavité**, l'horaire coûte 0,07 à 0,17 €/kg de plus que
  l'électrolyseur avec cavité au réseau : la cavité réduit le surcoût de 35 à 71 %. La clause de prix bas vaut 0,00 à
  0,13 €/kg.
- **L'année météo compte autant que le jeu de prix** : sous le TYNDP 2026 NT+ 2030, l'horaire coûte 0,26 €/kg de plus
  que le mensuel dans l'année météo principale (WS003), 0,54 €/kg dans WS021 et 0,28 €/kg dans WS029.
- **La part de RED III** (42 % en 2030) : le reformeur fait le reste, l'horaire n'ajoute que 0,03 à 0,08 €/kg, mais
  l'hydrogène du site coûte 3,2 à 3,4 €/kg au lieu de 2,1 à 2,5 avec le reformeur seul.
- **En 2040**, au CO₂ du TYNDP 2026 (297,5 €/t), le reformeur passe à 4,4 €/kg et le moins cher est l'électrolyseur
  avec cavité **au réseau** (2,4 à 2,6 €/kg) : son hydrogène n'est pas RFNBO. Sous la règle horaire, avec une cavité,
  il coûte 2,6 (TYNDP 2026) et 2,9 €/kg (POMMES), toujours sous le reformeur : la clause de prix bas couvre 7 200 à
  7 900 heures (seuil 107 €/MWh). Au CO₂ du TYNDP 2024 (147 €/t), le reformeur reste devant (2,3 €/kg), de 0,06 €/kg
  seulement sous fos-sur-mer. Avec des réservoirs seuls, l'horaire coûte 3,5 à 4,1 €/kg ; la part de 60 % de RED III,
  2,7 à 3,4 €/kg.
- **Le plafond du PPA décide du coût de l'horaire** : 0,43 à 0,60 €/kg à 1,5 fois la consommation de l'électrolyseur,
  0,24 à 0,31 à 2 fois (défaut), 0,10 à 0,16 à 3 fois.
- **Une part de la valeur du stockage vient des heures de défaillance** : prix écrêtés à 300 €/MWh, la cavité ne vaut
  plus rien en 2030 sous fos-sur-mer (0,25 → 0 €/kg) et moitié moins sous TYNDP 2024 (0,08 → 0,04) ; en 2040 elle garde
  0,84 à 1,41 €/kg (au lieu de 0,88 à 1,80), les réservoirs 0 à 0,15 (au lieu de 0 à 0,75). Le RFNBO mensuel de fos
  2030 ne battait l'électrolyseur au réseau sans stockage (4,70 contre 4,91) que grâce à ces heures (4,65 pour les
  deux, prix écrêtés).

## Limites

- **Règle RFNBO simplifiée** : art. 4(2) du règlement 2023/1184 (zone présumée sous 18 gCO₂e/MJ : un PPA et les
  corrélations temporelle et géographique suffisent, **sans additionnalité**) ; hydrogène stocké compté comme produit ;
  corrélation géographique supposée (PPA en France).
- **Part de RED III** : un objectif national, appliqué ici au site ; l'objectif de 2035 est gardé en 2040. Il ne
  s'applique pas à l'hydrogène des carburants d'une raffinerie (voir « Et une raffinerie ? »).
- **Plafond du PPA** (2 fois la consommation de l'électrolyseur, sur l'énergie disponible) : un choix du cas, atteint
  sous la règle horaire ; le coût de l'horaire est divisé par 4 à 5 entre 1,5 et 3 fois (ci-dessus). Prix
  du PPA : le plus haut du coût complet et de la valeur de marché, un choix du cas aussi.
- **Prix de modèle** : plancher à 0 €/MWh (pas de prix négatif), plafond de défaillance (3 000 €/MWh pour TYNDP 2024
  et fos-sur-mer, 2 778 dans la série centrale 2040 du TYNDP 2026) dont dépend une part de la valeur du stockage ;
  **prévision parfaite** de l'année : le stockage sait quand viendront les heures chères.
- **Coût fixe du reformeur gardé** (42,5 k€/MW/an = 5 %/an × 850 k€/MW_H2 du TYNDP 2024) : ratio AIE lu dans les annexes
  « Hypothèses » du *Global Hydrogen Review* 2023, 2024 et 2026 (OPEX annuel du reformage = 5 % du CAPEX/an) ; fourchette
  sourcée 37,4–42,5 k€/MW/an (IEAGHG 2017-02, rapport technique 2017-02 : ≈ 4,4 % du TPC/an, à AIE 5 %). Hors fourchette,
  non retenu : 144 k€/MW/an (16,9 %/an), le `fixed_cost` du SMR dans les entrées PLEXOS du TYNDP 2024 (scénario Global
  Ambition, `conversion_op1.csv` de pommes-tyndp, CC BY 4.0), soit 0,40 €/kg de plus pour le reformeur : assez pour
  renverser le verdict de 2040 sous fos-sur-mer (0,06 €/kg d'avance). Étude du 18/11/2026.
- Sans tarif d'acheminement ni aide à l'hydrogène bas carbone ; sans canalisation jusqu'à la cavité. Les prix
  fos-sur-mer et TYNDP 2024 n'ont pas la météo des profils PV et éolien (PECD 2026, année par défaut).
