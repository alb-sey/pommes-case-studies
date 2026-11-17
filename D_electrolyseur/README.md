# Cas D — Électrolyseur : hybridation, stockage, et que coûte la corrélation horaire de 2030 ?

Un site industriel consomme de l'hydrogène jour et nuit, produit aujourd'hui par un vaporeformeur au gaz. Faut-il un
électrolyseur seul, un électrolyseur et un stockage (réservoirs, ou cavité saline), ou garder le reformeur en
appoint ? Et que coûte la règle européenne qui impose, à partir de 2030, de produire l'hydrogène renouvelable dans la
même heure que l'électricité renouvelable achetée, au lieu du même mois ?

**Périmètre.** Un site archétype, aucun site réel : 100 MW d'hydrogène en ruban (≈ 26 kt/an). Électricité au prix
horaire de gros d'un jeu de prix, sans tarif d'acheminement (TURPE), taxes ni subvention ; gaz et CO₂ du scénario qui
a produit ces prix. Coûts du TYNDP 2024 (ENTSO-E). Règle de l'hydrogène renouvelable (RFNBO) du règlement délégué
(UE) 2023/1184, simplifiée. Prévision parfaite de l'année. Un cas d'école, pas une prévision. Repart du notebook
`value_of_hybridation_and_storage_for_hydrogen_production` de tp-pommes (2025) et du premier cas Fos-sur-Mer du dépôt
(octobre 2026, retiré depuis, dans l'historique git), repassés sur les jeux de prix publiés.

## Ce qu'on y trouve

| fichier | rôle |
|---|---|
| `card.yaml` | la carte du cas (question, ce qu'on apprend, niveau, pistes de mini-projet) |
| `hypotheses.yaml` | chaque hypothèse : valeur, unité, source, statut ; le modèle les lit |
| `model.py` | le modèle pommes_craft + HiGHS : `CONFIGS` (douze configurations), `resoudre(sites)`, `crochet_regle` (la règle RFNBO ajoutée avant le solve), `prix_ppa` |
| `grid.py` → `results.json` | les 22 résolutions de la page et du notebook (`--workers` : en parallèle) |
| `figures.py` → `figures/` | `hybridation_{fr,en}.png`, `regle_{fr,en}.png` |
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
| `rfnbo42_mensuelle`, `rfnbo42_horaire` | électrolyseur + reformeur + réservoirs + PPA | 42 % RFNBO, mois ou heure |

**La règle**, relue dans le texte officiel (JO L 157 du 20/06/2023, p. 11) : art. 4(2) (zone de moins de
18 gCO₂e/MJ : PPA au moins égal à l'électricité déclarée renouvelable, corrélations temporelle et géographique),
art. 6 (même mois civil jusqu'au 31/12/2029, même heure dès le 01/01/2030 ; corrélation « toujours réputée
respectée » aux heures où le prix day-ahead est ≤ 20 €/MWh ou < 0,36 × prix du quota de CO₂), art. 7 (PPA en France).
pommes ne sait pas l'écrire : `crochet_regle` ajoute avant le solve l'électricité comptée comme renouvelable `q_t`,
bornée par la consommation de l'électrolyseur, par la production du PPA sur l'année, et par celle du même mois ou de
la même heure hors heures de prix bas ; la part d'hydrogène renouvelable exigée fixe `Σ q_t`.

**Le PPA** (PV au sol et éolien terrestre, profils PECD du TYNDP 2026 dans l'année météo des prix) se paie au plus
haut de son coût complet (TYNDP 2024, 8 %) et de la valeur de marché de sa production dans la série ; le site revend
au prix horaire ce qu'il n'utilise pas ; son volume est plafonné à deux fois la consommation de l'électrolyseur. Sans
cette convention, pommes construirait du PV ou de l'éolien sans limite dès que leur valeur de marché dépasse leur
coût, et le coût de l'hydrogène inclurait le bénéfice d'un producteur d'électricité.

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python D_electrolyseur/grid.py --rapide     # contrôle d'installation : TYNDP 2026 2030, six configurations, ≈ 3 min
python D_electrolyseur/grid.py --workers 6  # la grille : 22 résolutions, ≈ 40 min avec 6 cœurs (MacBook Pro M3 Max)
python D_electrolyseur/figures.py
python D_electrolyseur/build_page.py        # → page.html, à ouvrir dans un navigateur
python D_electrolyseur/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace D_electrolyseur/notebook.ipynb
python tests/test_cases.py                  # dont un test du cas D, ≈ 3 min
```

`results.json` est versionné : le notebook et la page n'ont pas besoin de la grille pour tourner. Les sites sans
règle se résolvent en quelques secondes (six configurations ensemble : 0,74 M variables, 49 s) ; un site à règle
horaire demande 70 à 105 s de HiGHS (0,11 M variables), et trois dans une même résolution ≈ 6 min : le simplexe
ralentit plus vite que la taille du programme. Mesures en pommes 0.11.0 (17/11/2026) : les sites à règle y sont
≈ 1,7 fois plus lents qu'en 0.9.0 (grille rapide : 278 s contre 161 s, même machine), pour les mêmes résultats.

## Ce que dit le cas

Coût de l'hydrogène (€/kg), série centrale de chaque jeu, 2030 (`results.json`, tableaux du notebook) :

| jeu de prix | reformeur | électrolyseur (réseau) | + cavité | RFNBO mensuel | RFNBO horaire | horaire − mensuel | 42 % mensuel | 42 % horaire |
|---|---|---|---|---|---|---|---|---|
| TYNDP 2024 (NT) | **2,14** | 4,83 | 4,75 | 4,83 | 5,06 | +0,23 (5 %) | 3,24 | 3,30 |
| TYNDP 2026 NT+ | **2,46** | 4,68 | 4,44 | 4,68 | 4,91 | +0,23 (5 %) | 3,28 | 3,35 |
| POMMES sur le TYNDP 2026 | **2,46** | 4,59 | 4,48 | 4,59 | 4,89 | +0,30 (6,5 %) | 3,30 | 3,37 |
| fos-sur-mer | **2,14** | 4,91 | 4,65 | 4,70 | 4,86 | +0,16 (3 %) | 3,21 | 3,23 |

- **Sans règle, en 2030, le reformeur existant gagne partout** (2,1 à 2,5 €/kg contre 4,4 à 4,9 pour l'électrolyseur) :
  avec un électrolyseur à 1 961 €/kWe et 58 %, l'hybride n'en construit même pas. **En 2040**, au CO₂ du TYNDP 2026
  (297,5 €/t), le reformeur passe à 4,4 €/kg et l'électrolyseur avec cavité saline devient le moins cher (2,4 à
  2,6 €/kg) ; au CO₂ du TYNDP 2024 (147 €/t), le reformeur reste devant (2,3 €/kg).
- **La cavité saline** fait gagner à l'électrolyseur 0,1 à 0,25 €/kg en 2030, 0,5 à 1,3 €/kg au coût bas de
  l'électrolyseur (≈ 890 €/kWe) et 0,9 à 1,8 €/kg en 2040 : elle tient des semaines de demande (20 à 230 GWh pour
  2,4 GWh/jour) et sert de stockage saisonnier. Les réservoirs (10,7 k€/MWh) ne servent presque pas.
- **La corrélation horaire coûte 0,16 à 0,30 €/kg (3 à 6,5 %) de plus que la mensuelle**, qui, elle, ne coûte rien
  ici (le PPA payé à sa valeur de marché et le surplus revendu s'annulent). L'électrolyseur suit alors le PV et
  l'éolien : ≈ 215 MWe au lieu de 173, 2 à 3 GWh de réservoirs. Avec une cavité, l'horaire coûte de −0,09 à +0,05 €/kg par rapport au mensuel.
  La clause de prix bas vaut 0,01 à 0,14 €/kg ; en 2040, au CO₂ de 297,5 €/t, son seuil (107 €/MWh) couvre la plupart
  des heures.
- **L'année météo compte autant que le jeu de prix** : sous le TYNDP 2026 NT+ 2030, l'horaire coûte 0,23 €/kg de plus
  que le mensuel dans l'année météo principale (WS003), 0,51 €/kg dans WS021 et 0,26 €/kg dans WS029.
- **À 42 % d'hydrogène renouvelable**, le reformeur fait le reste : l'horaire n'ajoute que 0,02 à 0,07 €/kg, mais
  l'hydrogène du site coûte 3,2 à 3,4 €/kg au lieu de 2,1 à 2,5 avec le reformeur seul.

## Limites

Le volume du PPA atteint son plafond (deux fois la consommation de l'électrolyseur) sous la règle horaire : le coût de
la corrélation horaire dépend de ce choix et du prix du PPA (questions ouvertes du cas). Le coût fixe du reformeur
gardé (40 k€/MW/an) est de statut « mémoire » et pèse sur l'hybridation. Sans tarif d'acheminement ni aide à
l'hydrogène bas carbone ; sans canalisation jusqu'à la cavité ; corrélation géographique supposée (PPA en France) ;
sans additionnalité (art. 4(2), zone présumée sous 18 gCO₂e/MJ). Les prix fos-sur-mer et TYNDP 2024 n'ont pas la
météo des profils PV et éolien (PECD 2026, année par défaut). Les prix de modèle n'ont pas de prix négatifs.
