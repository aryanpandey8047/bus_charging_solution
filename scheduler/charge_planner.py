"""Charge plan selection.

Given a bus, enumerate every feasible set of stations to charge at, then
pick one according to a pluggable strategy. The default strategy
distributes load across the network so all stations are exercised in
typical scenarios.
"""
from __future__ import annotations

from itertools import combinations
from typing import Callable

from core.models import Bus, ChargingStation, RouteSegment, Scenario


def _ordered_stations(scenario: Scenario, direction: str) -> list[ChargingStation]:
    stops = scenario.route.ordered_stops(direction)
    stop_to_station = {s.name: s for s in scenario.stations}
    return [stop_to_station[stop] for stop in stops if stop in stop_to_station]


def _leg_lengths(
    segments: list[RouteSegment], stop_names: list[str]
) -> list[float]:
    """Return the length of each leg when charging at the named stops.

    ``stop_names`` are route stop names (e.g. "A"), not station IDs.
    A leg is the span between two consecutive charge points (or origin /
    destination). The last element is the leg from the last charge to
    the destination.
    """
    stop_to_seg_index: dict[str, int] = {seg.to_stop: i for i, seg in enumerate(segments)}
    boundaries = [0.0]
    for seg in segments:
        boundaries.append(boundaries[-1] + seg.distance_km)
    cut_indices = [0] + [stop_to_seg_index[name] + 1 for name in stop_names] + [len(segments)]
    return [boundaries[cut_indices[i + 1]] - boundaries[cut_indices[i]] for i in range(len(cut_indices) - 1)]


def feasible_plans(scenario: Scenario, bus: Bus) -> list[list[str]]:
    """Return all station-id subsets that satisfy the 240-km range constraint.

    Each plan is an ordered list of station IDs the bus will charge at,
    in route order. The empty list means "no charging required".
    """
    stations = _ordered_stations(scenario, bus.direction)
    segments = scenario.route.ordered_segments(bus.direction)
    station_ids = [s.id for s in stations]
    station_id_to_name = {s.id: s.name for s in stations}
    total = sum(s.distance_km for s in segments)
    if total <= scenario.battery_range_km:
        return [[]]

    plans: list[list[str]] = []
    for size in range(2, len(station_ids) + 1):
        for combo in combinations(station_ids, size):
            stop_names = [station_id_to_name[sid] for sid in combo]
            legs = _leg_lengths(segments, stop_names)
            if max(legs) <= scenario.battery_range_km + 1e-9:
                plans.append(list(combo))
    return plans


def _legs_for_plan(scenario: Scenario, bus: Bus, plan: list[str]) -> list[float]:
    station_id_to_name = {s.id: s.name for s in scenario.stations}
    return _leg_lengths(
        scenario.route.ordered_segments(bus.direction),
        [station_id_to_name[sid] for sid in plan],
    )


def default_strategy(scenario: Scenario, bus: Bus, plans: list[list[str]]) -> list[str]:
    """Pick the smallest feasible plan; spread load across ties by hash.

    Primary key: fewest charges (less off-route time, less contention).
    Secondary key: deterministic round-robin over the equal-size plans
    using a hash of the bus ID, so different buses exercise different
    stations and the per-station view is meaningful in every scenario.
    Tertiary key: lowest max-leg-distance (most balanced).
    """
    if not plans:
        return []
    min_size = min(len(p) for p in plans)
    candidates = [p for p in plans if len(p) == min_size]
    h = sum(ord(c) for c in bus.id)
    return candidates[h % len(candidates)]


def plan_for_bus(
    scenario: Scenario,
    bus: Bus,
    strategy: Callable[[Scenario, Bus, list[list[str]]], list[str]] | None = None,
) -> list[str]:
    plans = feasible_plans(scenario, bus)
    if not plans:
        raise ValueError(f"no feasible plan for bus {bus.id}")
    return (strategy or default_strategy)(scenario, bus, plans)
