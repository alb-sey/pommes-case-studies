"""Variante d'été du cas C — à parcourir cellule par cellule dans Spyder (Ctrl+Entrée) ou VS Code.

Lancer Spyder depuis la racine du dépôt, venv activé, ou exécuter d'abord la première cellule : elle place le dossier
de la variante en tête du chemin. Chaque cellule se lit seule ; la dernière résout (≈ 15 s, ≈ 1,5 Go).
"""

# %% Chemins et modèle
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd() / "C_thermosensibilite" / "ete"
sys.path.insert(0, str(ICI))
import logging

import matplotlib.pyplot as plt
import numpy as np

import model as M

logging.disable(logging.WARNING)
print(M.H.value("ws_construit"), "réchauffé à", round(M.SEUIL_2026, 2), "°C de juin à août")

# %% Un été comme 2026 est-il dans les 30 années météo ?
for f in M.frequence():
    print(f"fenêtre {f['fenetre']} : moyenne {f['moyenne']:.2f} °C, max {f['max']:.2f}, "
          f"≥ 2003 : {f['n_2003']}/30 {f['ws_2003']}, ≥ 2026 : {f['n_2026']}/30")

# %% La courbe de bridage du nucléaire, et le proxy de la température des fleuves
c = M.Courbe.du_cas()
tp = np.linspace(18, 29, 200)
plt.figure(figsize=(5, 3))
plt.plot(tp, c.u_max * np.clip((tp - c.t0) / (c.t1 - c.t0), 0, 1) * 100)
plt.xlabel("proxy de la température des fleuves (°C)")
plt.ylabel("capacité disponible perdue (%)")
plt.title(f"t0 = {c.t0} °C, t1 = {c.t1} °C, u_max = {c.u_max:.0%}")
plt.tight_layout()

t = M.temperature(M.CONSTRUIT)
cap = M.S.parc(M.ANNEE)["capacite_nucleaire"] / 1e3
x = np.arange(M.N) / 24
plt.figure(figsize=(8, 3))
plt.plot(x, t, lw=0.5, label="air (pondérée population)")
plt.plot(x, M.proxy_fleuve(t), lw=1.5, label="proxy fleuve (lissée 7 j)")
plt.xlim(120, 270)
plt.legend()
plt.tight_layout()

plt.figure(figsize=(8, 3))
plt.plot(x, cap * M.S.communs(M.ANNEE)["nucleaire_dispo"], "--", label="disponible, sans bridage")
plt.plot(x, cap * M.bridage(t), label="disponible, bridé")
plt.xlim(120, 270)
plt.ylabel("GW")
plt.legend()
plt.tight_layout()
print("nucléaire perdu (TWh, GW au plus) :", [round(v, 1) for v in M.perte_nucleaire(t)])

# %% À essayer : une autre courbe (seuil plus bas, bridage plus fort)
autre = M.Courbe(t0=c.t0 - 1, t1=c.t1, u_max=0.35, tau=c.tau)
print("t0 − 1 °C, u_max 35 % :", [round(v, 1) for v in M.perte_nucleaire(t, autre)])

# %% Un dispatch : l'été construit, référence contre le pire scénario (clim × 2, sécheresse), voisins moyens
b, info, ext = M.resoudre_ete([(M.CONSTRUIT, "reference"), (M.CONSTRUIT, "pire")], "moyens",
                              extraits=((M.CONSTRUIT, "pire"),))
print(b[["scenario", "cout_systeme_meur", "nucleaire_ete_twh", "export_ete_twh", "import_ete_twh", "gaz_ete_twh",
         "defaillance_gwh", "prix_jours_chauds"]].round(1).to_string(index=False))
print(info)
# Pour la France isolée : M.resoudre_ete([...], "isolee") ; pour des batteries : invest="batteries_10".
