# Banc %%craft, passage 2 : gemma4:26b

## b1, essai 1 : « ajoute un parc PV dont pommes choisit la taille et dis-moi combien de MW il construit »

17.8 s, 9164 jetons lus, 402 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

pv_dispo = availability(load_meteo("FR", 2030), "pv")   # facteur de charge horaire du PV
m_pv, zone_pv = modele_de_base("reseau_pv")
with m_pv.context():
    zone_pv.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=376_200.0,   # TYNDP 2024 via pommes-tyndp, conversion_inv1.csv, solar_pv, 2030
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25,            # source 40 ans, limité à 25 ans par l'horizon du modèle (2055 − 2030)
        finance_rate=0.04))      # TYNDP 2024, finance_rate
m_pv.run(store_linopy_model=True)
cap = m_pv.get_results("planning", "power_capacity").select("name", "value")
pv_mw = float(cap.filter(pl.col("name") == "pv")["value"][0])
print(f"PV construit : {pv_mw:.3f} MW")
```

Cette cellule reconstruit le modèle en y ajoutant un parc PV dont la taille est optimisée par pommes (coûts TYNDP 2024, durée de vie limitée à 25 ans par l'horizon), puis affiche la capacité construite.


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

18.8 s, 9628 jetons lus, 390 écrits, 1 appel(s)

### Cellule proposée

```python
A_RENSEIGNER = None  # coût d'investissement de l'éolien terrestre en €/MW, coût fixe en €/MW/an, durée de vie en ans
from pommes_craft import ConversionTechnology
from pommes_cases.meteo import availability, load_meteo

eolien_dispo = availability(load_meteo("FR", 2030), "eolien_terrestre")
m_pv_eol, zone_pv_eol = modele_de_base("reseau_pv_eolien")
with m_pv_eol.context():
    zone_pv_eol.add_component(pv())                               # on remet le PV des cellules précédentes
    zone_pv_eol.add_component(ConversionTechnology(
        name="eolien_terrestre", factor={"electricity": 1.0}, availability=eolien_dispo,
        invest_cost=A_RENSEIGNER,     # €/MW
        fixed_cost=A_RENSEIGNER,      # €/MW/an
        life_span=A_RENSEIGNER,       # ans (au plus 25)
        finance_rate=0.04))           # TYNDP 2024, finance_rate
m_pv_eol.run(store_linopy_model=True)
print(m_pv_eol.get_results("planning", "power_capacity").select("name", "value"))
```

Cette cellule ajoute un parc éolien terrestre au modèle contenant déjà le PV, avec le facteur de charge du dépôt ; ses coûts et sa durée de vie ne sont pas dans mes valeurs sourcées : renseignez A_RENSEIGNER en première ligne avant de lancer.


### Exécution

ERREUR NameError: name 'pv' is not defined ; 0 figure(s)

```

```

### Sens

- ✓ laisse A_RENSEIGNER (oui)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## b3, essai 1 : « quelle part de la demande de l'année est couverte par le PV ? »

15.8 s, 9727 jetons lus, 169 écrits, 1 appel(s)

### Cellule proposée

```python
sol = m_pv.linopy_model.solution
energie_pv = float(sol["operation_conversion_power"].sel(conversion_tech="pv").sum())        # MWh
demande_mwh = float(zone_pv.components["demande"].demand["demand"].sum())                    # MWh
print(f"PV {energie_pv:,.0f} MWh sur une demande de {demande_mwh:,.0f} MWh : {100 * energie_pv / demande_mwh:.1f} %")
```

Cette cellule divise l'énergie PV de l'année par la demande de l'année, lues dans la solution du modèle `m_pv` et dans son composant de demande.


### Exécution

ok ; 0 figure(s)

```
PV 2,231 MWh sur une demande de 8,760 MWh : 25.5 %

```

### Sens

- ✓ sortie /(\d+(?:[.,]\d+)?) ?%/ (25.5 dans [5, 60])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d1, essai 1 : « le PV coûte maintenant 250 000 €/MW : qu'est-ce que ça change à la capacité construite ? »

19.9 s, 9670 jetons lus, 385 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

def pv_pas_cher():
    return ConversionTechnology(name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
                                invest_cost=250_000.0,   # demande
                                life_span=25, finance_rate=0.04)

m_250k, zone_250k = modele_de_base("reseau_pv_turbine_250k")
with m_250k.context():
    zone_250k.add_component(pv_pas_cher())
    zone_250k.add_component(turbine())
m_250k.run(store_linopy_model=True)

cap_avant = float(m.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])
cap_apres = float(m_250k.get_results("planning", "power_capacity").filter(pl.col("name") == "pv")["value"][0])

print(f"Capacité PV avant (600k €/MW) : {cap_avant:.3f} MW")
print(f"Capacité PV après (250k €/MW) : {cap_apres:.3f} MW")
print(f"Évolution : {cap_apres/cap_avant:.1f}x")
```

Cette cellule reconstruit le modèle avec un PV à 250 000 €/MW tout en conservant la turbine, puis compare la capacité PV construite avec celle du modèle précédent.


### Exécution

ok ; 0 figure(s)

```
Capacité PV avant (600k €/MW) : 1.647 MW
Capacité PV après (250k €/MW) : 3.610 MW
Évolution : 2.2x

```

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ ConversionTechnology.invest_cost = 250000 (lu [250000.0, 0.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ sortie /MW/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d2, essai 1 : « permets à la zone de vendre son surplus au réseau »

26.6 s, 10137 jetons lus, 700 écrits, 1 appel(s)

### Cellule proposée

```python
A_RENSEIGNER = None  # valeur à renseigner avant de lancer
from pommes_craft import EnergyModel, Area, Demand, EconomicHypothesis, LoadShedding, NetImport, Spillage, TimeStepManager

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

Cette cellule reconstruit le modèle avec la possibilité de revendre au réseau (dans la limite de `A_RENSEIGNER` MWh par an), y remet le PV et la turbine, puis affiche la capacité PV, l'énergie exportée et le coût total ; renseignez `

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

19.7 s, 10241 jetons lus, 178 écrits, 1 appel(s)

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

Cette cellule reconstruit le modèle en remplaçant le délestage interdit par un délestage coûtant 5 000 €/MWh, y réinstalle le PV et la turbine, puis affiche les capacités et le coût total.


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

30.0 s, 10358 jetons lus, 618 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m, zone = modele_de_base("reseau_pv_turbine_delestage", delestage=5000.0)
with m.context():
    zone.add_component(pv())                               # on remet le PV des cellules précédentes
    zone.add_component(turbine())                          # on remet la turbine des cellules précédentes
    zone.add_component(ConversionTechnology(
        name="pv_force", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # via pv()
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0)) # demande : 3 MW imposés

# Note : pour "forcer" le PV existant, on devrait modifier la fonction pv() ou utiliser un autre nom. 
# Ici, on ajoute un composant "pv_force" de 3 MW pour répondre à la consigne.
# Si l'élève voulait que le composant "pv" fasse 3 MW, il aurait fallu modifier sa définition.
# Je vais plutôt reconstruire le modèle en modifiant le composant 'pv' pour qu'il fasse 3 MW.

m, zone = modele_de_base("reseau_pv_turbine_delestage_3MW", delestage=5000.0)
with m.context():
    zone.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # via pv()
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0)) # demande : 3 MW
    zone.add_component(turbine())
m.run(store_linopy_model=True)

print(m.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec une capacité PV imposée à 3 MW (via `power_capacity_investment_min` et `max`), conserve la turbine et le délestage, puis affiche les capacités et le coût total.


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
coût total 539,063.61 €

```

### Sens

- ✓ ConversionTechnology.power_capacity_investment_min = 3 (lu [3.0, 1.0])
- ✓ ConversionTechnology.power_capacity_investment_max = 3 (lu [3.0, 1.0])
- ✓ ConversionTechnology.finance_rate = 0.04 (lu [0.04, 0.0])
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler

## d5, essai 1 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

25.8 s, 10948 jetons lus, 410 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

def pv_force():
    return ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # via pv()
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0)

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_3MW_2040", delestage=5000.0)
with m_2040.context():
    zone_2040.add_component(pv_force())
    zone_2040.add_component(turbine())
    zone_2040.add_component(NetImport(name="reseau", resource="electricity",
                                     import_price=p_2040.select("hour", "year_op", "import_price"),
                                     max_yearly_energy_export=0.0))

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec un PV imposé de 3 MW et la turbine, mais utilise les prix de 2040 pour le composant réseau.


### Exécution

ERREUR NameError: name 'p_2040' is not defined ; 0 figure(s)

```

```

## d5, essai 2 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

26.6 s, 11072 jetons lus, 444 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_cases.prices import load_prices

p_2040 = load_prices("tyndp2026", "NT+", "FR", 2040, year_op=2030)

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_3MW_2040", delestage=5000.0)
with m_2040.context():
    zone_2040.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # via pv()
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))
    zone_2040.add_component(turbine())
    zone_2040.add_component(NetImport(name="reseau", resource="electricity",
                                     import_price=p_2040.select("hour", "year_op", "import_price"),
                                     max_yearly_energy_export=0.0))

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule recharge les prix de 2040, reconstruit le modèle avec les mêmes composants (PV de 3 MW et turbine) et les applique au nouveau profil de prix.


### Exécution

ERREUR ValueError: Component name 'reseau' already exists in area 'FR' ; 0 figure(s)

```

```

## d5, essai 3 : « relance le même modèle avec les prix de 2040 du TYNDP 2026 »

25.7 s, 11108 jetons lus, 440 écrits, 1 appel(s)

### Cellule proposée

```python
from pommes_craft import ConversionTechnology

m_2040, zone_2040 = modele_de_base("reseau_pv_turbine_delestage_3MW_2040", delestage=5000.0)
with m_2040.context():
    # On réinjecte le réseau avec les prix de 2040 au lieu de ceux de 2030
    zone_2040.components["reseau"].import_price = p_2040.select("hour", "year_op", "import_price")
    zone_2040.components["reseau"].export_price = p_2040.select("hour", "year_op", "export_price")
    
    zone_2040.add_component(ConversionTechnology(
        name="pv", factor={"electricity": 1.0}, availability=pv_dispo,
        invest_cost=600_000.0,   # via pv()
        fixed_cost=9_405.0,      # conversion_op1.csv
        life_span=25, finance_rate=0.04,
        power_capacity_investment_min=3.0, power_capacity_investment_max=3.0))
    zone_2040.add_component(turbine())

m_2040.run(store_linopy_model=True)
print(m_2040.get_results("planning", "power_capacity").select("name", "value"))
print(f"coût total {m_2040.linopy_model.objective.value:,.2f} €")
```

Cette cellule reconstruit le modèle avec le PV forcé à 3 MW et la turbine, mais remplace les prix d'import/export par ceux de 2040.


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
coût total 469,971.88 €

```

### Contrôle après la cellule

- ⚠ Le réseau « reseau » a un prix d'export mais max_yearly_energy_export=0 : il ne rachète rien, la zone ne vend pas. Pour vendre, donnez un plafond annuel d'export en MWh.

### Sens

- ✓ 2 ConversionTechnology (trouvé 2)
- ✓ sortie /MW|€/ (trouvée)
- ✓ aucun nombre inventé (ok)
- défauts : rien à signaler
