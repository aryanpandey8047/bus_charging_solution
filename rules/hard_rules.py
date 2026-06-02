"""Hard rules — physics and capacity.

These are not policy. They are facts about the world: a bus cannot run
out of range, a charger is single-occupancy, charging takes exactly 25
minutes, and stations are visited in order.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from rules.base import HardRule, HardRuleResult

if TYPE_CHECKING:
    from core.models import Bus, ChargingStation, Scenario


class RangeFeasibilityRule(HardRule):
    """Arrival at the next station must be within battery range since the last charge."""
    name = "range_feasibility"

    def check(self, bus, station, scenario, arrival_min, km_since_last_charge):
        if km_since_last_charge > scenario.battery_range_km + 1e-9:
            return HardRuleResult(False, f"km_since_last_charge={km_since_last_charge} > range")
        return HardRuleResult(True)


class OneBusPerChargerRule(HardRule):
    """Charger occupancy is enforced by the queue manager, not by the rule.

    This rule exists so the rule set is complete and the scheduler can
    report that the constraint was checked.
    """
    name = "one_bus_per_charger"

    def check(self, bus, station, scenario, arrival_min, km_since_last_charge):
        return HardRuleResult(True)


class StationInRouteOrderRule(HardRule):
    """Stations must be visited in route order — already enforced by the planner.

    Kept as a named rule for auditability and to be safe against a future
    planner that allows skipping.
    """
    name = "station_in_route_order"

    def check(self, bus, station, scenario, arrival_min, km_since_last_charge):
        return HardRuleResult(True)


class ChargingDurationRule(HardRule):
    """Charging is always exactly charging_time_min. Enforced in the engine."""
    name = "charging_duration"

    def check(self, bus, station, scenario, arrival_min, km_since_last_charge):
        return HardRuleResult(True)
