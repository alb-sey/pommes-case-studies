"""Écrit ``methode_graphique.xlsx`` : la méthode graphique sous Excel, pour la personne du groupe qui ne code pas.

    pip install openpyxl==3.1.5                       # absent de requirements.txt (le .xlsx est versionné) : un venv à part suffit
    python 02_resoudre/methode_graphique_xlsx.py

Lit ``residu_3_annees.csv`` et ``results.json`` (écrits par ``grid.py``). Quatre feuilles : « lisez-moi », « résidu »
(la demande résiduelle horaire des trois années publiées), « monotone » (les 3 × 8 760 heures triées, avec leur nombre
d'heures par an, et deux graphiques) et « lecture » (les hypothèses des deux futurs, modifiables, et la turbine qu'on en
déduit, par formules). La lecture est celle de ``grid.graphique`` : les turbines de la feuille égalent celles de la
table ``methode_graphique`` de ``results.json``.

Si LibreOffice est installé (``soffice``), il recalcule le classeur : le fichier porte alors la valeur de chaque
formule, qu'un lecteur qui ne calcule pas (un aperçu, pandas) voit aussi. Les dates du classeur et de chaque entrée de
l'archive sont fixées à celle de ``results.json`` : une relance sur les mêmes données redonne les mêmes valeurs.
"""

import csv
import io
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Font

ICI = Path(__file__).resolve().parent
lignes = list(csv.DictReader((ICI / "residu_3_annees.csv").open(encoding="utf-8"), delimiter=";"))
R = json.loads((ICI / "results.json").read_text(encoding="utf-8"))
meta, T = R["meta"], R["tables"]
ws_noms = list(dict.fromkeys(r["annee_meteo"] for r in lignes))
gras = Font(bold=True)
DATE = datetime.fromisoformat(meta["date"])  # la date de la grille : celle du classeur et de l'archive
donnees = meta["donnees"]


def nombre(x: str) -> float:
    """Un nombre du CSV, écrit à la française (virgule décimale)."""
    return float(x.replace(",", "."))


def recalculer(path: Path) -> bool:
    """Fait calculer les formules par LibreOffice, sans interface et avec un profil jetable (une fenêtre de
    LibreOffice ouverte ne gêne pas). Renvoie ``False`` sans LibreOffice : Excel calcule à l'ouverture."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        return False
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([soffice, f"-env:UserInstallation=file://{d}/profil", "--headless", "--convert-to", "xlsx",
                        "--outdir", f"{d}/sortie", str(path)], check=True, capture_output=True, timeout=600)
        shutil.copyfile(Path(d) / "sortie" / path.name, path)
    return True


def figer_dates(path: Path, quand: datetime) -> None:
    """Fixe les dates de création et de modification du classeur (``docProps/core.xml``) et l'horodatage de chaque
    entrée de l'archive, que LibreOffice et openpyxl mettent à l'heure de l'écriture ; renumérote dans l'ordre les
    identifiants des axes des graphiques, que LibreOffice tire au hasard. Deux relances donnent alors le même fichier."""
    iso = quand.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    axe = rb'(<c:(?:axId|crossAx) val=")(\d+)(")'
    with zipfile.ZipFile(path) as z:
        entrees = [(i, z.read(i.filename)) for i in z.infolist()]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in entrees:
            if info.filename == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:(created|modified)[^>]*>)[^<]*(</dcterms:)", lambda m: m.group(1) + iso + m.group(3), data)
            if re.fullmatch(r"xl/charts/chart\d+\.xml", info.filename):
                ids = {v: str(i).encode() for i, v in enumerate(dict.fromkeys(m.group(2) for m in re.finditer(axe, data)), 1)}
                data = re.sub(axe, lambda m: m.group(1) + ids[m.group(2)] + m.group(3), data)
            zi = zipfile.ZipInfo(info.filename, date_time=quand.timetuple()[:6])
            zi.compress_type, zi.external_attr = zipfile.ZIP_DEFLATED, info.external_attr
            z.writestr(zi, data)
    path.write_bytes(buf.getvalue())


wb = Workbook()
wb.properties.creator = "pommes-case-studies, cas 2"
wb.properties.created = wb.properties.modified = DATE
lis = wb.active
lis.title = "lisez-moi"
for i, t in enumerate([
    "Cas 2 — la méthode graphique, sans programme linéaire. Un cas d'école, pas une prévision.",
    "",
    "La question : quelle puissance de turbine de pointe ajouter au parc français de 2035 ? On y répond ici à la main, sur",
    "la monotone de la demande résiduelle, et l'on compare la réponse à celle du programme linéaire (results.json).",
    "",
    "Feuille « résidu » : la demande résiduelle de la France de 2035 (MW), heure par heure, pour les trois années météo",
    "publiées par le TYNDP 2026 (WS032, WS037, WS059). C'est la demande moins ce qui produit de toute façon : fil de l'eau",
    "et autres productions, éolien et solaire, nucléaire disponible, centrales thermiques existantes (cycles combinés,",
    "turbines au gaz, fioul). On n'a pas encore retiré les lacs, les stations de pompage (STEP) ni les effacements.",
    "",
    "Feuille « monotone » : les 3 × 8 760 heures classées de la plus forte à la plus faible. Chaque heure compte pour un",
    "tiers d'heure par an, puisqu'il y a trois années. Le second graphique montre les 300 premières heures (100 h par an).",
    "",
    "Feuille « lecture » : un MW de turbine se paie s'il évite au moins F / (V − c) heures de coupure par an, où F est son",
    "coût annuel, V le coût d'une coupure et c son coût variable. On lit la monotone à ce rang : c'est la puissance qui",
    "manque pendant ce nombre d'heures par an. On retire ensuite ce que les lacs, les STEP et les effacements peuvent",
    "fournir à la pointe, soit à leur puissance, soit pas du tout : les deux lectures encadrent turbine + batteries,",
    "la puissance que le programme linéaire ajoute en tout.",
    "Les cellules des hypothèses (colonnes B et C, lignes 2 à 7) se modifient : changez V, ou les flexibilités comptées.",
    "",
    "Pourquoi l'encadrement est si large : les lacs et les stockages ont une énergie limitée, ils ne tiennent pas leur",
    "puissance pendant toute une vague de froid. Seul le programme linéaire le voit ; il choisit aussi des batteries,",
    "que la méthode graphique ignore. Comparez donc les deux lectures à turbine + batteries (ligne 20), pas à la turbine",
    "seule (ligne 17) : au futur B, la turbine du programme linéaire passe sous la lecture la plus optimiste.",
    "",
    "Données et licences. La demande et le parc viennent du TYNDP 2026 : " + donnees["fr_horaire"]["attribution"] + ".",
    "Les facteurs de charge viennent du PECD 2026 : " + donnees["pecd2026"]["attribution"],
    "La feuille « résidu » (comme residu_3_annees.csv) contient des données modifiées : la demande résiduelle est calculée",
    "à partir de ces deux sources par le cas 2. En cas de réutilisation, citer ces deux attributions.",
], 1):
    lis.cell(row=i, column=1, value=t)
lis["A1"].font = gras
lis.column_dimensions["A"].width = 120

res = wb.create_sheet("résidu")
res.append(["heure"] + [f"{w} (MW)" for w in ws_noms])
par_ws = {w: [nombre(r["residu_mw"]) for r in lignes if r["annee_meteo"] == w] for w in ws_noms}
for h in range(len(par_ws[ws_noms[0]])):
    res.append([h] + [par_ws[w][h] for w in ws_noms])

mon = wb.create_sheet("monotone")
mon.append(["rang", "heures par an (rang / 3)", "résidu (MW)"])
tri = sorted((v for w in ws_noms for v in par_ws[w]), reverse=True)
for i, v in enumerate(tri, 1):
    mon.append([i, round(i / 3, 3), v])
for titre, n, ancre in (("Monotone de la demande résiduelle, trois années (MW)", len(tri), "E2"),
                        ("Les 300 premières heures (100 h par an)", 300, "E28")):
    ch = LineChart()
    ch.title, ch.y_axis.title, ch.x_axis.title = titre, "MW", "rang (3 rangs = 1 heure par an)"
    ch.add_data(Reference(mon, min_col=3, min_row=1, max_row=n + 1), titles_from_data=True)
    ch.width, ch.height, ch.legend = 24, 12, None
    mon.add_chart(ch, ancre)

lec = wb.create_sheet("lecture")
fl = T["methode_graphique"][0]["flexibilites_mw"]
mono = {r["futur"]: r for r in T["coeur"] if r["methode"] == "monolithe"}
F, c = round(meta["cout_turbine_eur_mw_an"], 1), round(meta["cout_variable_turbine"], 2)
for ligne in (
    ["hypothèse", "futur A", "futur B", "unité"],
    ["coût annuel d'un MW de turbine (F)", F, F, "€/MW/an"],
    ["coût variable de la turbine (c)", c, c, "€/MWh"],
    ["coût d'une coupure (V)", meta["futurs"]["A"], meta["futurs"]["B"], "€/MWh"],
    ["lacs comptés à la pointe", fl["lacs"], fl["lacs"], "MW"],
    ["STEP comptées à la pointe", fl["step"], fl["step"], "MW"],
    ["effacements comptés à la pointe", fl["effacements"], fl["effacements"], "MW"],
    [],
    ["résultat", "futur A", "futur B", ""],
    ["seuil : heures par an au-delà desquelles un MW de turbine se paie", "=B2/(B4-B3)", "=C2/(C4-C3)", "h/an"],
    ["rang dans la monotone (trois années)", "=MAX(1,ROUND(B10*3,0))", "=MAX(1,ROUND(C10*3,0))", ""],
    ["résidu à ce rang", "=INDEX(monotone!C:C,B11+1)", "=INDEX(monotone!C:C,C11+1)", "MW"],
    ["turbine si lacs, STEP et effacements comptent à leur puissance", "=MAX(0,B12-B5-B6-B7)/1000",
     "=MAX(0,C12-C5-C6-C7)/1000", "GW"],
    ["turbine si seuls les effacements comptent", "=MAX(0,B12-B7)/1000", "=MAX(0,C12-C7)/1000", "GW"],
    [],
    ["à comparer : le programme linéaire (monolithe, trois années, results.json)", "futur A", "futur B", ""],
    ["turbine", round(mono["A"]["turbine_gw"], 2), round(mono["B"]["turbine_gw"], 2), "GW"],
    ["batteries, puissance", round(mono["A"]["batteries_gw"], 2), round(mono["B"]["batteries_gw"], 2), "GW"],
    ["batteries, énergie", round(mono["A"]["batteries_gwh"], 2), round(mono["B"]["batteries_gwh"], 2), "GWh"],
    ["turbine + batteries, puissance : ce que les deux lectures encadrent", "=B17+B18", "=C17+C18", "GW"],
):
    lec.append(ligne)
for cel in ("A1", "A9", "A16"):
    lec[cel].font = gras
lec.column_dimensions["A"].width = 72
for col in "BC":
    lec.column_dimensions[col].width = 14
sortie = ICI / "methode_graphique.xlsx"
wb.save(sortie)
recalcule = recalculer(sortie)
figer_dates(sortie, DATE)
print("methode_graphique.xlsx écrit" + (", recalculé par LibreOffice" if recalcule else " (sans LibreOffice : formules non calculées)"))
