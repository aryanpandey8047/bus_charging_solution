"""Rule registry.

The scheduler queries the registry. New rules can be added by:
    1. Implementing ``HardRule`` or ``SoftRule``
    2. Calling ``registry.register(MyRule())``

The scheduler core never references concrete rule classes.
"""
from __future__ import annotations

from rules.base import HardRule, SoftRule


class RuleRegistry:
    def __init__(self) -> None:
        self._hard: dict[str, HardRule] = {}
        self._soft: dict[str, SoftRule] = {}

    def register_hard(self, rule: HardRule) -> None:
        self._hard[rule.name] = rule

    def register_soft(self, rule: SoftRule) -> None:
        self._soft[rule.name] = rule

    def hard_rules(self) -> list[HardRule]:
        return list(self._hard.values())

    def soft_rules(self) -> list[SoftRule]:
        return list(self._soft.values())

    def hard(self, name: str) -> HardRule:
        return self._hard[name]

    def soft(self, name: str) -> SoftRule:
        return self._soft[name]


DEFAULT_REGISTRY = RuleRegistry()
