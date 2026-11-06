# Cas 0 — Les scénarios de prix : pourquoi divergent-ils ?

Les cas suivants placent une installation (batterie, électrolyseur, chaudière, flotte de VE) face à un prix
horaire de l'électricité. Ce prix sort d'un autre modèle, sous d'autres hypothèses. Ce cas met côte à côte, pour la
France, les jeux de prix du dépôt (`data/prix/`) : moyenne, écart-type, heures sous 5 €/MWh, heures au plafond,
monotones 2030 et 2040, et les artefacts de chaque jeu (paliers, plancher à 0, plafond). Un cas d'école, pas une
prévision.

| fichier | rôle |
|---|---|
| `notebook.ipynb` | le récit, exécuté avec ses sorties (en anglais) |
| `analyse.py` | indicateurs, artefacts et figure ; `python 00_prix/analyse.py` refait `figures/` |
| `figures/divergence_{fr,en}.png` | la figure « les jeux de prix divergent » |

## Reproduire

Depuis la racine du dépôt, venv activé (`requirements.txt`), sans réseau :

```bash
python 00_prix/analyse.py
jupyter nbconvert --to notebook --execute --inplace 00_prix/notebook.ipynb
python tests/test_prices.py      # format, refus d'un fichier modifié, passage dans NetImport
```

Le notebook ne lit que les jeux publiés. `analyse.jeux(locaux=True)` ajoute ceux de `data/prix_locaux/` qui
déclarent une série centrale ; `python 00_prix/analyse.py --locaux` écrit alors ses figures dans un dossier ignoré
par git, jamais dans `figures/`.
