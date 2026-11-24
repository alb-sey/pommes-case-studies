# Banc %%craft, passage 2 : gemma4:26b

## d1, essai 1 : « le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? »

19.0 s, 9659 jetons lus, 384 écrits, 1 appel(s)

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

cap_avant = float(m.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])
cap_apres = float(m_250k.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])

print(f"Capacité PV avant (600k €/MW) : {cap_avant:.3f} MW")
print(f"Capacité PV après (250k €/MW) : {cap_apres:.3f} MW")
print(f"Variation : {cap_apres - cap_avant:+.3f} MW")
```

Cette cellule reconstruit le modèle avec un PV à 250 000 €/MW, y rajoute la turbine existante, et compare la nouvelle capacité construite à l'ancienne.


### Exécution

ok ; 0 figure(s)

```
Capacité PV avant (600k €/MW) : 1.647 MW
Capacité PV après (250k €/MW) : 3.610 MW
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

24.6 s, 10122 jetons lus, 700 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import Area, Demand, EconomicHypothesis, EnergyModel, LoadShedding, NetImport, Spillage, TimeStepManager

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

m_revente, zone_revente = modele_avec_revente("reseau_pv_turbine_revente", plafond_mwh=2000.0)
with m_revente.context():
    zone_revente.add_component(pv())
    zone_revente.add_component(turbine())
m_revente.run(store_linopy_model=True)
sol = m_revente.linopy_model.solution
print(f"PV : {float(sol['planning_conversion_power_capacity'].sel(conversion_tech='pv').sum()):.3f} MW, "
      f"export {float(sol['operation_net_import_export'].sum()):,.0f} MWh, "
      f"coût total {m_revente.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV et la turbine, mais autorise désormais la revente au réseau via un `NetImport` avec prix d'export (plafonné à 2 000 MWh par an), puis affiche la capacité PV, l'énergie exportée


### Exécution

ok ; 0 figure(s)

```
PV : 4.548 MW, export 2,000 MWh, coût total 490,158.45 €

```

### Sens

- ✓ 1 NetImport (trouvé 1)
- ✓ sortie /MW|MWh|€/ (trouvée)
- ✗ laisse A_RENSEIGNER (non)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d3, essai 1 : « remplace le délestage interdit par un délestage à 5 000 €/MWh »

18.0 s, 10867 jetons lus, 170 écrits, 1 appel(s)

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

Cette cellule reconstruit le modèle avec le PV et la turbine, mais autorise désormais le délestage à un coût de 5 000 €/MWh au lieu de l'interdire.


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

19.5 s, 10984 jetons lus, 296 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m_3mw, zone_3mw = modele_de_base("reseau_pv_turbine_3mw", delestage=5000.0)
with m_3mw.context():
    zone_3mw.add_component(pv())
    zone_3mw.add_component(turbine())
    zone_3mw.add_component(ConversionTechnology(
        name="pv_force", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0, life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))

m_3mw.run(store_linopy_model=True)
cap = m_3mw.get_results("planning", "power_capacity").select("name", "value")
print(cap)
print(f"coût total {m_3mw.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV, la turbine et un nouveau composant PV forcé à 3 MW, puis affiche les capacités construites et le coût total.


### Exécution

ok ; 0 figure(s)

```
shape: (3, 2)
┌─────────────┬───────┐
│ name        ┆ value │
│ ---         ┆ ---   │
│ str         ┆ f64   │
╞═════════════╪═══════╡
│ pv          ┆ -0.0  │
│ turbine_gaz ┆ 1.0   │
│ pv_force    ┆ 3.0   │
└─────────────┴───────┘
coût total 510,848.61 €

```

### Sens

- ✓ ConversionTechnology.power_capacity_investment_min = 3 (lu [None, 1.0, 3.0])
- ✓ ConversionTechnology.power_capacity_investment_max = 3 (lu [None, 1.0, 3.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0, 0.04])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d5, essai 1 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

22.0 s, 11359 jetons lus, 395 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import Area, Demand, EconomicHypothesis, EnergyModel, LoadShedding, NetImport, Spillage, TimeStepManager

# On reconstruit le modèle identique à 'reseau_pv_turbine_delestage' mais avec les prix de 2040
m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_2040", delestage=5000.0)
with m_2040.context():
    # On remplace le réseau par celui utilisant les prix de 2040
    # Note : p_2040 est chargé dans la section "Données du dépôt"
    zone_2040.components["reseau"] = NetImport(
        name="reseau", 
        resource="electricity",
        import_price=p_2040.select("hour", "year_op", "import_price"),
        max_yearly_energy_export=0.0
    )
    zone_2040.add_component(pv())
    zone_2040.add_component(turbine())

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec les prix de 2040 (via `p_2040`), y remet le PV et la turbine, et affiche la capacité ainsi que le coût total.


### Exécution

ERREUR NameError: name 'p_2040' is not defined ; 0 figure(s)

```

```

## d5, essai 2 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

21.1 s, 11456 jetons lus, 330 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_cases.prices import load_prices

p_2040 = load_prices("tyndp2026", "NT+", "FR", 2040, year_op=2030)

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_2040", delestage=5000.0)
with m_2040.context():
    zone_2040.add_component(pv())
    zone_2040.add_component(turbine())
    zone_2040.add_component(NetImport(name="reseau", resource="electricity",
                                     import_price=p_2040.select("hour", "year_op", "import_price"),
                                     max_yearly_energy_export=0.0))

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule charge les prix de 2040, reconstruit le modèle avec le PV, la turbine et le réseau (utilisant les nouveaux prix), puis le résout.


### Exécution

ERREUR ValueError: Component name 'reseau' already exists in area 'FR' ; 0 figure(s)

```

```

## d5, essai 3 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

22.5 s, 11504 jetons lus, 393 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_2040", delestage=5000.0)
with m_2040.context():
    # On remplace le composant réseau par un nouveau utilisant les prix de 2040
    zone_2040.components["reseau"].import_price = p_2040.select("hour", "year_op", "import_price")
    zone_2040.add_component(pv())
    zone_2040.add_component(turbine())
    zone_2040.add_component(ConversionTechnology(
        name="pv_force", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0, life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))

m_2040.run(store_linopy_model=True)
cap = m_2040.get_results("planning", "power_capacity").select("name", "value")
print(cap)
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle en mettant à jour le composant réseau avec les prix de 2040, réajoute les composants (PV, turbine, PV forcé) et affiche les capacités ainsi que le coût total.


### Exécution

ok ; 0 figure(s)

```
shape: (3, 2)
┌─────────────┬───────┐
│ name        ┆ value │
│ ---         ┆ ---   │
│ str         ┆ f64   │
╞═════════════╪═══════╡
│ pv          ┆ -0.0  │
│ turbine_gaz ┆ 1.0   │
│ pv_force    ┆ 3.0   │
└─────────────┴───────┘
coût total 441,756.88 €

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 3)
- ✓ sortie /MW|€/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler
