"""Bibliothèque courte partagée par les cas d'étude (prix, briques de modèle).

linopy 0.10 annonce sa sémantique « v1 » par un ``LinopySemanticsWarning`` à chaque masque ou NaN qu'il rencontre, des
dizaines par construction de modèle, presque tous dans le code de pommes. pommes 0.11 garde la sémantique « legacy »
(il exige linopy < 0.11) : ces avertissements ne disent rien d'utile à qui fait tourner un cas, on les tait dès qu'on
importe ``pommes_cases``.
"""

import warnings

from linopy import LinopySemanticsWarning

warnings.filterwarnings("ignore", category=LinopySemanticsWarning)
