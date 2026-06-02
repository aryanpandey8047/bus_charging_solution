"""Rule abstractions.

A *hard rule* answers a yes/no feasibility question.
A *soft rule* contributes a numeric score to the queue-order decision.

Both expose a stable ``name`` so they can be reported, debugged, and
weighted without code changes elsewhere.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.models import Bus, ChargingStation, Scenario
    from scheduler.queue_manager import QueueCandidate, QueueContext


@dataclass(frozen=True)
class HardRuleResult:
    ok: bool
    reason: str = ""


class HardRule(ABC):
    name: str = "unnamed"

    @abstractmethod
    def check(
        self,
        bus: "Bus",
        station: "ChargingStation",
        scenario: "Scenario",
        arrival_min: float,
        km_since_last_charge: float,
    ) -> HardRuleResult: ...


class SoftRule(ABC):
    name: str = "unnamed"
    weight_key: str = ""

    @abstractmethod
    def score(self, candidate: "QueueCandidate", ctx: "QueueContext") -> float: ...
