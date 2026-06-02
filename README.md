# Bus Charging Scheduler

A Streamlit app + scheduler for electric-bus charging plans on the
Bengaluru ↔ Kochi corridor. The scheduler reads scenarios from YAML,
plans each bus's charging stops, and simulates the shared stations
under pluggable rules with tunable weights.

## Quick start

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then pick a scenario from the dropdown. The app shows the scenario
input, network metrics, per-bus timetable, and per-station queue.

## Repository layout

```
app.py                       Streamlit entrypoint
requirements.txt
README.md
ARCHITECTURE.md
core/                        Data model, time utils, scenario loader
weights/                     WeightConfig (single source of truth)
rules/                       HardRule + SoftRule base classes, registry
scheduler/                   Charge planner, queue manager, engine
simulation/                  Discrete-event simulator + metrics
scenarios/                   The 5 scenarios (YAML)
ui/                          Streamlit views + table renderers
```

## How to change a weight

All weights live on `WeightConfig` (`core/models.py`). They are
populated from the scenario YAML and passed to the scheduler.

**Option A — in the scenario file** (preferred for an operator):
```yaml
weights:
  individual: 1.0
  operator: 2.0     # this scenario cares more about fleet fairness
  overall: 1.0
```

**Option B — in code** (e.g. from the UI):
```python
scenario.weights.operator = 3.0
```

The soft-rule registry reads the weight by name:
```python
class OperatorFairnessRule(SoftRule):
    weight_key = "operator"          # <-- this string binds the rule
                                     #     to scenario.weights.operator
    def score(self, candidate, ctx):
        return -ctx.operator_avg_wait.get(candidate.bus.operator_id, 0.0)
```

Set a weight to `0.0` to neutralise a rule.

## How to add a new rule

### Soft rule

```python
# rules/soft_rules.py
class ElectricityCostRule(SoftRule):
    name = "electricity_cost"
    weight_key = "electricity_cost"

    def score(self, candidate, ctx):
        tariff = ctx.station.electricity_tariff.get("peak", 0.0)
        return tariff  # high tariff => high score => go later
```

Then register it in `app.py`:

```python
reg.register_soft(ElectricityCostRule())
```

And add the weight to `WeightConfig`:

```python
class WeightConfig(_Base):
    individual: float = 1.0
    operator: float = 1.0
    overall: float = 1.0
    electricity_cost: float = 0.0   # new
```

No change to the scheduler, engine, or simulator is required.

### Hard rule

```python
# rules/hard_rules.py
class MaxChargesPerBusRule(HardRule):
    name = "max_charges_per_bus"

    def check(self, bus, station, scenario, arrival_min, km_since_last_charge):
        if bus.charges_today >= 3:
            return HardRuleResult(False, "bus has hit its daily charge cap")
        return HardRuleResult(True)
```

Register it: `reg.register_hard(MaxChargesPerBusRule())`. The engine
already calls every registered hard rule before allowing a charge.

## Adding a new scenario

Drop a `scenario_6.yaml` into `scenarios/`. The dropdown picks it up
automatically. The loader is permissive: any new field on a bus,
station, or scenario is preserved by Pydantic's `extra="allow"`. The
scheduler only reads fields it knows about, so a future field like
`bus.priority` flows through untouched until a rule that uses it is
registered.

```yaml
id: scenario_6
name: New rush hour
description: …
route: { … }
stations: [ … ]
operators: [ … ]
buses:
  - { id: bus-01, operator_id: kpn, direction: BK, departure: "17:30",
      priority: 1 }        # a new field — carried through, not used yet
weights: { individual: 1.0, operator: 1.0, overall: 1.0 }
```

## Running the smoke test

```bash
python -c "
import sys; sys.path.insert(0, '.')
from core.scenario_loader import load_scenario
from rules.hard_rules import *
from rules.soft_rules import *
from rules.registry import RuleRegistry
from scheduler.engine import Scheduler
reg = RuleRegistry()
for r in [RangeFeasibilityRule(), OneBusPerChargerRule(), StationInRouteOrderRule(), ChargingDurationRule()]:
    reg.register_hard(r)
for r in [IndividualWaitRule(), OperatorFairnessRule(), OverallNetworkRule()]:
    reg.register_soft(r)
for n in range(1, 6):
    sc = load_scenario(f'scenarios/scenario_{n}.yaml')
    result = Scheduler(sc, reg).run()
    print(n, result.metrics.makespan_min, result.metrics.per_station_charges)
"
```

## Notes & assumptions

- Travel speed: 60 km/h, so 1 km = 1 minute. Set via
  `scenario.travel_speed_kmph`.
- Charging fills the battery to 100% every time, even if some charge
  remains. A bus can therefore always skip a station and still charge
  at a later one, as long as the leg fits in the 240 km range.
- The minimum number of charges for a 540 km trip is 2; the planner
  defaults to the smallest feasible plan, breaking ties by hashing the
  bus ID so different buses exercise different stations.
- Stations are visited in route order; backtracking is impossible.
- The endpoints (Bengaluru and Kochi) are not part of scheduling —
  every bus departs with a full 240 km charge.
- All time is tracked in minutes since midnight. Display in HH:MM is a
  UI concern only.
