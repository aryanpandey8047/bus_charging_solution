"""Metrics computation from a finished schedule."""
from __future__ import annotations

from collections import defaultdict

from core.models import BusTimeline, Scenario, ScheduleMetrics, ScheduleResult


def compute_metrics(scenario: Scenario, timelines: list[BusTimeline], station_events: dict[str, int]) -> ScheduleMetrics:
    waits = [t.total_wait_time_min for t in timelines]
    makespan = max((t.arrival_min for t in timelines), default=0.0)
    by_op: dict[str, list[float]] = defaultdict(list)
    for t in timelines:
        by_op[t.operator_id].append(t.total_wait_time_min)
    return ScheduleMetrics(
        total_charging_events=sum(station_events.values()),
        total_wait_min=sum(waits),
        avg_wait_per_bus_min=(sum(waits) / len(waits)) if waits else 0.0,
        max_wait_min=max(waits) if waits else 0.0,
        operator_avg_wait_min={op: (sum(v) / len(v)) for op, v in by_op.items()},
        makespan_min=makespan,
        per_station_charges=station_events,
    )


def summarise(result: ScheduleResult) -> list[str]:
    m = result.metrics
    return [
        f"Makespan: {m.makespan_min:.0f} min",
        f"Avg wait / bus: {m.avg_wait_per_bus_min:.1f} min",
        f"Max wait: {m.max_wait_min:.0f} min",
        f"Charging events: {m.total_charging_events}",
        f"Per-operator avg wait: { {k: round(v, 1) for k, v in m.operator_avg_wait_min.items()} }",
        f"Per-station charges: {m.per_station_charges}",
    ]
