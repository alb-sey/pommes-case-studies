# Banc %%craft, passage 3 : gemma4:26b

## d1, essai 1 : « le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? »

18.6 s, 9643 jetons lus, 411 écrits, 1 appel(s)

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

cap_avant = float(m.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])
cap_apres = float(m_250k.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])

print(f"PV avant (600k €/MW) : {cap_avant:.3f} MW")
print(f"PV après (250k €/MW) : {cap_apres:.3f} MW")
print(f"Évolution : {cap_apres - cap_avant:+.3f} MW ({100 * (cap_apres - cap_avant) / cap_avant:+.1f} %)")
```

Cette cellule reconstruit le modèle avec un PV à 250 000 €/MW, y remet le PV et la turbine existante, puis compare la capacité PV construite avec le modèle précédent.


### Exécution

ok ; 0 figure(s)

```
PV avant (600k €/MW) : 1.647 MW
PV après (250k €/MW) : 3.610 MW
Évolution : +1.963 MW (+119.1 %)

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ ConversionTechnology.invest_cost = 250000 (lu [250000.0, 0.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ sortie /MW/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d2, essai 1 : « permets à la zone de vendre son surplus au réseau »

36.6 s, 10866 jetons lus, 700 écrits, 2 appel(s)

### Cellule proposée

```python
None
```

```python
from pommes_craft import NetImport
def modele_avec_revente(nom):
    """Recrée le modèle de base mais avec la possibilité d'exporter au prix du marché."""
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
                                     max_yearly_energy_export=0.0))
    return m, zone
m_revente, zone_revente = modele_avec_revente("reseau_pv_turbine_revente")
with m_revente.context():
    zone_revente.add_component(pv())
    zone_revente.add_component(turbine())
    # On remplace le réseau pour autoriser la revente (sans plafond imposé par l'élève)
    zone_revente.components["reseau"] = NetImport(name="reseau", resource="electricity",
                                                  import_price=p.select("hour", "year_op", "import_price"),
                                                  export_price=p.select("hour", "year_op", "export_price"),
                                                  max_yearly_energy_export=A_RENSEIGNER)
m_revente.run(store_linopy_model=True)
sol = m_revente.linopy_model.solution
print(f"PV : {float(sol['planning_conversion_power_capacity'].sel(conversion_tech='pv').sum()):.3f} MW, "
      f"export {float(sol['operation_net_import_export'].sum()):,.0f} MWh, "
      f"coût total {m_revente.linopy_model.objective.value:,.2f} €")

- ⚠ Pas de bloc de code dans la réponse : reformulez la demande.
## d3, essai 1 : « remplace le délestage interdit par un délestage à 5 000 €/MWh »

3.5 s, 10142 jetons lus, 152 écrits, 1 appel(s)

### Cellule proposée

```python
m, zone = modele_de_base("reseau_pv_turbine_delestage_5000", delestage=5000.0)
with m.context():
    zone.add_component(pv())
    zone.add_component(turbine())
m.run(store_linopy_model=True)
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec un délestage autorisé à 5 000 €/MWh, y réinstalle le PV et la turbine, puis affiche le coût total de la solution.


### Exécution

ok ; 0 figure(s)

```
coût total 497,405.29 €

```

### Sens

- ✓ LoadShedding.cost = 5000 (lu [5000.0])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d4, essai 1 : « force 3 MW de PV »

22.5 s, 10246 jetons lus, 300 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m, zone = modele_de_base("reseau_pv_turbine_delestage_5000", delestage=5000.0)
with m.context():
    zone.add_component(pv())
    zone.add_component(turbine())
    # On force la capacité du PV à 3 MW
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # provenant de pv() dans la cellule 4
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))
m.run(store_linopy_model=True)
print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le délestage à 5000 €/MWh en forçant la capacité du PV à 3 MW, puis affiche la capacité finale et le coût total.


### Exécution

ERREUR ValueError: Component name 'pv' already exists in area 'FR' ; 0 figure(s)

```

```

## d4, essai 2 : « force 3 MW de PV »

24.7 s, 10272 jetons lus, 319 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m, zone = modele_de_base("reseau_pv_turbine_delestage_5000", delestage=5000.0)
with m.context():
    zone.add_component(pv())
    zone.add_component(turbine())
    # On remplace la définition du PV par une version à capacité imposée
    zone.components["pv"] = ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # cellule 4
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0)

m.run(store_linopy_model=True)
cap = m.get_results("planning", "power_capacity").select("name", "value")
print(cap)
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le délestage à 5 000 €/MWh, remplace le composant PV par une version imposée à 3 MW (en utilisant les coûts de la cellule 4), puis affiche la capacité et le coût total.


### Exécution

ok ; 0 figure(s)

```
shape: (3, 2)
┌─────────────┬───────┐
│ name        ┆ value │
│ ---         ┆ ---   │
│ str         ┆ f64   │
╞═════════════╪═══════╡
│ pv          ┆ 3.0   │
│ turbine_gaz ┆ 1.0   │
│ pv          ┆ 3.0   │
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

27.7 s, 10543 jetons lus, 368 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import Area, Demand, EconomicHypothesis, EnergyModel, LoadShedding, NetImport, Spillage, TimeStepManager, ConversionTechnology

p_2040 = load_prices("tyndp2026", "NT+", "FR", 2040, year_op=2030)

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_5000_2040", delestage=5000.0)
with m_2040.context():
    zone_2040.add_component(pv())
    zone_2040.add_component(turbine())
    # On remplace le réseau par celui utilisant les prix de 2040
    zone_2040.components["reseau"] = NetImport(name="reseau", resource="electricity",
                                               import_price=p_2040.select("hour", "year_op", "import_price"),
                                               max_yearly_energy_export=0.0)

m_2040.run(store_linopy_model=True)
print(f"coût total avec prix 2040 {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec les prix d'importation de 2040 (extraits de `p_2040`), y remet le PV et la turbine, et affiche le nouveau coût total.


### Exécution

ok ; 0 figure(s)

```
coût total avec prix 2040 407,776.22 €

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ sortie /MW|€/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler
