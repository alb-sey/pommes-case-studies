# Cas 0 — Les scénarios de prix : pourquoi divergent-ils ?

Les cas suivants placent une installation (batterie, électrolyseur, chaudière, flotte de VE) face à un prix
horaire de l'électricité. Ce prix sort d'un autre modèle, sous d'autres hypothèses. Ce cas met côte à côte, pour la
France, les jeux de prix du dépôt (`data/prix/`) : moyenne, écart-type, heures sous 5 €/MWh, heures au plafond,
monotones 2030 et 2040, et les artefacts de chaque jeu (paliers, plancher à 0, plafond) ; puis **pourquoi** ils
divergent, un levier à la fois, sans optimisation. Un cas d'école, pas une prévision.

| fichier | rôle |
|---|---|
| `notebook.ipynb` | le récit, exécuté avec ses sorties (en anglais) |
| `analyse.py` | indicateurs, artefacts, leviers (`pourquoi`), paliers (`paliers`) et figures ; `python 00_prix/analyse.py` refait `figures/` |
| `hypotheses.yaml` | les valeurs de lecture de la section « Pourquoi » (séries comparées, gaz, CO₂, rendements), avec source et statut ; lues par `analyse.py` |
| `figures/divergence_{fr,en}.png` | la figure « les jeux de prix divergent » |
| `figures/pourquoi_{fr,en}.png` | la figure « un levier à la fois » |
| `page.html` | la page « jouer » : monotones, heures sous 5 €/MWh et artefacts par zone, année et jeu (FR/EN par `?lang=en`, autonome, hors ligne) |
| `build_page.py`, `page_modele.html` | construisent `page.html` avec les fonctions d'`analyse.py`, pour les sept zones des jeux publiés |

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python 00_prix/analyse.py
python 00_prix/build_page.py     # page.html (≈ 10 s), à refaire après un commit pour que le pied cite ce commit
jupyter nbconvert --to notebook --execute --inplace 00_prix/notebook.ipynb
python tests/test_prices.py      # format, refus d'un fichier modifié, passage dans NetImport
```

## Pourquoi divergent-ils ?

Le jeu POMMES publie des séries qui ne diffèrent que par une hypothèse (30 années météo, 11 prix du gaz, trois
niveaux de demande, deux trajectoires françaises) et partage hypothèses, gaz, CO₂ et années météo avec le TYNDP 2026 :
deux séries côte à côte isolent un levier. Prix moyen français (€/MWh), `analyse.pourquoi()` :

| levier | ce qui reste fixé | 2030 | 2040 |
|---|---|---|---|
| météo (30 années) | POMMES, gaz du TYNDP, demande 100 % | 38 → 64 | 16 → 72 |
| gaz 15 → 65 €/MWh | POMMES, demande 100 %, météo par défaut | 38 → 79 | 31 → 55 |
| demande −7,5 % → +7,5 % | POMMES, gaz 30 €/MWh, météo par défaut | 27 → 79 | 19 → 79 |
| trajectoire française PPE → TYNDP | POMMES, gaz 30 €/MWh, demande 100 % | 42 → 52 | 35 → 38 |
| modèle POMMES → TYNDP 2026 | hypothèses, gaz, CO₂ et météo du TYNDP 2026 | 55,9 → 57,5 | 44,0 → 65,3 |
| heures ≥ 1 000 €/MWh (TYNDP 2024 NT) | sans → avec elles | 59,5 → 60,2 | 61,7 → 73,3 |

- En 2040, la météo seule, 7,5 % de demande ou le choix du modèle font chacun l'écart entre les jeux (44 à 73 €/MWh).
- Le gaz pèse ≈ 0,8 €/MWh d'électricité par €/MWh de gaz en 2030, moins de 0,5 en 2040.
- La demande agit de façon asymétrique : +7,5 % crée 27 heures à 1 000 €/MWh ou plus (≈ 9 €/MWh de la moyenne).
- Les 42 heures de défaillance du TYNDP 2024 NT 2040 font 11,6 €/MWh de sa moyenne et presque toute sa volatilité
  (écart-type 176 → 47 €/MWh).
- Pondérer les 3 années météo du TYNDP par leurs poids officiels : 62,8 au lieu de 65,3 €/MWh (TYNDP 2026, 2040).
- **Paliers de 2030** (`analyse.paliers()`) : 84,4 €/MWh au TYNDP 2024 contre 90,9 au TYNDP 2026. Le gaz + CO₂ du
  TYNDP 2026 coûte 16 % de plus (gaz 33,2 et CO₂ 97,5 €/t contre 22,6 et 113,4), son palier 8 % de plus seulement :
  rendements implicites 0,55 et 0,60. Les cycles combinés français du TYNDP 2026 (rendements 0,56 à 0,60, lus dans
  `data/europe`) coûtent 90,3 à 96,6 €/MWh ; le nucléaire, 15,63 €/MWh, est un palier commun au TYNDP 2026 et à
  POMMES. Le palier principal de POMMES (85,7 €/MWh, rendement implicite 0,63) n'est pas un cycle combiné français :
  non identifié ici.

## Limites

- **Périmètre** : France (les six voisins sur la page, sans la section « Pourquoi »), années cibles 2030 et 2040 pour
  les leviers ; les leviers n'existent que dans le jeu POMMES, sauf le modèle (TYNDP 2026) et les heures de
  défaillance (TYNDP 2024).
- **Prix de modèle** : plancher à 0 €/MWh (aucun prix négatif, quand le marché en a eu 352 heures en 2024 et 513 en
  2025), plafond de défaillance (3 000 €/MWh, ou de 1 000 à 2 864 au TYNDP 2026), prévision parfaite d'une année.
- **Un levier à la fois** : les effets ne s'additionnent pas (la pente du gaz dépend de la demande et de la météo).
- **Le TYNDP 2026 est un brouillon** (juin 2026) ; la version finale peut changer ses prix.
- Ce que change la trajectoire « PPE » (parc, demande) n'est pas détaillé dans `scenarios.csv` ; les paliers non
  identifiés (85,7 €/MWh de POMMES, 27,3 €/MWh du TYNDP 2024) restent des pistes.

Le notebook ne compare que les quatre jeux de référence (`PUBLICS`). `analyse.jeux(locaux=True)` ajoute les autres
jeux présents qui déclarent une série centrale (`papier_tyndp`, ceux de `data/prix_locaux/`) ; `python 00_prix/analyse.py --locaux` écrit alors ses figures dans un dossier ignoré
par git, jamais dans `figures/`.
