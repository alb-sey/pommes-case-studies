# Banc %%craft, passage 1 : claude-haiku-5-5

## a1, essai 1 : « rajoute-moi une centrale PV »

4.2 s, 12481 jetons lus, 773 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

pv_dispo = availability(load_meteo("FR", 2030), "pv")   # facteur de charge horaire du PV, même météo que les prix
m, zone = modele_de_base("reseau_pv")
with m.context():
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limitée à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec une centrale PV dont pommes choisit la taille (coûts du TYNDP 2024, durée de vie ramenée à 25 ans par l'horizon du modèle), la résout, puis affiche la capacité construite et le coût total.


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
coût total 491,220.36 €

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

2.6 s, 12930 jetons lus, 628 écrits, 1 appel(s)

### Cellule proposée

```python
import matplotlib.pyplot as plt

sol = m.linopy_model.solution
prod_pv = sol["operation_conversion_power"].sel(conversion_tech="pv").squeeze().values   # MW, 8 760 valeurs
prix_np = prix.to_numpy()                                                              # €/MWh
debut, fin = 4000, 4336                                                                # deux semaines de juin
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

Cette cellule trace, sur deux semaines de juin, la production PV du modèle résolu et le prix horaire, chacun sur son propre axe ; rien n'est à renseigner.


### Exécution

ok ; 1 figure(s)

```

```

### Sens

- ✓ 1 figure (1 figure(s))
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## a3, essai 1 : « ajoute une batterie de 2 h dont pommes choisit la taille, et dis-moi la taille choisie »

6.9 s, 13876 jetons lus, 761 écrits, 2 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology, StorageTechnology

m, zone = modele_de_base("reseau_pv_batterie")
with m.context():
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limitée à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
    zone.add_component(StorageTechnology(
        name="batterie",
        factor_in={"electricity": -1.0}, factor_out={"electricity": 0.91},   # rendement 0,91 : TYNDP 2024, storage_factor.csv
        factor_keep={"electricity": 0.0}, dissipation=0.0,
        energy_to_power_ratio=2.0,     # 2 h (demande)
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
