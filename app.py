"""Streamlit entrypoint.

The UI is a thin shell: pick a scenario, run the scheduler, render.
All business logic lives in ``core``, ``scheduler``, ``rules``,
``simulation``, ``weights``.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.scenario_loader import list_scenarios, load_scenario
from rules.hard_rules import (
    ChargingDurationRule,
    OneBusPerChargerRule,
    RangeFeasibilityRule,
    StationInRouteOrderRule,
)
from rules.registry import RuleRegistry
from rules.soft_rules import IndividualWaitRule, OperatorFairnessRule, OverallNetworkRule
from scheduler.engine import Scheduler
from ui.views import render_metrics, render_per_bus, render_per_station, render_scenario_input

SCENARIOS_DIR = Path(__file__).parent / "scenarios"


@st.cache_resource
def _registry() -> RuleRegistry:
    reg = RuleRegistry()
    reg.register_hard(RangeFeasibilityRule())
    reg.register_hard(OneBusPerChargerRule())
    reg.register_hard(StationInRouteOrderRule())
    reg.register_hard(ChargingDurationRule())
    reg.register_soft(IndividualWaitRule())
    reg.register_soft(OperatorFairnessRule())
    reg.register_soft(OverallNetworkRule())
    return reg


@st.cache_data
def _load(path_str: str):
    return load_scenario(path_str)


def main() -> None:
    st.set_page_config(page_title="Bus Charging Scheduler", layout="wide")
    st.title("Bus Charging Scheduler")

    scenario_paths = list_scenarios(SCENARIOS_DIR)
    if not scenario_paths:
        st.error("No scenarios found in ./scenarios")
        return

    labels = {p.stem: p for p in scenario_paths}
    choice = st.selectbox("Choose a scenario", list(labels.keys()))
    scenario = _load(str(labels[choice]))

    render_scenario_input(scenario)

    scheduler = Scheduler(scenario, _registry())
    result = scheduler.run()

    st.divider()
    render_metrics(result)
    st.divider()
    render_per_bus(result)
    st.divider()
    render_per_station(result)


if __name__ == "__main__":
    main()
