"""Cas X — ``page.html`` : autonome, données embarquées, FR/EN (``?lang=en``).  ``python _gabarit/build_page.py``"""

from __future__ import annotations

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

if __name__ == "__main__":
    res = read_results(M.ICI / "results.json")
    data = {"meta": {**res["meta"], **meta(M.ICI)}, "perimetre": M.H.perimetre, "hyp": M.H.table(), "tables": res["tables"]}
    size = render_page(M.ICI / "page_modele.html", data, M.ICI / "page.html")
    print(f"page.html : {size / 1e3:.0f} ko")
