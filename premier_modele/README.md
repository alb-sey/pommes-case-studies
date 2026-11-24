# Premiers pas : un modèle pommes_craft en huit étapes

Le point de départ du parcours du cours ES (MINES Paris – PSL, 30 novembre au 4 décembre 2026), à faire avant les
cas. Le notebook [`notebook.ipynb`](notebook.ipynb) construit pas à pas le modèle d'une zone qui consomme 1 MW et
achète son électricité au prix horaire français de 2030 (TYNDP 2026 NT+) ; il y ajoute un parc solaire dont pommes
choisit la taille, une turbine à gaz existante et un délestage explicite, lit la solution et les prix duaux, puis
relance le même modèle sous les quatre jeux de prix du dépôt. Chaque étape finit par une valeur attendue.

Durée : une heure environ. Les huit étapes font treize résolutions HiGHS, 16 s de bout en bout sur un MacBook Pro M3
Max (24/11/2026).

Ce dossier n'est pas un cas : il n'a pas de `card.yaml`, et le site des cas comme `tests/test_cases.py` ne le
ramassent pas.

## L'ouvrir en local

Depuis la racine du dépôt, venv activé (installation : README du dépôt, « Installer ») :

```bash
jupyter lab premier_modele/notebook.ipynb
```

Le notebook trouve le dépôt qu'il soit ouvert depuis `premier_modele/` ou depuis la racine ; sa première cellule
n'installe rien en local. Pour le réexécuter en entier et garder ses sorties :

```bash
source .venv/bin/activate     # le noyau « python3 » du venv lance « python » : il faut le venv dans le PATH
jupyter nbconvert --to notebook --execute --inplace premier_modele/notebook.ipynb
```

## L'ouvrir sur Google Colab

1. Téléchargez `premier_modele/notebook.ipynb` depuis la page GitLab du dépôt, puis, dans Colab, Fichier › Importer
   un notebook.
2. Exécutez la première cellule : elle clone le dépôt et installe `requirements.txt` (2 à 3 minutes, presque sans
   affichage), puis s'arrête sur `RedemarrezLaSession`.
3. Exécution › Redémarrer la session, puis relancez la première cellule, et seulement elle ; continuez ensuite dans
   l'ordre. Les conflits que pip signale avec des paquets de Colab sont sans effet ici.

## Versions

Les valeurs attendues dépendent des versions épinglées dans [`../requirements.txt`](../requirements.txt) :
pommes 0.11.0, pommes-craft 0.6.0, linopy 0.10.1, highspy 1.15.1 (solveur HiGHS), polars 2.1.0, numpy 2.5.4.
Vérifiées le 24/11/2026 en Python 3.12.8 (macOS arm64). Un écart au centime près est normal, au pour cent ne l'est
pas.

## L'aide `%%craft`

Une fois le dépôt trouvé par la première cellule, `%load_ext pommes_cases.craft` donne une commande de cellule qui écrit
les gestes simples pour vous : « rajoute-moi une centrale PV », « trace la production PV et les prix », « ajoute une
batterie de 2 h ». Elle pose la cellule sous votre demande sans l'exécuter ; vous la relisez et la lancez. Après chaque
cellule, un contrôle signale les valeurs laissées au défaut qui pèsent (un taux de financement à 0, un délestage gratuit).
Mode d'emploi, réglages et mesures : [`docs/craft.md`](../docs/craft.md).
