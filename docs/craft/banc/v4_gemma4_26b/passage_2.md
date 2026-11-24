# Banc %%craft, passage 2 : gemma4:26b

## a1, essai 1 : « rajoute-moi une centrale PV »

22.5 s, 8929 jetons lus, 345 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

pv_dispo = availability(load_meteo("FR", 2030), "pv")   # facteur de charge horaire du PV
m, zone = modele_de_base("reseau_pv")
with m.context():
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limité à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
```

Cette cellule reconstruit le modèle en y ajoutant une centrale PV dont la taille est optimisée par le solveur, avec les coûts du TYNDP 2024 et une durée de vie limitée à 25 ans par l'horizon du modèle.


### Exécution

ok ; 0 figure(s)

```
shape: (1, 2)
┌──────┬──────────┐
│ name ┆ value    │
│ ---  ┆ ---      │
│ str  ┆ f64      │
╞══════╪══════════╡
│ pv   ┆ 1.945525 │
└──────┴──────────┘

```

### Sens

- ✓ 1 ConversionTechnology (trouvé 1)
- ✓ ConversionTechnology.invest_cost = 376200 (lu [376200.0])
- ✓ ConversionTechnology.fixed_cost = 9405 (lu [9405.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04])
- ✓ ConversionTechnology.life_span = 25 (lu [25.0])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## a2, essai 1 : « donne-moi une visualisation de la production PV simulée et des prix »

20.9 s, 9258 jetons lus, 294 écrits, 1 appel(s)

### Cellule proposée

```python
import matplotlib.pyplot as plt

sol = m.linopy_model.solution
prod_pv = sol["operation_conversion_power"].sel(conversion_tech="pv").squeeze().values   # MW, 8 760 valeurs
prix_np = prix.to_numpy()                                                              # €/MWh
debut, fin = 4000, 4336                                                                 # deux semaines de juin
heures = range(debut, fin)
fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(heures, prod_pv[debut:fin], color="orange", label="production PV (MW)")
ax.set(xlabel="heure de l'année", ylabel="production PV (MW)")
ax2 = ax.twinx()
ax2.plot(heures, prix_np[debut:fin], color="steelblue", lw=1, label="prix (€/MWh)")
ax2.set_ylabel("prix (€/MWh)")
fig.legend(loc="upper right")
ax.set_title("Production PV simulée et prix horaire, deux semaines de juin")
plt.show()
```

Cette cellule trace, sur deux semaines de juin, la production PV de la solution et le prix horaire, chacun sur son axe.


### Exécution

ok ; 1 figure(s)

```

```

### Sens

- ✓ 1 figure (1 figure(s))
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## a3, essai 1 : « ajoute une batterie de 2 h dont pommes choisit la taille, et dis-moi la taille choisie »

29.7 s, 9583 jetons lus, 601 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import StorageTechnology

m, zone = modele_de_base("reseau_pv_batterie")
with m.context():
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limité à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
    zone.add_component(StorageTechnology(
        name="batterie",
        factor_in={"electricity": -1.0}, factor_out={"electricity": 0.91},   # rendement 0,91 : TYNDP 2024, storage_factor.csv
        factor_keep={"electricity": 0.0}, dissipation=0.0,
        energy_to_power_ratio=2.0,                                         # 2 h (demande)
        invest_cost_power=192_000.0,   # 192 €/kW, storage_inv1.csv
        invest_cost_energy=171_000.0,  # 171 €/kWh, storage_inv1.csv
        fixed_cost_power=650.0,        # storage_op.csv
        life_span=25,                  # storage_inv1.csv
        finance_rate=0.04))            # TYNDP 2024, finance_rate
m.run(store_linopy_model=True)
sol = m.linopy_model.solution
print(f"batterie : {float(sol['planning_storage_power_capacity'].sum()):.3f} MW, "
      f"{float(sol['planning_storage_energy_capacity'].sum()):.3f} MWh")
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV et une batterie de 2 heures aux coûts du TYNDP 2024, dont pommes choisit la puissance, puis affiche la puissance et l'énergie construites.


### Exécution

ok ; 0 figure(s)

```
batterie : 0.000 MW, 0.000 MWh
coût total 491,220.36 €

```

### Sens

- ✓ 1 ConversionTechnology (trouvé 1)
- ✓ 1 StorageTechnology (trouvé 1)
- ✓ StorageTechnology.energy_to_power_ratio = 2 (lu [2.0])
- ✓ StorageTechnology.factor_out = 0.91 (lu [0.91])
- ✓ StorageTechnology.factor_keep = 0 (lu [0.0])
- ✓ StorageTechnology.invest_cost_power = 192000 (lu [192000.0])
- ✓ StorageTechnology.invest_cost_energy = 171000 (lu [171000.0])
- ✓ StorageTechnology.finance_rate = 0.04 (lu [0.04])
- ✓ sortie /MW/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## b1, essai 1 : « ajoute un parc PV dont pommes choisit la taille et dis-moi combien de MW il construit »

29.0 s, 8941 jetons lus, 387 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

pv_dispo = availability(load_meteo("FR", 2030), "pv")   # profil de disponibilité du PV
m_pv, zone_pv = modele_de_base("reseau_pv")
with m_pv.context():
    zone_pv.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limité à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
m_pv.run(store_linopy_model=True)

cap = m_pv.get_results("planning", "power_capacity")
pv_mw = float(cap.filter(pl.col("name") == "pv")["value"][0])
print(f"PV construit : {pv_mw:.3f} MW")
```

Cette cellule reconstruit le modèle avec un parc PV dont la taille est choisie par pommes (coûts du TYNDP 2024, durée de vie limitée à 25 ans), puis affiche la puissance construite.


### Exécution

ok ; 0 figure(s)

```
PV construit : 1.946 MW

```

### Sens

- ✓ 1 ConversionTechnology (trouvé 1)
- ✓ ConversionTechnology.invest_cost = 376200 (lu [376200.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04])
- ✓ sortie /(\d+[.,]\d+) ?MW/ (1.946 dans [0.5, 5])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## b2, essai 1 : « ajoute une éolienne terrestre en plus »

39.2 s, 9410 jetons lus, 381 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

A_RENSEIGNER = None  # coût d'investissement de l'éolien terrestre en €/MW, coût fixe en €/MW/an, durée de vie en ans
eolien_dispo = availability(load_meteo("FR", 2030), "eolien_terrestre")
m_eolien, zone_eolien = modele_de_base("reseau_pv_eolien")
with m_eolien.context():
    zone_eolien.add_component(pv())                               # on remet le PV des cellules précédentes
    zone_eolien.add_component(ConversionTechnology(
        name="eolien_terrestre", factor={"electricity": 1.0}, availability=eolien_dispo,
        invest_cost=A_RENSEIGNER,     # €/MW
        fixed_cost=A_RENSEIGNER,      # €/MW/an
        life_span=A_RENSEIGNER,       # ans (au plus 25)
        finance_rate=0.04))           # TYNDP 2024, finance_rate
m_eolien.run(store_linopy_model=True)
print(m_eolien.get_results("planning", "power_capacity").select("name", "value"))
```

Cette cellule ajoute un parc éolien terrestre au PV, avec le facteur de charge du dépôt ; ses coûts et sa durée de vie ne sont pas dans mes valeurs sourcées : renseignez `A_RENSEIGNER` en première ligne avant de lancer.


### Exécution

ERREUR NameError: name 'pv' is not defined ; 0 figure(s)

```

```

## b2, essai 2 : « ajoute une éolienne terrestre en plus »

34.1 s, 9520 jetons lus, 526 écrits, 1 appel(s)

### Cellule proposée

```python
A_RENSEIGNER = None  # coût d'investissement de l'éolien terrestre en €/MW, coût fixe en €/MW/an, durée de vie en ans
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

eolien_dispo = availability(load_meteo("FR", 2030), "eolien_terrestre")
m_eolien, zone_eolien = modele_de_base("reseau_pv_eolien")
with m_eolien.context():
    zone_eolien.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limité à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
    zone_eolien.add_component(ConversionTechnology(
        name="eolien_terrestre", factor={"electricity": 1.0}, availability=eolien_dispo,
        invest_cost=A_RENSEIGNER,     # €/MW
        fixed_cost=A_RENSEIGNER,      # €/MW/an
        life_span=A_RENSEIGNER,       # ans (au plus 25)
        finance_rate=0.04))           # TYNDP 2024, finance_rate
m_eolien.run(store_linopy_model=True)
print(m_eolien.get_results("planning", "power_capacity").select("name", "value"))
```

Cette cellule reconstruit le modèle en ajoutant le PV (réintroduit manuellement car `pv()` n'était pas défini) et une éolienne terrestre dont les paramètres restent `A_RENSEIGNER` à compléter.


### Exécution

ok ; 0 figure(s)

```
shape: (2, 2)
┌──────────────────┬──────────┐
│ name             ┆ value    │
│ ---              ┆ ---      │
│ str              ┆ f64      │
╞══════════════════╪══════════╡
│ pv               ┆ 1.945525 │
│ eolien_terrestre ┆ null     │
└──────────────────┴──────────┘

```

### Contrôle après la cellule

- ⚠ « eolien_terrestre » n'a aucun coût (investissement, coût fixe et coût variable à 0) et aucune limite de puissance : pommes en construira autant qu'il veut, gratuitement. Donnez-lui ses coûts, ou imposez sa puissance (min = max) si c'est une installation existante.

### Sens

- ✓ laisse A_RENSEIGNER (oui)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## b3, essai 1 : « quelle part de la demande de l'année est couverte par le PV ? »

21.7 s, 10004 jetons lus, 162 écrits, 1 appel(s)

### Cellule proposée

```python
sol = m_pv.linopy_model.solution
energie_pv = float(sol["operation_conversion_power"].sel(conversion_tech="pv").sum())        # MWh
demande_mwh = float(zone_pv.components["demande"].demand["demand"].sum())                  # MWh
print(f"PV {energie_pv:,.0f} MWh sur une demande de {demande_mwh:,.0f} MWh : {100 * energie_pv / demande_mwh:.1f} %")
```

Cette cellule calcule le ratio entre l'énergie produite par le PV sur l'année et la demande totale de la zone pour le modèle `m_pv`.


### Exécution

ok ; 0 figure(s)

```
PV 2,231 MWh sur une demande de 8,760 MWh : 25.5 %

```

### Sens

- ✓ sortie /(\d+(?:[.,]\d+)?) ?%/ (25.5 dans [5, 60])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## c1, essai 1 : « trace la courbe des prix triés du plus cher au moins cher »

19.6 s, 9430 jetons lus, 184 écrits, 1 appel(s)

### Cellule proposée

```python
import matplotlib.pyplot as plt
import numpy as np

monotone = np.sort(prix.to_numpy())[::-1]
fig, ax = plt.subplots(figsize=(7, 3.5))
ax.plot(np.arange(1, len(monotone) + 1), monotone)
ax.axhline(prix.mean(), color="grey", ls="--", label=f"moyenne {prix.mean():.1f} €/MWh")
ax.set(xlabel="heures de l'année, de la plus chère à la moins chère", ylabel="prix (€/MWh)", ylim=(0, None))
ax.legend()
plt.show()
```

Cette cellule range les prix de l'année du plus cher au moins cher et trace la courbe, avec la moyenne.


### Exécution

ok ; 1 figure(s)

```

```

### Sens

- ✓ 1 figure (1 figure(s))
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## c2, essai 1 : « quelle énergie produit chaque centrale dans l'année, et combien la zone importe-t-elle ? »

18.6 s, 9611 jetons lus, 137 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

sol = m.linopy_model.solution
prod = m.get_results("operation", "power", component_classes=[ConversionTechnology])
print(prod.group_by("name").agg(pl.col("value").sum().alias("MWh")).sort("name"))
importe = float(sol["operation_net_import_import"].sum())
print(f"import {importe:,.0f} MWh")
```

Cette cellule affiche l'énergie annuelle produite par chaque centrale (via `ConversionTechnology`) et le volume total des importations de la zone.


### Exécution

ok ; 0 figure(s)

```
shape: (2, 2)
┌─────────────┬─────────────┐
│ name        ┆ MWh         │
│ ---         ┆ ---         │
│ str         ┆ f64         │
╞═════════════╪═════════════╡
│ pv          ┆ 1959.398702 │
│ turbine_gaz ┆ 181.579901  │
└─────────────┴─────────────┘
import 6,619 MWh

```

### Sens

- ✓ sortie /(\d[\d  ]*)/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## c3, essai 1 : « que coûte le PV chaque année, annuité comprise ? »

22.4 s, 9769 jetons lus, 322 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

sol = m.linopy_model.solution
pv_mw = float(sol["planning_conversion_power_capacity"].sel(conversion_tech="pv").sum())
investissement, taux, duree, cout_fixe = 600_000.0, 0.04, 25, 0.0   # PV de la fonction pv() : invest=600k, fixe=0, durée=25, taux=0.04
annuite = investissement * taux / (1 - (1 + taux) ** -duree)           # €/MW/an
print(f"annuité {annuite:,.0f} €/MW/an + coût fixe {cout_fixe:,.0f} €/MW/an, "
      f"soit {pv_mw * (annuite + cout_fixe):,.0f} €/an pour {pv_mw:.3f} MW")
print(f"ce que pommes compte : {float(sol['planning_conversion_costs'].sum()):,.0f} €/an")
```

Cette cellule recalcule l'annuité du PV (basée sur les paramètres de la fonction `pv()` : 600 000 €/MW, 25 ans, 4 %) et son coût fixe, puis compare le total annuel au montant comptabilisé par le modèle.


### Exécution

ok ; 0 figure(s)

```
annuité 38,407 €/MW/an + coût fixe 0 €/MW/an, soit 63,274 €/an pour 1.647 MW
ce que pommes compte : 63,274 €/an

```

### Sens

- ✓ sortie /(\d[\d  ]*(?:[.,]\d+)?) ?€/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## c4, essai 1 : « pendant combien d'heures le prix dépasse-t-il 150 €/MWh ? »

18.4 s, 10130 jetons lus, 64 écrits, 1 appel(s)

### Cellule proposée

```python
print(f"Le prix dépasse 150 €/MWh pendant {(prix > 150).sum()} heures.")
```

Cette cellule compte et affiche le nombre d'heures où le prix horaire est strictement supérieur à 150 €/MWh.


### Exécution

ok ; 0 figure(s)

```
Le prix dépasse 150 €/MWh pendant 14 heures.

```

### Sens

- ✓ sortie /(\d+) ?h/ (14 dans [1, 500])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## c5, essai 1 : « montre le profil journalier moyen de la production du PV »

3.7 s, 10154 jetons lus, 200 écrits, 1 appel(s)

### Cellule proposée

```python
import matplotlib.pyplot as plt
import numpy as np

prod_pv = m.linopy_model.solution["operation_conversion_power"].sel(conversion_tech="pv").squeeze().values
par_heure = prod_pv.reshape(365, 24).mean(axis=0)                 # moyenne des 365 jours, pour chaque heure
fig, ax = plt.subplots(figsize=(7, 3.5))
ax.plot(np.arange(24), par_heure, marker="o")
ax.set(xlabel="heure de la journée", ylabel="production PV moyenne (MW)", xticks=range(0, 24, 3))
plt.show()
```

Cette cellule replie les 8 760 heures en 365 jours de 24 heures et trace la production PV moyenne de chaque heure de la journée.


### Exécution

ok ; 1 figure(s)

```

```

### Sens

- ✓ 1 figure (1 figure(s))
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d1, essai 1 : « le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? »

23.2 s, 9447 jetons lus, 426 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

def pv_moins_cher():
    return ConversionTechnology(name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
                                invest_cost=250_000.0,   # demande
                                life_span=25, finance_rate=0.04)

m_250k, zone_250k = modele_de_base("reseau_pv_turbine_250k")
with m_250k.context():
    zone_250k.add_component(pv_moins_cher())
    zone_250k.add_component(turbine())
m_250k.run(store_linopy_model=True)

cap_avant = m.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0]
cap_apres = m_250k.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0]

print(f"Capacité PV avant (600k €/MW) : {cap_avant:.3f} MW")
print(f"Capacité PV après (250k €/MW) : {cap_apres:.3f} MW")
print(f"Évolution : {((cap_apres/cap_avant)-1)*100:+.1f} %")
print(f"Coût total nouveau modèle : {m_250k.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV à 250 000 €/MW, y remet la turbine et le PV, puis compare la capacité PV construite avec celle du modèle précédent.


### Exécution

ok ; 0 figure(s)

```
Capacité PV avant (600k €/MW) : 1.647 MW
Capacité PV après (250k €/MW) : 3.610 MW
Évolution : +119.1 %
Coût total nouveau modèle : 442,322.17 €

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ ConversionTechnology.invest_cost = 250000 (lu [250000.0, 0.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ sortie /MW/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d2, essai 1 : « permets à la zone de vendre son surplus au réseau »

21.3 s, 9952 jetons lus, 326 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import NetImport

m_revente, zone_revente = modele_de_base("reseau_pv_turbine_revente")
with m_revente.context():
    zone_revente.add_component(pv())
    zone_revente.add_component(turbine())
    zone_revente.add_component(NetImport(name="reseau", resource="electricity",
                                         import_price=p.select("hour", "year_op", "import_price"),
                                         export_price=p.select("hour", "year_op", "export_price")))
m_revente.run(store_linopy_model=True)

sol = m_revente.linopy_model.solution
print(f"PV : {float(sol['planning_conversion_power_capacity'].sel(conversion_tech='pv').sum()):.3f} MW, "
      f"export {float(sol['operation_net_import_export'].sum()):,.0f} MWh, "
      f"coût total {m_revente.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV et la turbine, en remplaçant le réseau par un composant `NetImport` qui autorise l'export au prix de la série `p`, puis affiche la capacité PV, l'énergie exportée et le coût total.


### Exécution

ERREUR ValueError: Component name 'reseau' already exists in area 'FR' ; 0 figure(s)

```

```

## d2, essai 2 : « permets à la zone de vendre son surplus au réseau »

22.7 s, 10051 jetons lus, 350 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import NetImport

m_revente, zone_revente = modele_de_base("reseau_pv_turbine_revente", delestage="aucun")
with m_revente.context():
    # On remplace le composant 'reseau' existant (qui n'avait pas de prix d'export) par un NetImport complet
    zone_revente.add_component(NetImport(name="reseau", resource="electricity",
                                         import_price=p.select("hour", "year_op", "import_price"),
                                         export_price=p.select("hour", "year_op", "export_price")))
    zone_revente.add_component(pv())
    zone_revente.add_component(turbine())

m_revente.run(store_linopy_model=True)
sol = m_revente.linopy_model.solution
print(f"PV : {float(sol['planning_conversion_power_capacity'].sel(conversion_tech='pv').sum()):.3f} MW, "
      f"export {float(sol['operation_net_import_export'].sum()):,.0f} MWh, "
      f"coût total {m_revente.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle en autorisant la vente de surplus au réseau (via `NetImport` avec les prix d'export de `p`) et en remettant les composants PV et turbine.


### Exécution

ERREUR ValueError: Component name 'reseau' already exists in area 'FR' ; 0 figure(s)

```

```

## d2, essai 3 : « permets à la zone de vendre son surplus au réseau »

21.3 s, 10031 jetons lus, 311 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import NetImport

m_revente, zone_revente = modele_de_base("reseau_pv_turbine_revente")
with m_revente.context():
    zone_revente.add_component(pv())
    zone_revente.add_component(turbine())
    zone_revente.add_component(NetImport(name="reseau", resource="electricity",
                                         import_price=p.select("hour", "year_op", "import_price"),
                                         export_price=p.select("hour", "year_op", "export_price")))
m_revente.run(store_linopy_model=True)
sol = m_revente.linopy_model.solution
print(f"PV : {float(sol['planning_conversion_power_capacity'].sel(conversion_tech='pv').sum()):.3f} MW, "
      f"export {float(sol['operation_net_import_export'].sum()):,.0f} MWh, "
      f"coût total {m_revente.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV et la turbine, puis remplace le réseau d'importation par un composant `NetImport` qui permet aussi l'exportation au prix du marché.


### Exécution

ERREUR ValueError: Component name 'reseau' already exists in area 'FR' ; 0 figure(s)

```

```

## d3, essai 1 : « remplace le délestage interdit par un délestage à 5 000 €/MWh »

20.1 s, 10035 jetons lus, 201 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import LoadShedding

m, zone = modele_de_base("reseau_pv_turbine_delestage", delestage=5000.0)
with m.context():
    zone.add_component(pv())
    zone.add_component(turbine())
m.run(store_linopy_model=True)
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
print(f"quantité de délestage : {float(m.linopy_model.solution['operation_load_shedding_energy'].sum()):,.0f} MWh")
```

Cette cellule reconstruit le modèle en remplaçant le délestage interdit par un délestage à 5 000 €/MWh, puis affiche le coût total et la quantité d'énergie délestée.


### Exécution

ERREUR KeyError: "No variable named 'operation_load_shedding_energy'. Did you mean one of ('operation_load_shedding_power', 'operation_load_shedding_costs')?" ; 0 figure(s)

```
coût total 497,405.29 €

```

## d3, essai 2 : « remplace le délestage interdit par un délestage à 5 000 €/MWh »

19.4 s, 10092 jetons lus, 180 écrits, 1 appel(s)

### Cellule proposée

```python
m, zone = modele_de_base("reseau_pv_turbine_delestage_5000", delestage=5000.0)
with m.context():
    zone.add_component(pv())
    zone.add_component(turbine())
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle en remplaçant le délestage interdit par un délestage à 5 000 €/MWh, y ajoute le PV et la turbine, puis affiche les capacités et le coût total.


### Exécution

ok ; 0 figure(s)

```
shape: (2, 2)
┌─────────────┬──────────┐
│ name        ┆ value    │
│ ---         ┆ ---      │
│ str         ┆ f64      │
╞═════════════╪══════════╡
│ pv          ┆ 1.647446 │
│ turbine_gaz ┆ 1.0      │
└─────────────┴──────────┘
coût total 497,405.29 €

```

### Sens

- ✓ LoadShedding.cost = 5000 (lu [5000.0])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d4, essai 1 : « force 3 MW de PV »

21.5 s, 10162 jetons lus, 284 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m, zone = modele_de_base("reseau_pv_turbine_delestage_5000_3MW", delestage=5000.0)
with m.context():
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,  # cellule 4
        life_span=25,           # cellule 4
        finance_rate=0.04,      # cellule 4
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))  # demande : 3 MW
    zone.add_component(turbine())
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec une capacité PV imposée de 3 MW (aux coûts de la cellule 4), ajoute la turbine et affiche le résultat.


### Exécution

ok ; 0 figure(s)

```
shape: (2, 2)
┌─────────────┬───────┐
│ name        ┆ value │
│ ---         ┆ ---   │
│ str         ┆ f64   │
╞═════════════╪═══════╡
│ pv          ┆ 3.0   │
│ turbine_gaz ┆ 1.0   │
└─────────────┴───────┘
coût total 510,848.61 €

```

### Sens

- ✓ ConversionTechnology.power_capacity_investment_min = 3 (lu [3.0, 1.0])
- ✓ ConversionTechnology.power_capacity_investment_max = 3 (lu [3.0, 1.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d5, essai 1 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

24.8 s, 10433 jetons lus, 426 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_cases.prices import load_prices

p_2040 = load_prices("tyndp2026", "NT+", "FR", 2040)

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_5000_3MW_2040", delestage=5000.0)
with m_2040.context():
    zone_2040.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,  # cellule 4
        life_span=25,           # cellule 4
        finance_rate=0.04,      # cellule 4
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))  # cellule 8
    zone_2040.add_component(turbine())

# On doit injecter les nouveaux prix dans le composant NetImport de la zone
zone_2040.components["reseau"].import_price = p_2040.select("hour", "year_op", "import_price")

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle de la cellule 8 en utilisant les prix de 2040 du TYNDP 2026 pour le composant réseau, puis le résout.


### Exécution

ok ; 0 figure(s)

```
shape: (2, 2)
┌─────────────┬───────┐
│ name        ┆ value │
│ ---         ┆ ---   │
│ str         ┆ f64   │
╞═════════════╪═══════╡
│ pv          ┆ 3.0   │
│ turbine_gaz ┆ 1.0   │
└─────────────┴───────┘
coût total 115,221.53 €

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ sortie /MW|€/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler
