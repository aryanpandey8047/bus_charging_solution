"""Soft rules — the tunable objectives.

Each rule has a ``weight_key`` matching a field on ``WeightConfig``. The
scheduler multiplies the score by ``weights.<weight_key>`` and sums.

Convention: lower aggregate score means "go first".
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from rules.base import SoftRule

if TYPE_CHECKING:
    from scheduler.queue_manager import QueueCandidate, QueueContext


class IndividualWaitRule(SoftRule):
    """Favors the bus that has waited the most so far.

    Score = -wait_so_far  (so larger wait → more negative → wins).
    """
    name = "individual_wait"
    weight_key = "individual"

    def score(self, candidate, ctx):
        return -candidate.bus_wait_so_far


class OperatorFairnessRule(SoftRule):
    """Favors the operator with the highest average wait so far.

    Score = -operator_avg_wait.
    """
    name = "operator_fairness"
    weight_key = "operator"

    def score(self, candidate, ctx):
        return -ctx.operator_avg_wait.get(candidate.bus.operator_id, 0.0)


class OverallNetworkRule(SoftRule):
    """Favors the bus earlier in the route — delaying it cascades.

    Score = -route_progress_km  (less progress → more negative → wins).
    """
    name = "overall_network"
    weight_key = "overall"

    def score(self, candidate, ctx):
        return -candidate.route_progress_km
