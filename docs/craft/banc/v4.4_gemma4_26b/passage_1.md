# Banc %%craft, passage 1 : gemma4:26b

## d1, essai 1 : « le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? »

17.6 s, 9670 jetons lus, 358 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

def pv_moins_cher():
    return ConversionTechnology(name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
                                invest_cost=250_000.0,   # demande
                                life_span=25, finance_rate=0.04)

m_250k, zone_250k = modele_de_base("reseau_pv_250k")
with m_250k.context():
    zone_250k.add_component(pv_moins_cher())
    zone_250k.add_component(turbine())
m_250k.run(store_linopy_model=True)

avant = float(m.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])
apres = float(m_250k.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])

print(f"PV : {avant:.3f} MW avant, {apres:.3f} MW à 250 000 €/MW")
print(f"Variation : {apres - avant:+.3f} MW")
```

Cette cellule reconstruit le modèle avec un PV à 250 000 €/MW, y réinstalle la turbine de 1 MW, et compare la capacité PV construite par rapport au modèle précédent.


### Exécution

ok ; 0 figure(s)

```
PV : 1.647 MW avant, 3.610 MW à 250 000 €/MW
Variation : +1.963 MW

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ ConversionTechnology.invest_cost = 250000 (lu [250000.0, 0.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ sortie /MW/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d2, essai 1 : « permets à la zone de vendre son surplus au réseau »

21.1 s, 10098 jetons lus, 675 écrits, 1 appel(s)

### Cellule proposée

```python
A_RENSEIGNER = None  # valeur à renseigner avant de lancer
from pommes_craft import NetImport

def modele_avec_revente(nom, plafond_mwh):
    """Comme modele_de_base, mais le réseau rachète au prix d'export de la série p, dans un plafond annuel."""
    m = EnergyModel(name=nom, hours=list(range(8760)), year_ops=[2030], year_invs=[2030], year_decs=[2055],
                    modes=[], resources=["electricity"], solver_name="highs", solver_options={"output_flag": False})
    with m.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=2030, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=8760.0)
        zone = Area("FR")
        zone.add_component(Demand(name="demande", resource="electricity",
                                  demand=pl.DataFrame({"hour": range(8760), "year_op": 2030, "demand": 1.0})))
        zone.add_component(LoadShedding(name="delestage", resource="electricity", max_capacity=0.0))
        zone.add_component(Spillage(name="ecretement", resource="electricity", max_capacity=0.0))
        zone.add_component(NetImport(name="reseau", resource="electricity",
                                     import_price=p.select("hour", "year_op", "import_price"),
                                     export_price=p.select("hour", "year_op", "export_price"),
                                     max_yearly_energy_export=plafond_mwh))
    return m, zone

m_revente, zone_revente = modele_avec_revente("reseau_pv_turbine_revente", plafond_mwh=A_RENSEIGNER)
with m_revente.context():
    zone_revente.add_component(pv())
    zone_revente.add_component(turbine())
m_revente.run(store_linopy_model=True)
sol = m_revente.linopy_model.solution
print(f"PV : {float(sol['planning_conversion_power_capacity'].sel(conversion_tech='pv').sum()):.3f} MW, "
      f"export {float(sol['operation_net_import_export'].sum()):,.0f} MWh, "
      f"coût total {m_revente.linopy_model.objective.value:,.2f} €")
```

Cette cellule crée un nouveau modèle où le réseau rachète le surplus au prix d'export de la série `p` dans la limite du plafond `A_RENSEIGNER` (MWh/an), y remet le PV et la turbine, puis affiche les résultats.

- ⚠ La cellule attend une valeur que personne n'a donnée (A_RENSEIGNER) : renseignez-la avant de lancer, sinon elle échouera.

### Exécution

ERREUR AttributeError: Variables has no attribute `solution` or the attribute is not accessible / raises an error. ; 0 figure(s)

```

```

### Sens

- ✓ laisse A_RENSEIGNER (oui)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d3, essai 1 : « remplace le délestage interdit par un délestage à 5 000 €/MWh »

14.9 s, 10202 jetons lus, 165 écrits, 1 appel(s)

### Cellule proposée

```python
m, zone = modele_de_base("reseau_pv_turbine_delestage", delestage=5000.0)
with m.context():
    zone.add_component(pv())
    zone.add_component(turbine())
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV et la turbine, mais remplace le délestage interdit par un délestage autorisé à 5 000 €/MWh.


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

16.5 s, 10319 jetons lus, 251 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m, zone = modele_de_base("reseau_pv_turbine_delestage_force_3mw", delestage=5000.0)
with m.context():
    zone.add_component(pv())                               # on remet le PV des cellules précédentes
    zone.add_component(turbine())                          # on remet la turbine des cellules précédentes
    zone.components["pv"].power_capacity_investment_min = 3.0  # on impose la puissance minimale
    zone.components["pv"].power_capacity_investment_max = 3.0  # on impose la puissance maximale
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le délestage, y réinstalle le PV et la turbine, puis force la capacité du PV à exactement 3 MW avant de résoudre.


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

- ✓ ConversionTechnology.power_capacity_investment_min = 3 (lu [3.0, 1.0])
- ✓ ConversionTechnology.power_capacity_investment_max = 3 (lu [3.0, 1.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d5, essai 1 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

18.6 s, 10556 jetons lus, 417 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import Area, Demand, EconomicHypothesis, EnergyModel, LoadShedding, NetImport, Spillage, TimeStepManager, ConversionTechnology

# On recharge les prix pour 2040
p_2040 = load_prices("tyndp2026", "NT+", "FR", 2040, year_op=2030)

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_force_3mw_2040", delestage=5000.0)
with m_2040.context():
    zone_2040.add_component(pv())
    zone_2040.add_component(turbine())
    zone_2040.components["pv"].power_capacity_investment_min = 3.0
    zone_2040.components["pv"].power_capacity_investment_max = 3.0
    # On remplace le réseau par celui utilisant les prix de 2040
    zone_2040.components["reseau"].import_price = p_2040.select("hour", "year_op", "import_price")

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec un PV imposé à 3 MW et une turbine, mais en utilisant les prix d'importation de 2040 (TYNDP 2026).


### Exécution

ok ; 0 figure(s)

```
shape: (2, 2)
┌─────────────┬───────┐
│ name        ┆ value │
│ ---         ┆ ---   │
│ str         ┆ f64   │
╞═════════════╪═══════╡
│ pv          ┆ -0.0  │
│ turbine_gaz ┆ 1.0   │
└─────────────┴───────┘
coût total 407,776.22 €

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ sortie /MW|€/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler
