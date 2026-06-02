"""The scheduler engine.

Owns the simulation loop, the per-bus plans, and the resulting timelines.
The engine never references concrete rules or weights — it asks the
registry and the ``WeightConfig``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core.models import (
    Bus,
    BusTimeline,
    ChargingStop,
    RouteSegment,
    Scenario,
    ScheduleResult,
    StationQueue,
    StationVisit,
)
from rules.base import HardRule
from rules.registry import RuleRegistry
from scheduler.charge_planner import plan_for_bus
from simulation.metrics import compute_metrics
from simulation.simulator import Simulation


@dataclass
class _BusRuntime:
    bus: Bus
    plan: list[str]
    next_plan_idx: int = 0
    km_since_last_charge: float = 0.0
    position_km: float = 0.0
    segment_index: int = 0
    finished: bool = False
    visits: list[StationVisit] = field(default_factory=list)
    stops: list[ChargingStop] = field(default_factory=list)
    timeline: BusTimeline | None = None


class Scheduler:
    def __init__(self, scenario: Scenario, registry: RuleRegistry) -> None:
        self.scenario = scenario
        self.registry = registry
        self.soft_rules = registry.soft_rules()
        self.hard_rules: list[HardRule] = registry.hard_rules()

    def _ordered_segments(self, bus: Bus) -> list[RouteSegment]:
        return self.scenario.route.ordered_segments(bus.direction)

    def _station_for_stop(self, stop_name: str):
        for s in self.scenario.stations:
            if s.name == stop_name:
                return s
        return None

    def _plan_set_lookup(self, bus: Bus) -> dict[str, int]:
        return {sid: i for i, sid in enumerate(self.scenario.route.ordered_stops(bus.direction))}

    def run(self) -> ScheduleResult:
        scenario = self.scenario
        sim = Simulation(scenario)
        runtimes: dict[str, _BusRuntime] = {}
        for bus in scenario.buses:
            plan = plan_for_bus(scenario, bus)
            runtimes[bus.id] = _BusRuntime(bus=bus, plan=plan)
            sim.dispatch_bus(bus, float(bus.departure_min))
            self._schedule_walk(sim, runtimes[bus.id], start_min=float(bus.departure_min))

        station_events: dict[str, int] = {s.id: 0 for s in scenario.stations}

        def on_charge_start(bus: Bus, station_id: str, start: float, end: float) -> None:
            rt = runtimes[bus.id]
            visit = next((v for v in reversed(rt.visits) if v.station_id == station_id), None)
            arrival = visit.arrival_min if visit else start
            wait = max(0.0, start - arrival)
            stop = ChargingStop(
                bus_id=bus.id,
                station_id=station_id,
                arrival_min=arrival,
                charge_start_min=start,
                charge_end_min=end,
                wait_min=wait,
                sequence=len(rt.stops),
            )
            rt.stops.append(stop)
            station_events[station_id] += 1
            rt.km_since_last_charge = 0.0
            self._schedule_walk(sim, rt, start_min=end)

        while not sim.is_empty():
            ev = sim.pop()
            sim.now = ev.time
            if ev.kind == "bus_arrives_at_station":
                bus_id, station_id, arrival_min = ev.payload  # type: ignore[misc]
                bus = runtimes[bus_id].bus
                rt = runtimes[bus_id]
                rt.visits.append(StationVisit(
                    bus_id=bus.id,
                    station_id=station_id,
                    arrival_min=arrival_min,
                    depart_min=arrival_min,
                    charged=False,
                    sequence=len(rt.visits),
                ))
                sim.on_bus_arrives_at_station(bus, station_id, arrival_min, on_charge_start)
            elif ev.kind == "charger_free":
                station_id = ev.payload  # type: ignore[assignment]
                sim.on_charger_free(station_id, self.soft_rules, scenario.weights, on_charge_start)
            elif ev.kind == "bus_arrives_at_destination":
                bus_id, arrival_min = ev.payload  # type: ignore[misc]
                rt = runtimes[bus_id]
                rt.finished = True
                rt.timeline = self._build_timeline(rt, arrival_min)
            else:
                raise ValueError(f"unknown event kind {ev.kind}")

        timelines = [rt.timeline for rt in runtimes.values() if rt.timeline is not None]
        station_queues = [
            StationQueue(
                station_id=sid,
                events=sorted(
                    [stop for t in timelines for stop in t.charging_stops if stop.station_id == sid],
                    key=lambda c: (c.charge_start_min, c.sequence),
                ),
            )
            for sid in station_events
        ]
        metrics = compute_metrics(scenario, timelines, station_events)
        return ScheduleResult(
            scenario_id=scenario.id,
            timelines=timelines,
            station_queues=station_queues,
            metrics=metrics,
        )

    def _schedule_walk(self, sim: Simulation, rt: _BusRuntime, start_min: float) -> None:
        scenario = self.scenario
        bus = rt.bus
        segments = self._ordered_segments(bus)
        t = start_min
        km_since = rt.km_since_last_charge
        seg_idx = rt.segment_index

        if rt.finished:
            return

        if start_min == float(bus.departure_min):
            seg_idx = 0

        cumulative = rt.position_km if start_min != float(bus.departure_min) else 0.0

        while seg_idx < len(segments):
            seg = segments[seg_idx]
            seg_km = seg.distance_km
            travel_min = seg_km / scenario.travel_speed_kmph * 60.0
            arrival_t = t + travel_min
            km_after = km_since + seg_km
            station = self._station_for_stop(seg.to_stop)
            if station is not None and rt.next_plan_idx < len(rt.plan) and rt.plan[rt.next_plan_idx] == station.id:
                for rule in self.hard_rules:
                    res = rule.check(bus, station, scenario, arrival_t, km_after)
                    if not res.ok:
                        raise RuntimeError(f"hard rule {rule.name} violated for {bus.id}: {res.reason}")
                rt.km_since_last_charge = km_after
                rt.position_km = cumulative + seg_km
                rt.segment_index = seg_idx + 1
                rt.next_plan_idx += 1
                sim.push(arrival_t, "bus_arrives_at_station", (bus.id, station.id, arrival_t))
                return
            km_since = km_after
            cumulative += seg_km
            t = arrival_t
            seg_idx += 1

        rt.position_km = cumulative
        rt.segment_index = seg_idx
        sim.push(t, "bus_arrives_at_destination", (bus.id, t))

    def _build_timeline(self, rt: _BusRuntime, arrival_min: float) -> BusTimeline:
        bus = rt.bus
        stops = rt.stops
        total_km = sum(seg.distance_km for seg in self._ordered_segments(bus))
        total_travel = total_km / self.scenario.travel_speed_kmph * 60.0
        total_charging = len(stops) * self.scenario.charging_time_min
        total_wait = sum(s.wait_min for s in stops)
        stations_used: list[str] = []
        for s in stops:
            if s.station_id not in stations_used:
                stations_used.append(s.station_id)
        return BusTimeline(
            bus_id=bus.id,
            operator_id=bus.operator_id,
            direction=bus.direction,
            route_id=bus.route_id,
            departure_min=bus.departure_min,
            arrival_min=arrival_min,
            total_travel_time_min=total_travel,
            total_charging_time_min=total_charging,
            total_wait_time_min=total_wait,
            stations_used=stations_used,
            charging_stops=stops,
            visits=rt.visits,
            plan_source="auto",
        )
