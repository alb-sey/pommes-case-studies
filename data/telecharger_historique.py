"""Télécharge, avec votre propre jeton ENTSO-E, les prix day-ahead observés 2019-2025 (FR et cinq voisins).

Le dépôt ne contient pas ces séries horaires : les prix day-ahead ne sont pas dans la liste des données d'ENTSO-E
réutilisables librement, et les bourses (EPEX SPOT, GME…) en réservent la diffusion. Chacun les télécharge donc
pour son usage, depuis la plateforme de transparence d'ENTSO-E (https://transparency.entsoe.eu/), et ne les
republie pas. Le dépôt ne publie que leurs statistiques annuelles (``data/prix/historique_stats.csv``).

Le jeton : créer un compte sur la plateforme de transparence, demander l'accès à l'API (courriel à
transparency@entsoe.eu, objet « Restful API access »), puis générer le jeton dans les réglages du compte. Ensuite :

    export ENTSOE_API_KEY=<votre jeton>
    python data/telecharger_historique.py                  # 6 zones × 7 ans ; relancé, il reprend où il s'est arrêté
    python data/telecharger_historique.py --annees 2024 2025 --zones FR ES

Le jeu est écrit dans ``data/prix_locaux/`` (ignoré par git) sous le nom ``historique`` ; le lecteur habituel le lit :

    load_prices("historique", "day-ahead", "FR", 2024)      # 8 760 h, heure de Paris, 29 février retiré

Les réponses brutes de l'API sont gardées dans ``data/brut/entsoe/`` (ignoré par git) : relancer ne retélécharge
que ce qui manque. Conventions : heure de Paris (début de l'heure) ; depuis le passage au pas de 15 min
(1er octobre 2025), le prix horaire est la moyenne des quatre quarts d'heure ; un trou de 6 h au plus est comblé par
interpolation linéaire et compté dans le datapackage ; un trou plus long arrête le script.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import pandas as pd

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from construire_prix import HIST_COLS, HIST_DESC, HIST_LICENCE, LOCAL, ecrire_jeu, historique_long  # noqa: E402

BRUT = ICI / "brut" / "entsoe"
ZONES_ENTSOE = {"FR": "FR", "DE": "DE_LU", "BE": "BE", "ES": "ES", "IT": "IT_NORD", "CH": "CH"}
TROU_MAX = 6  # heures comblées par interpolation, au plus, d'affilée
TZ = "Europe/Paris"


def telecharger(client, zone: str, annee: int) -> pd.Series:
    """Prix day-ahead d'une zone pour une année civile (heure de Paris), au pas publié ; mis en cache."""
    fichier = BRUT / f"day_ahead_{ZONES_ENTSOE[zone]}_{annee}.parquet"
    if fichier.exists():
        return pd.read_parquet(fichier)["price"]
    debut = pd.Timestamp(f"{annee}-01-01", tz=TZ)
    fin = pd.Timestamp(f"{annee + 1}-01-01", tz=TZ)
    for essai in range(5):
        try:
            s = client.query_day_ahead_prices(ZONES_ENTSOE[zone], start=debut, end=fin)
            break
        except Exception as exc:  # coupure réseau, limite de débit de l'API
            if essai == 4:
                raise
            print(f"  {zone} {annee} : nouvel essai ({exc})", flush=True)
            time.sleep(10 * (essai + 1))
    s = s.rename("price").astype(float)
    BRUT.mkdir(parents=True, exist_ok=True)
    s.to_frame().to_parquet(fichier)
    return s


def horaire(s: pd.Series, annee: int) -> tuple[pd.Series, int]:
    """Série au pas publié (60 ou 15 min) → 8 760 ou 8 784 heures de Paris ; renvoie aussi le nombre d'heures comblées.

    Les doublons sont retirés ; les quarts d'heure sont moyennés ; un trou d'au plus TROU_MAX heures est interpolé.
    """
    s = s[~s.index.duplicated()].sort_index()
    s.index = s.index.tz_convert(TZ)
    idx = pd.date_range(f"{annee}-01-01", f"{annee}-12-31 23:00", freq="1h", tz=TZ)
    h = s.resample("1h").mean().reindex(idx)
    manque = h.isna()
    if manque.any():
        longueur = manque.groupby((~manque).cumsum()).transform("sum").where(manque, 0)
        if longueur.max() > TROU_MAX:
            debut = longueur.idxmax()
            raise ValueError(f"trou de {int(longueur.max())} h à partir de {debut} : relancer plus tard, ou "
                             "réduire --annees")
        h = h.interpolate(limit_area="inside").bfill().ffill()
    return h, int(manque.sum())


def construire(client, annees: list[int], zones: list[str], dossier: Path = LOCAL) -> Path:
    """Télécharge, met au pas horaire et écrit le jeu ``historique`` dans ``dossier``."""
    colonnes, combles = {}, {}
    for z in zones:
        morceaux = []
        for a in annees:
            print(f"{z} {a}", flush=True)
            h, n = horaire(telecharger(client, z, a), a)
            morceaux.append(h)
            if n:
                combles[f"{z} {a}"] = n
        colonnes[HIST_COLS[z]] = pd.concat(morceaux)
    long = historique_long(pd.DataFrame(colonnes), annees, zones)
    meta = {
        "titre": "Prix day-ahead observés, téléchargés par l'utilisateur avec son jeton (usage personnel)",
        "source": "ENTSO-E Transparency Platform, prix day-ahead (document A44, art. 12.1.D du règlement 543/2013), "
                  "API REST, via entsoe-py",
        "url": "https://transparency.entsoe.eu/",
        "licence": HIST_LICENCE,
        "attribution": "ENTSO-E Transparency Platform",
        "script": "data/telecharger_historique.py",
        "meteo_defaut": None,
        "heure_0": "1er janvier 00:00, heure de Paris",
        "traitements": "année civile en heure de Paris, 29 février retiré ; pas de 15 min ramené à l'heure par "
                       f"moyenne ; trous d'au plus {TROU_MAX} h interpolés (heures comblées : "
                       + (", ".join(f"{k} : {v}" for k, v in combles.items()) or "aucune")
                       + ") ; DE = DE-LU, IT = Italie Nord ; pas de GB.",
        "artefacts": "prix de marché : négatifs possibles (plancher -500 €/MWh) ; plafond d'harmonisation européen "
                     "(+4 000 puis +5 000 €/MWh).",
    }
    return ecrire_jeu(long, "historique", dossier, meta, HIST_DESC)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jeton", default=os.environ.get("ENTSOE_API_KEY"),
                    help="jeton de l'API ENTSO-E (par défaut : variable d'environnement ENTSOE_API_KEY)")
    ap.add_argument("--annees", type=int, nargs="+", default=list(range(2019, 2026)))
    ap.add_argument("--zones", nargs="+", default=list(ZONES_ENTSOE), choices=list(ZONES_ENTSOE))
    ap.add_argument("--dossier", type=Path, default=LOCAL,
                    help="où écrire le jeu (défaut : data/prix_locaux/, que lit load_prices)")
    args = ap.parse_args()
    if not args.jeton:
        ap.error("pas de jeton : export ENTSOE_API_KEY=<votre jeton>, ou --jeton (voir l'aide pour l'obtenir)")
    from entsoe import EntsoePandasClient

    construire(EntsoePandasClient(api_key=args.jeton), sorted(args.annees), args.zones, args.dossier)


if __name__ == "__main__":
    main()
