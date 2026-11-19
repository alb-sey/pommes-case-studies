# Cas I — e-kérosène en France : l'électricité, les heures ou la règle ?

Une usine archétype en France produit **100 kt/an d'e-kérosène** par Fischer-Tropsch : électricité au prix horaire des
jeux publiés, électrolyseur, réservoir d'hydrogène, CO₂ (biogénique, cimenterie ou captage dans l'air), synthèse.
Que coûte un litre, et qu'est-ce qui pèse le plus : le prix de l'électricité, le nombre d'heures où l'usine tourne,
ou la règle européenne (RFNBO) sur l'origine de l'électricité ?

**Un cas de vague 2 : un point de départ qui tourne, pas un cas fini.** La carte, les hypothèses sourcées, le modèle,
une grille, un notebook exécuté et une page sont là ; les groupes construisent la suite pendant la semaine (pistes en
fin de fichier et sur la page).

**Périmètre.** Un site en France, une année d'exploitation, prévision parfaite. Ressources : `electricity` (MWh),
`hydrogen` (MWh_H2 PCI), `co2` (t), `kerosene` (t). Électricité au prix horaire de la série centrale d'un jeu publié
(TYNDP 2024, TYNDP 2026 NT+, POMMES sur le TYNDP 2026, fos-sur-mer ; 2030 et 2040), plancher à 0 €/MWh, sans tarif de
réseau ni taxes. Pas de rampes, pas de pannes, pas de charge minimale sur l'électrolyseur. Le modèle est linéaire : le
coût par litre ne dépend pas de la taille du site.

## Reproduire

```bash
python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt   # racine du dépôt
python I_e_kerosene/model.py                       # un point en direct : TYNDP 2026 2030, base + règle horaire (≈ 1 min 30)
python I_e_kerosene/grid.py --rapide               # contrôle d'installation (1 résolution, 4 sites, ≈ 4 min)
python I_e_kerosene/grid.py --workers 6            # la grille complète : 22 résolutions, ≈ 25 min sur 6 cœurs
python I_e_kerosene/make_notebook.py               # régénère notebook.ipynb (à exécuter ensuite)
jupyter nbconvert --to notebook --execute --inplace I_e_kerosene/notebook.ipynb
python I_e_kerosene/build_page.py                  # results.json → page.html (autonome, FR/EN, hors ligne)
python tests/test_cases.py                         # dont le test analytique du cas I
python -m pommes_cases.card                        # régénère docs/cartes.json depuis les card.yaml
```

La grille a été lancée sur un arbre propre (worktree au commit du code) : `results.json` porte le commit et les
empreintes de `model.py`, `grid.py`, `hypotheses.yaml` sans « + modifs ».

## Le modèle

- `model.py` — un site par configuration, tous dans une même résolution (`EnergyModel` + HiGHS). La chaîne :
  électrolyseur (1,73 MWhₑ/MWh_H2 en 2030, TYNDP 2024 via pommes-tyndp, comme le cas D), réservoir sous pression
  (idem cas D), synthèse FT (0,62 t H₂, 4,43 t CO₂, 0,38 MWh par t de kérosène ; 2 875 €/t/an, 20 ans — branche SAF
  publique de pommes-industry, révision citant Schemme 2020), source de CO₂ (achat à 46,7 €/t biogénique ou 100,1 €/t
  cimenterie = captage AIE 2020 + 20 €/t transport-stockage ; ou DAC sur place à 378 €/t/an et 1,46 MWh/t + tampon).
- **La règle RFNBO est reprise du cas D, pas recopiée** : `model.py` importe `D_electrolyseur/model.py` et appelle
  `crochet_regle` tel quel (variables `q_t`, contraintes mensuelles/horaires, clause de prix bas, plafond du PPA) ;
  le crochet du cas n'ajoute que la livraison annuelle de kérosène et le plafonnement des heures à pleine puissance.
- Configurations (`CONFIGS`) : `base` (ruban), `libre`, `h75`/`h50`/`h25` (au plus fc × 8 760 h à pleine puissance),
  `rfnbo_mensuelle`/`rfnbo_horaire` (PPA PV + éolien, profils PECD, `must_run = 1`, PPA payé au plus haut du coût
  complet et de la valeur de marché, plafonné à 2 × la consommation de l'électrolyseur — convention du cas D).
- Grille (`grid.py`, 22 résolutions ≤ 30) : familles `co2` (2030/2040 × 4 jeux × 3 origines), `heures` (2030 × 4 jeux),
  `regle` (2030 mensuelle + horaire × 4 jeux ; 2040 horaire × 4 jeux), `meteo` (TYNDP 2026 2030, deux autres années).

## Résultats clés (TYNDP 2026 NT+, 2030, CO₂ cimenterie, série centrale)

- Usine de base en ruban, sans règle : **3,04 €/L** (3 802 €/t) — électricité 2 078 €/t (55 %), électrolyseur
  815, CO₂ 443, synthèse 437 (annuités 8 % comprises) ; réservoir nul (le ruban n'en a pas besoin).
- Heures libres : 3,00 €/L (facteur de charge 0,80, prix payé 47,3 contre 57,5 €/MWh) ; au plus 50 % des heures :
  3,17 €/L ; 25 % : 3,87 €/L — l'optimum est ≈ 80 % des heures, le ruban imposé coûte ≈ 1,5 % de plus.
- Règle horaire (PPA 1 133 MW PV + 2 385 MW éolien, réservoir 6 713 MWh, plafond du PPA atteint à 2,0 ×) :
  **3,17 €/L**, soit **+0,13 €/L (+4 %)** contre le ruban sans règle ; la corrélation mensuelle coûte moins.
- CO₂ : cimenterie 3,04 €/L, biogénique ≈ 2,9 €/L, DAC sur place 3,22 €/L (à 57 €/MWh d'électricité moyenne).
- Référence : kérosène fossile EASA 2025 = 640 €/t = 0,51 €/L.

Voir `results.json` (familles `co2`, `heures`, `regle`, `meteo`) et la page pour tous les jeux et les deux années.

## Limites

- L'électricité de la synthèse (0,38 MWh/t) exclut la RWGS que la littérature compte à ≈ 12 kWh/kg — la synthèse est
  sous-estimée (convention pommes-industry, branche SAF).
- Règle RFNBO simplifiée comme dans le cas D : pas d'additionnalité (art. 4(2)), clause de prix bas appliquée aux
  deux règles, hydrogène stocké compté comme produit, PPA plafonné à 2 × la consommation. La règle de 2041 sur
  l'origine du CO₂ (règlement 2023/1185 : biogénique ou atmosphérique seulement) n'est pas une contrainte ici.
- Prévision parfaite, plancher de prix à 0, pas de taxes ni réseau ; l'année météo des profils du PPA est celle de la
  série de prix (PECD par défaut pour TYNDP 2024 et fos-sur-mer).
- Un seul site, une seule année ; aucun chiffre d'une étude interne ni d'un rapport non public — sources
  publiques uniquement (`hypotheses.yaml` : statut de chaque valeur).

## Pistes de mini-projet (sur la carte aussi)

- Voie méthanol (MeTJ) au lieu du FT direct : que change le choix de la synthèse ?
- Produire en France ou importer d'un pays au soleil abondant (cas J), avec la chaîne de transport.
- La règle de 2041 sur l'origine du CO₂ comme contrainte réelle : fermer la route cimenterie à partir de 2041.
- Plafond du PPA à 1,5 × ou 3 ×, cavité saline (cas D), électrolyseur surdimensionné sous la règle horaire.
- Autre année météo (famille `meteo`), autres scénarios de fos-sur-mer (gaz à 30,4 €/MWh).
