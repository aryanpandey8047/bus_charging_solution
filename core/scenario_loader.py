"""YAML scenario loader.

The 5 scenarios live as YAML files. The loader is permissive: it builds a
``Scenario`` from whatever is present and lets Pydantic's ``extra="allow"``
carry unknown fields through. That means a new scenario with e.g. a
``toll_cost`` field on stations will load without any code change.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from core.config import OPERATIONAL_DEFAULTS, PHYSICAL_DEFAULTS
from core.models import (
    Bus,
    ChargingStation,
    Operator,
    Route,
    RouteSegment,
    Scenario,
    WeightConfig,
)
from core.time_utils import parse_hhmm


def _coerce_bus(raw: dict[str, Any]) -> Bus:
    if "departure_min" not in raw and "departure" in raw:
        raw = {**raw, "departure_min": parse_hhmm(str(raw["departure"]))}
    return Bus(**raw)


def load_scenario(path: str | Path) -> Scenario:
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        raw: dict[str, Any] = yaml.safe_load(f)

    route = Route(**raw["route"])

    stations = [ChargingStation(**s) for s in raw.get("stations", [])]
    operators = [Operator(**o) for o in raw.get("operators", [])]
    buses = [_coerce_bus(b) for b in raw["buses"]]

    weights_data = raw.get("weights", {})
    weights_data = {**OPERATIONAL_DEFAULTS.default_weights, **weights_data}
    weights = WeightConfig(**weights_data)

    physical = raw.get("physical", {})
    scenario = Scenario(
        id=raw["id"],
        name=raw.get("name", raw["id"]),
        description=raw.get("description", ""),
        route=route,
        stations=stations,
        operators=operators,
        buses=buses,
        weights=weights,
        battery_range_km=physical.get("battery_range_km", PHYSICAL_DEFAULTS.battery_range_km),
        charging_time_min=physical.get("charging_time_min", PHYSICAL_DEFAULTS.charging_time_min),
        travel_speed_kmph=physical.get("travel_speed_kmph", PHYSICAL_DEFAULTS.travel_speed_kmph),
    )
    return scenario


def list_scenarios(scenarios_dir: str | Path) -> list[Path]:
    p = Path(scenarios_dir)
    return sorted(p.glob("scenario_*.yaml"))
