"""Default physical constants and operational defaults.

All numbers an operator may want to retune live here or in the scenario YAML.
The scheduler never reads them from a constant buried in business logic.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PhysicalDefaults:
    battery_range_km: float = 240.0
    charging_time_min: int = 25
    travel_speed_kmph: float = 60.0

    def minutes_for_km(self, km: float) -> float:
        return km / self.travel_speed_kmph * 60.0


PHYSICAL_DEFAULTS = PhysicalDefaults()


@dataclass(frozen=True)
class OperationalDefaults:
    default_weights: dict[str, float] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "default_weights",
            {"individual": 1.0, "operator": 1.0, "overall": 1.0},
        )


OPERATIONAL_DEFAULTS = OperationalDefaults()
