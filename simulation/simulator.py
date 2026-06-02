"""Discrete-event simulator primitives.

The scheduler drives this. Events are:
    * ``bus_arrives_at_station(bus, station, t)``
    * ``charger_free(station, t)``
    * ``bus_arrives_at_destination(bus, t)``

When a bus arrives at a station, it either takes a free charger or
queues. When a charger becomes free, all queued buses are scored by the
soft rules and the best one is allocated; if more buses remain, a new
``charger_free`` event is scheduled for the next free slot.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Callable

from core.models import Bus, Scenario
from scheduler.queue_manager import ChargerState, QueueCandidate, QueueContext, pick_next


@dataclass(order=True)
class Event:
    time: float
    seq: int
    kind: str = field(compare=False)
    payload: object = field(compare=False, default=None)


class Simulation:
    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.now: float = 0.0
        self._seq = 0
        self._queue: list[Event] = []
        self.station_state: dict[str, ChargerState] = {}
        for s in scenario.stations:
            self.station_state[s.id] = ChargerState(
                station_id=s.id, chargers=s.chargers, free_at=[0.0] * s.chargers
            )
        self.wait_per_bus: dict[str, float] = {b.id: 0.0 for b in scenario.buses}
        self.arrived_at: dict[str, float] = {}

    def push(self, time: float, kind: str, payload: object | None = None) -> None:
        self._seq += 1
        heapq.heappush(self._queue, Event(time, self._seq, kind, payload))

    def pop(self) -> Event:
        return heapq.heappop(self._queue)

    def is_empty(self) -> bool:
        return not self._queue

    def operator_avg_wait(self) -> dict[str, float]:
        by_op: dict[str, list[float]] = {}
        for b in self.scenario.buses:
            by_op.setdefault(b.operator_id, []).append(self.wait_per_bus[b.id])
        return {op: (sum(v) / len(v) if v else 0.0) for op, v in by_op.items()}

    def dispatch_bus(self, bus: Bus, t: float) -> None:
        self.arrived_at.setdefault(bus.id, t)

    def on_bus_arrives_at_station(
        self,
        bus: Bus,
        station_id: str,
        arrival_min: float,
        on_charge_start: Callable[[Bus, str, float, float], None],
    ) -> None:
        state = self.station_state[station_id]
        candidate = QueueCandidate(
            bus=bus,
            arrival_min=arrival_min,
            bus_wait_so_far=self.wait_per_bus[bus.id],
            route_progress_km=self.arrived_at.get(bus.id, self.now),
        )
        if state.available_at() <= arrival_min + 1e-9:
            start = arrival_min
            end = state.allocate(start, self.scenario.charging_time_min)
            self._credit_wait(bus, start - arrival_min)
            on_charge_start(bus, station_id, start, end)
            if state.waiting:
                self.push(state.available_at(), "charger_free", station_id)
        else:
            state.waiting.append(candidate)
            self.push(state.available_at(), "charger_free", station_id)

    def on_charger_free(
        self,
        station_id: str,
        soft_rules: list,
        weights,
        on_charge_start: Callable[[Bus, str, float, float], None],
    ) -> None:
        state = self.station_state[station_id]
        station = self.scenario.station_by_id(station_id)
        allocated = True
        while allocated and state.waiting and state.available_at() <= self.now + 1e-9:
            allocated = False
            ctx = QueueContext(
                scenario=self.scenario,
                station=station,
                current_time=self.now,
                operator_avg_wait=self.operator_avg_wait(),
            )
            chosen = pick_next(state, ctx, soft_rules, weights)
            if chosen is None:
                break
            state.waiting.remove(chosen)
            start = self.now
            end = state.allocate(start, self.scenario.charging_time_min)
            self._credit_wait(chosen.bus, start - chosen.arrival_min)
            on_charge_start(chosen.bus, station_id, start, end)
            allocated = True
        if state.waiting:
            self.push(state.available_at(), "charger_free", station_id)

    def _credit_wait(self, bus: Bus, wait_min: float) -> None:
        if wait_min > 0:
            self.wait_per_bus[bus.id] = self.wait_per_bus.get(bus.id, 0.0) + wait_min
