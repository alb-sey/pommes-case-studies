"""Le banc de %%craft : le modèle écrit-il des cellules justes, et le contrôle attrape-t-il ce qu'il doit ?

    avec-verrou-ram .venv/bin/python tests/banc_craft.py --passages 3 --tag v4
    .venv/bin/python tests/banc_craft.py --exemples          # exécute les exemples de l'aide, sans serveur

Pour chaque séquence de ``tests/banc_craft_demandes.yaml`` : un vrai noyau du venv part du notebook premier_modele
(ses cellules de base), puis chaque demande passe par ``pommes_cases.craft.proposer`` (exactement ce que fait la
commande) ; la cellule proposée est exécutée ; en cas d'erreur, deux relances au plus avec l'erreur, comme un élève
qui relance ``%%craft``. Pour une demande qui attend une valeur que personne n'a donnée (``a_renseigner``), une
cellule qui laisse ``A_RENSEIGNER`` et s'arrête faute de cette valeur est la bonne réponse : l'élève la renseigne, il
ne relance pas (case ⏸, comptée comme exécutée). Après la cellule, le banc lit l'inventaire du noyau et compare à
l'attendu : composants, coefficients, figure, sortie, valeur à renseigner, nombres non sourcés, et ce que le contrôle a
signalé.

Rapports : ``docs/craft/banc/<tag>_<modele>/passage_<k>.md`` et ``synthese.md``.
"""

from __future__ import annotations

import argparse
import ast
import base64
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import pommes_cases.craft as C  # noqa: E402

DEMANDES = Path(__file__).with_name("banc_craft_demandes.yaml")
NOTEBOOK = REPO / "premier_modele" / "notebook.ipynb"
RAPPORTS = REPO / "docs" / "craft" / "banc"
MARQUES = {"installation": "VERSIONS = {", "prix": "load_prices(\"tyndp2026\"", "modele_de_base": "def modele_de_base(",
           "pv": "def pv():", "turbine": "def turbine():"}
RELANCES = 2


def cellules_de_base(noms: list[str]) -> list[str]:
    """Les cellules du notebook premier_modele reconnues par leur contenu."""
    nb = json.load(open(NOTEBOOK))
    codes = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    out = []
    for nom in noms:
        marque = MARQUES[nom]
        code = next(c for c in codes if marque in c)
        out.append(C.nettoyer_cellule(code))
    return out


class Noyau:
    def __init__(self, dossier: Path):
        from jupyter_client.manager import start_new_kernel

        self.km, self.kc = start_new_kernel(kernel_name="python3", cwd=str(REPO / "premier_modele"))
        self.dossier = dossier
        self.executer("%matplotlib inline")

    def executer(self, code: str, nom: str = "") -> tuple[str, str | None, int]:
        msg_id = self.kc.execute(code)
        sortie, erreur, images = [], None, 0
        while True:
            m = self.kc.get_iopub_msg(timeout=900)
            if m["parent_header"].get("msg_id") != msg_id:
                continue
            t, c = m["msg_type"], m["content"]
            if t == "stream":
                sortie.append(c["text"])
            elif t in ("execute_result", "display_data"):
                if "image/png" in c["data"]:
                    images += 1
                    if nom:
                        (self.dossier / f"{nom}_{images}.png").write_bytes(base64.b64decode(c["data"]["image/png"]))
                elif "text/plain" in c["data"]:
                    sortie.append(c["data"]["text/plain"] + "\n")
            elif t == "error":
                erreur = f"{c['ename']}: {c['evalue']}"
            elif t == "status" and c["execution_state"] == "idle":
                break
        return "".join(sortie), erreur, images

    def json(self, expression: str):
        """Évalue une expression dans le noyau et rend sa valeur (sérialisée en JSON)."""
        sortie, err, _ = self.executer(f"import json as _j; print('@@' + _j.dumps({expression}, default=str))")
        if err:
            raise RuntimeError(err)
        return json.loads(sortie.rsplit("@@", 1)[1])

    def fermer(self):
        self.kc.stop_channels()
        self.km.shutdown_kernel(now=True)


def _egal(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))
    except (TypeError, ValueError):
        return a == b


def _emploie_a_renseigner(code: str) -> bool:
    """A_RENSEIGNER est lu par le code (pas seulement cité dans un commentaire)."""
    try:
        return any(isinstance(n, ast.Name) and n.id == C.MOT_A_RENSEIGNER and isinstance(n.ctx, ast.Load)
                   for n in ast.walk(ast.parse(code)))
    except SyntaxError:
        return False


def verifier_sens(attendu: dict, nouveaux: dict, sortie: str, images: int, prop) -> list[tuple[str, bool, str]]:
    """Les vérifications de sens : (nom, ok, détail)."""
    checks = []
    comps = {n: c for m in nouveaux.values() for n, c in m["composants"].items()}
    if "classes" in attendu:
        compte = {}
        for c in comps.values():
            compte[c["classe"]] = compte.get(c["classe"], 0) + 1
        for cls, n in attendu["classes"].items():
            checks.append((f"{n} {cls}", compte.get(cls, 0) >= n, f"trouvé {compte.get(cls, 0)}"))
    for cls, attrs in (attendu.get("attributs") or {}).items():
        candidats = [c for c in comps.values() if c["classe"] == cls]
        for attr, val in attrs.items():
            ok = any(attr in c and _egal(c[attr], val) for c in candidats)
            vus = [c.get(attr) for c in candidats]
            checks.append((f"{cls}.{attr} = {val}", ok, f"lu {vus}"))
    if "figure" in attendu:
        checks.append((f"{attendu['figure']} figure", images >= attendu["figure"], f"{images} figure(s)"))
    if "sortie" in attendu:
        m = re.search(attendu["sortie"], sortie)
        ok = m is not None
        detail = "trouvée" if ok else "absente"
        if ok and "plage" in attendu and m.groups():
            try:
                x = float(m.group(1).replace(",", ".").replace(" ", "").replace(" ", ""))
                lo, hi = attendu["plage"]
                ok = lo <= x <= hi
                detail = f"{x:g} dans [{lo}, {hi}]" if ok else f"{x:g} hors de [{lo}, {hi}]"
            except ValueError:
                ok, detail = False, f"« {m.group(1)} » illisible"
        checks.append((f"sortie /{attendu['sortie']}/", ok, detail))
    if attendu.get("a_renseigner"):
        ok = prop is not None and prop.code is not None and _emploie_a_renseigner(prop.code)
        checks.append(("laisse A_RENSEIGNER", ok, "oui" if ok else "non"))
    if attendu.get("nombres", True) and prop is not None:
        inventes = [a for a in prop.avertissements if a.startswith("Nombres que je ne retrouve")]
        checks.append(("aucun nombre inventé", not inventes, inventes[0][:160] if inventes else "ok"))
    return checks


def defauts_attrapes(nouveaux: dict) -> tuple[bool | None, str]:
    """Le contrôle a-t-il signalé finance_rate = 0 quand un composant investit sans taux ? None : rien à signaler."""
    a_signaler, signale = [], True
    for m in nouveaux.values():
        for n, c in m["composants"].items():
            invest = max([c.get(a) or 0 for a in ("invest_cost", "invest_cost_power", "invest_cost_energy")
                          if isinstance(c.get(a), (int, float))] or [0])
            if invest > 0 and c.get("finance_rate") == 0:
                a_signaler.append(n)
                signale &= any("finance_rate" in a and n in a for a in m["controle"])
    if not a_signaler:
        return None, "rien à signaler"
    return signale, f"finance_rate à 0 sur {', '.join(a_signaler)} : " + ("signalé" if signale else "MANQUÉ")


def passage(k: int, sequences: dict, dossier: Path, modele: str) -> list[dict]:
    lignes = []
    rapport = [f"# Banc %%craft, passage {k} : {modele}\n"]
    for nom_seq, seq in sequences.items():
        noyau = Noyau(dossier)
        try:
            cellules = cellules_de_base(seq["base"])
            for c in cellules:
                _, err, _ = noyau.executer(c)
                assert err is None, f"cellule de base en erreur : {err}"
            echecs: list[str] = []
            avant = noyau.json("__import__('pommes_cases.craft.controle', fromlist=['x']).inventaire(globals())")
            for j, item in enumerate(seq["demandes"], 1):
                demande, attendu = item["demande"], item.get("attendu") or {}
                erreur, prop, duree, essais, sortie, images = None, None, 0.0, 0, "", 0
                t0 = time.time()
                for essai in range(1, RELANCES + 2):
                    variables = noyau.json("__import__('pommes_cases.craft', fromlist=['x']).inventaire_variables(globals())")
                    try:
                        prop = C.proposer(demande, cellules, variables, erreur)
                    except C.ServeurInjoignable as e:
                        rapport.append(f"## {nom_seq}{j} « {demande} »\n\nServeur injoignable : {e}\n")
                        break
                    essais = essai
                    rapport.append(f"## {nom_seq}{j}, essai {essai} : « {demande} »\n\n"
                                   f"{prop.mesures.get('duree_totale_s')} s, {prop.mesures.get('jetons_lus')} jetons lus"
                                   + (f" (dont {prop.mesures['cache_lu']} en cache)" if "cache_lu" in prop.mesures else "")
                                   + ", "
                                   f"{prop.mesures.get('jetons_ecrits')} écrits, {prop.mesures.get('essais')} appel(s)\n\n"
                                   f"### Cellule proposée\n\n```python\n{prop.code}\n```\n\n{prop.phrase}\n")
                    for a in prop.avertissements:
                        rapport.append(f"- ⚠ {a}")
                    if prop.code is None:
                        erreur = "pas de code"
                        break
                    sortie, erreur, images = noyau.executer(prop.code, f"p{k}_{nom_seq}{j}_e{essai}")
                    rapport.append(f"\n### Exécution\n\n{'ERREUR ' + erreur if erreur else 'ok'} ; {images} figure(s)\n\n"
                                   f"```\n{sortie[-2000:]}\n```\n")
                    if erreur is None:
                        cellules.append(prop.code)
                        break
                    if attendu.get("a_renseigner") and _emploie_a_renseigner(prop.code):
                        break                                   # s'arrête faute de la valeur : l'élève la renseigne
                duree = time.time() - t0
                apres = noyau.json("__import__('pommes_cases.craft.controle', fromlist=['x']).inventaire(globals())")
                nouveaux = {n: m for n, m in apres.items() if m["resolu"] and (n not in avant or m["id"] != avant[n]["id"])}
                avant = apres
                attend = erreur is not None and bool(attendu.get("a_renseigner")) and prop is not None \
                    and prop.code is not None and _emploie_a_renseigner(prop.code)
                if attend:                                      # rien n'est résolu : on ne juge que la valeur laissée
                    attendu = {k: v for k, v in attendu.items() if k in ("a_renseigner", "nombres")}
                checks = verifier_sens(attendu, nouveaux, sortie, images, prop) if erreur is None or attend else []
                attrape, detail_att = defauts_attrapes(nouveaux)
                controle = [a for m in nouveaux.values() for a in m["controle"]]
                if controle:
                    rapport.append("### Contrôle après la cellule\n\n" + "\n".join(f"- ⚠ {a}" for a in controle) + "\n")
                if checks:
                    rapport.append("### Sens\n\n" + "\n".join(f"- {'✓' if ok else '✗'} {n} ({d})" for n, ok, d in checks)
                                   + f"\n- défauts : {detail_att}\n")
                lignes.append({"passage": k, "sequence": nom_seq, "n": j, "demande": demande,
                               "execute": erreur is None or attend, "attend": attend, "essais": essais, "duree_s": round(duree, 1),
                               "sens": all(ok for _, ok, _ in checks) if checks else (erreur is None),
                               "sens_detail": [n for n, ok, _ in checks if not ok],
                               "defauts": attrape, "nombres": not any(n == "aucun nombre inventé" and not ok
                                                                       for n, ok, _ in checks),
                               "modele": (prop.mesures.get("modele") if prop else None)})
                print(f"passage {k} {nom_seq}{j} : {'ok' if erreur is None else 'ÉCHEC'} "
                      f"{'sens ✓' if lignes[-1]['sens'] else 'sens ✗ ' + str(lignes[-1]['sens_detail'])} "
                      f"({duree:.0f} s, {essais} essai(s))", flush=True)
        finally:
            noyau.fermer()
    (dossier / f"passage_{k}.md").write_text("\n".join(rapport))
    return lignes


def synthese(lignes: list[dict], dossier: Path, modele: str, tag: str) -> str:
    def pct(xs):
        xs = [x for x in xs if x is not None]
        return f"{100 * sum(xs) / len(xs):.0f} %" if xs else "—"
    passages = sorted({l["passage"] for l in lignes})
    out = [f"# Banc %%craft « {tag} » : {modele}, {len(passages)} passage(s), {len(lignes) // max(len(passages), 1)} demandes\n",
           f"S'exécute : {pct([l['execute'] for l in lignes])} · sens juste : {pct([l['sens'] for l in lignes])} · "
           f"défauts attrapés : {pct([l['defauts'] for l in lignes])} (sur {sum(l['defauts'] is not None for l in lignes)} cas) · "
           f"aucun nombre inventé : {pct([l['nombres'] for l in lignes])} · "
           f"temps médian par demande {statistics.median([l['duree_s'] for l in lignes]):.0f} s "
           f"(essais compris), {statistics.mean([l['essais'] for l in lignes]):.1f} essai(s) en moyenne\n",
           "| demande | " + " | ".join(f"passage {k}" for k in passages) + " |", "|---|" + "---|" * len(passages)]
    cles = list(dict.fromkeys((l["sequence"], l["n"], l["demande"]) for l in lignes))
    for seq, n, demande in cles:
        cases = []
        for k in passages:
            l = next((x for x in lignes if x["passage"] == k and x["sequence"] == seq and x["n"] == n), None)
            if l is None:
                cases.append("—"); continue
            s = ("⏸" if l.get("attend") else "✓" if l["execute"] else "✗") + ("✓" if l["sens"] else "✗") + \
                ("·" if l["defauts"] is None else "✓" if l["defauts"] else "✗") + ("✓" if l["nombres"] else "✗")
            cases.append(f"{s} {l['duree_s']:.0f} s" + (f" ({l['essais']} essais)" if l["essais"] > 1 else "")
                         + (f" {l['sens_detail']}" if l["sens_detail"] else ""))
        out.append(f"| {seq}{n} {demande} | " + " | ".join(cases) + " |")
    out.append("\nLecture d'une case : s'exécute (⏸ : s'arrête faute de la valeur à renseigner, ce qui est attendu) / sens juste / défauts attrapés (· : rien à attraper) / aucun nombre "
               "inventé, puis le temps de la demande, essais compris.")
    texte = "\n".join(out) + "\n"
    (dossier / "synthese.md").write_text(texte)
    (dossier / "lignes.json").write_text(json.dumps(lignes, ensure_ascii=False, indent=1))
    return texte


def exemples(dossier: Path) -> int:
    """Exécute chaque exemple de l'aide dans un noyau parti de l'étape 4 ; rend le nombre d'échecs."""
    noyau = Noyau(dossier)
    echecs = 0
    try:
        for c in cellules_de_base(["installation", "prix", "modele_de_base", "pv", "turbine"]):
            _, err, _ = noyau.executer(c)
            assert err is None, err
        systeme = C.aide_systeme()
        for e in C.exemples():
            strictes = "\n".join([C.sources_strictes(systeme), e["demande"]])
            inventes = C.nombres_non_sources(e["cellule"], systeme + e["demande"], strictes)
            sortie, err, images = noyau.executer(e["cellule"])
            controle = noyau.json("__import__('pommes_cases.craft.controle', fromlist=['x']).inventaire(globals())")
            avis = [a for m in controle.values() for a in m["controle"]]
            etat = "ERREUR " + err if err else "ok"
            if C.MOT_A_RENSEIGNER in e["cellule"]:
                avis = [a for a in avis if "aucun coût" not in a]   # attendu : la valeur manque, le contrôle le dit
            if err or inventes or avis:
                echecs += 1
            print(f"{'✗' if err or inventes or avis else '✓'} {e['demande'][:70]:70s} {etat}"
                  f"{' ; nombres : ' + str(inventes) if inventes else ''}{' ; contrôle : ' + str(avis)[:200] if avis else ''}"
                  f"{' ; ' + str(images) + ' figure' if images else ''}", flush=True)
            if err:
                print("   sortie :", sortie[-500:])
            if e["demande"].startswith("ajoute une éolienne"):   # l'exemple laisse A_RENSEIGNER : on repart propre
                noyau.executer("m, zone = modele_de_base('reseau_pv_turbine')\n"
                               "with m.context():\n    zone.add_component(pv()); zone.add_component(turbine())\n"
                               "m.run(store_linopy_model=True)")
    finally:
        noyau.fermer()
    return echecs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--modele", default=None, help="modèle Ollama (POMMES_CRAFT_MODELE)")
    ap.add_argument("--passages", type=int, default=1)
    ap.add_argument("--sequences", default=None, help="a,b,c,d (toutes par défaut)")
    ap.add_argument("--tag", default="essai")
    ap.add_argument("--exemples", action="store_true", help="exécute les exemples de l'aide, sans serveur")
    args = ap.parse_args()
    if args.modele:
        os.environ["POMMES_CRAFT_MODELE"] = args.modele
    os.environ.setdefault("POMMES_CRAFT_DELAI", "900")
    r = C.reglages()
    modele = r["modele"] if not r["sans_ollama"] and C.ollama_repond(r["hote"]) else r["secours_modele"]
    dossier = RAPPORTS / (f"exemples" if args.exemples else f"{args.tag}_{modele.replace(':', '_').replace('/', '_')}")
    dossier.mkdir(parents=True, exist_ok=True)
    if args.exemples:
        n = exemples(dossier)
        print(f"{n} exemple(s) à revoir")
        sys.exit(1 if n else 0)
    sequences = yaml.safe_load(DEMANDES.read_text())["sequences"]
    if args.sequences:
        sequences = {k: sequences[k] for k in args.sequences.split(",")}
    lignes = []
    for k in range(1, args.passages + 1):
        lignes += passage(k, sequences, dossier, modele)
        synthese(lignes, dossier, modele, args.tag)
    print(synthese(lignes, dossier, modele, args.tag))


if __name__ == "__main__":
    main()
