"""Per-station charger queue + candidate scoring.

When a charger becomes free, every bus currently waiting at the station
is a ``QueueCandidate``. Each soft rule contributes a score; the weighted
sum determines who goes next.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from core.models import Bus, Scenario
from rules.base import SoftRule
from weights.weights import WeightConfig

if TYPE_CHECKING:
    from core.models import ChargingStation


@dataclass
class QueueCandidate:
    bus: Bus
    arrival_min: float
    bus_wait_so_far: float
    route_progress_km: float
    extra: dict = field(default_factory=dict)


@dataclass
class QueueContext:
    scenario: Scenario
    station: "ChargingStation"
    current_time: float
    operator_avg_wait: dict[str, float]


@dataclass
class ChargerState:
    station_id: str
    chargers: int
    free_at: list[float]
    waiting: list[QueueCandidate] = field(default_factory=list)
    served: list[QueueCandidate] = field(default_factory=list)

    def available_at(self) -> float:
        return min(self.free_at) if self.free_at else float("inf")

    def allocate(self, start: float, duration: float) -> float:
        i = self.free_at.index(min(self.free_at))
        self.free_at[i] = start + duration
        return self.free_at[i]


def score_candidate(
    candidate: QueueCandidate,
    ctx: QueueContext,
    soft_rules: list[SoftRule],
    weights: WeightConfig,
) -> float:
    total = 0.0
    for rule in soft_rules:
        w = getattr(weights, rule.weight_key, 0.0)
        if w == 0.0:
            continue
        total += w * rule.score(candidate, ctx)
    return total


def pick_next(state: ChargerState, ctx: QueueContext, soft_rules: list[SoftRule], weights: WeightConfig) -> QueueCandidate | None:
    if not state.waiting:
        return None
    scored = [(score_candidate(c, ctx, soft_rules, weights), i, c) for i, c in enumerate(state.waiting)]
    scored.sort(key=lambda t: (t[0], t[1]))
    return scored[0][2]
