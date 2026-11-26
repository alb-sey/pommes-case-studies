# `%%craft` : une aide qui écrit les gestes simples de pommes_craft dans votre notebook

`%%craft` est une commande de cellule du dépôt des cas. Vous écrivez une demande en français, elle vous pose une
cellule de code Python juste en dessous, et vous la lancez vous-même après l'avoir lue. Elle sert aux gestes simples :
ajouter un composant (une centrale, une batterie, un réseau), tracer une courbe, lire un résultat. Ce qui n'est pas dans
son aide peut mal marcher : c'est une aide expérimentale, pas un oracle.

## L'utiliser

Dans un notebook du dépôt (en local, sur le JupyterHub des Mines ou sur Colab), après la première cellule du notebook
`premier_modele` (celle qui trouve le dépôt) :

```python
%load_ext pommes_cases.craft
```

Puis, dans une cellule :

```
%%craft
rajoute-moi une centrale PV
```

La commande affiche le modèle qu'elle interroge, pose la cellule proposée sous votre demande, dit en une phrase ce
qu'elle fait, et signale ce qu'elle a vu : un nombre qu'elle ne retrouve ni dans votre demande, ni dans vos cellules, ni
dans ses valeurs sourcées ; une valeur qu'il vous reste à renseigner (`A_RENSEIGNER`, en première ligne). **Relisez la
cellule avant de la lancer** (Maj + Entrée). Si elle échoue, relancez `%%craft` avec « corrige » ou la même demande :
l'erreur de la dernière cellule est jointe d'elle-même.

Après chaque cellule que vous exécutez, un contrôle lit les modèles que vous venez de résoudre et dit ce qui pèse sur
le résultat : un investissement annualisé sans intérêt (`finance_rate` laissé à 0), une durée de vie laissée au défaut
de 5 ans, un composant sans aucun coût, un délestage ou un import gratuit, un coût total nul. Il parle, il ne bloque
rien. Vous pouvez l'appeler à la main :

```python
from pommes_cases.craft import controler
controler(m)
```

## Ce qu'elle sait

L'aide envoyée au modèle de langage tient en une page (`pommes_cases/craft/aide.md`) : l'API utile de pommes_craft
0.6.0, les règles (réutiliser les cellules, reconstruire le modèle plutôt que le modifier, aucun nombre inventé, unités
de pommes), les données du dépôt (prix, météo), comment lire les résultats, un tableau de valeurs sourcées (PV et
batterie du TYNDP 2024, taux de financement), et une vingtaine d'exemples (`pommes_cases/craft/exemples.yaml`, dont
treize sont envoyés au modèle). La commande y ajoute le code de vos cellules déjà exécutées sans erreur et un inventaire
des variables de votre noyau. Rien d'autre : elle ne connaît pas les briques des cas des mini-projets
(`pommes_cases.blocks`, `systeme_fr`, `europe`), sauf ce que vos cellules lui montrent.

Quand elle n'a pas la valeur d'un coût ou d'un rendement, elle ne l'invente pas : elle écrit `A_RENSEIGNER = None` en
première ligne et vous le dit. C'est à vous de la chercher et de la sourcer.

## Le modèle de langage

Par défaut, un modèle local servi par Ollama : `gemma4:26b`, sur la machine du JupyterHub (ou sur votre ordinateur si
vous avez installé Ollama). Une réponse prend 4 à 10 secondes ; quand plusieurs personnes demandent en même temps,
elles attendent un peu. En secours, si une clé d'API vous a été remise, l'API Anthropic (`claude-haiku-5-5`).

Réglages, par variables d'environnement ou par `pommes_cases.craft.regler(...)` :

| variable | rôle | défaut |
|---|---|---|
| `POMMES_CRAFT_HOTE` | l'adresse d'Ollama | `OLLAMA_HOST`, sinon `http://localhost:11434` |
| `POMMES_CRAFT_MODELE` | le modèle Ollama | `gemma4:26b` |
| `POMMES_CRAFT_CLE` | la clé de l'API de secours | `ANTHROPIC_API_KEY`, sinon la clé écrite seule sur la première ligne du fichier `~/.config/pommes_craft/cle`, sinon aucune |
| `POMMES_CRAFT_SECOURS_MODELE` | le modèle de secours | `claude-haiku-5-5` |
| `POMMES_CRAFT_DELAI` | secondes d'attente d'Ollama avant le secours | 60 |

Sans Ollama joignable et sans clé, la commande le dit et ne pose rien.

### Hors du JupyterHub

Sur votre ordinateur ou sur Colab, il n'y a pas de modèle local : `%%craft` passe par l'API Anthropic, avec la clé que
l'équipe enseignante vous a remise. Rien d'autre ne change : même aide, mêmes vérifications, même contrôle.

1. **Installez le dépôt** et son environnement Python comme le dit la section « Installer » du
   [README](../README.md). La bibliothèque `anthropic` vient avec `requirements.txt`.
2. **Rangez la clé une fois pour toutes** dans un fichier, seule, sur une ligne :

   ```bash
   mkdir -p ~/.config/pommes_craft
   nano ~/.config/pommes_craft/cle        # collez la clé, enregistrez (Ctrl+O, Entrée), quittez (Ctrl+X)
   chmod 600 ~/.config/pommes_craft/cle   # lisible par vous seul
   ```

   Sous Windows, le fichier est `C:\Users\<vous>\.config\pommes_craft\cle` (sans extension). La commande le lit
   d'elle-même à chaque session.
3. **Sur Colab**, le disque est effacé à chaque session : rangez plutôt la clé dans les secrets du notebook (icône
   de clé dans la barre de gauche, nom `POMMES_CRAFT_CLE`, accès au notebook coché), puis, en tête du notebook :

   ```python
   import os
   from google.colab import userdata
   os.environ["POMMES_CRAFT_CLE"] = userdata.get("POMMES_CRAFT_CLE")
   ```

4. **Vérifiez** : à la première demande, la commande écrit « Je demande une cellule à claude-haiku-5-5 (API
   Anthropic)… ». Une réponse prend 3 à 7 secondes.

**La clé appartient au cours** : ne l'écrivez jamais dans un notebook, un fichier du dépôt, un
message ou une capture d'écran, et ne la donnez à personne. Elle sert à toute la promotion, son budget est plafonné, et
elle cesse de fonctionner le 4 décembre. Si elle ne répond plus avant, prévenez l'équipe enseignante.

Quand trop d'élèves demandent en même temps, l'API refuse un moment : la commande l'écrit (« trop de demandes en même
temps. Nouvel essai dans 20 s… ») et réessaie seule, trois fois, sur une minute environ. Laissez-la attendre. Si elle
finit par « l'API de secours est saturée », patientez une minute avant de relancer la cellule : relancer tout de suite
allonge la file de tout le monde.

## Ce qu'on a mesuré

Le banc `tests/banc_craft.py` fait passer seize demandes typiques, en quatre séquences qui partent du notebook
`premier_modele`, chaque cellule proposée étant exécutée dans un vrai noyau, puis vérifiée : composants présents,
coefficients attendus, figure produite, sortie lue, défauts attrapés par le contrôle, aucun nombre inventé. Les
rapports sont dans `docs/craft/banc/`. Résultats sur gemma4:26b (Mac M3 Max, 24/11/2026, trois passages) : toutes
les cellules s'exécutent et sont justes au sens du banc, en 22 s par demande
(`docs/craft/banc/v4.1_gemma4_26b/synthese.md`). Après la correction de la vente au réseau, la mesure des séquences
b et d (`docs/craft/banc/v4.5_gemma4_26b/synthese.md`) donne 96 % de cellules justes. Vendre au réseau
sans plafond donné reste la demande la plus fragile : relisez le plafond d'export.

Pour refaire la mesure, Ollama lancé et le modèle téléchargé (`ollama pull gemma4:26b`) :

```bash
PATH=$PWD/.venv/bin:$PATH python tests/banc_craft.py --passages 3 --tag v4   # ≈ 30 min
python tests/banc_craft.py --exemples                                          # les exemples de l'aide, sans serveur
python tests/test_craft.py                                                     # les contrôles, sans serveur
```

## Limites

- La commande ne connaît que ce que l'aide et vos cellules lui disent. Hors du notebook `premier_modele` et des gestes
  qu'il enseigne, le modèle se trompe plus souvent : relisez d'autant plus.
- Le contrôle ne distingue pas une valeur laissée au défaut d'une valeur écrite égale au défaut : il signale ce qui
  pèse, à vous de décider.
- Le modèle local ne réfléchit pas (`think` à off) : une demande longue ou ambiguë donne une cellule approximative.
  Découpez : un geste par demande.
- Sur le hub, quatre demandes à la fois sont servies ; les autres attendent leur tour.
