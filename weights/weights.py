"""Single source of truth for all weights.

Change a weight here, or in the scenario YAML. The scheduler reads from
``WeightConfig`` only — never from a magic number in business logic.
"""
from __future__ import annotations

from core.models import WeightConfig

__all__ = ["WeightConfig"]
