"""Time helpers.

The simulation runs in minutes since an arbitrary epoch (the scenario's first
departure is fine). We expose conversion helpers for HH:MM display only.
"""
from __future__ import annotations

MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 24 * MINUTES_PER_HOUR


def parse_hhmm(value: str) -> int:
    """Parse '19:00' into 1140 (minutes since 00:00)."""
    hours, minutes = value.split(":")
    return int(hours) * MINUTES_PER_HOUR + int(minutes)


def format_hhmm(total_minutes: int) -> str:
    total_minutes = int(total_minutes) % MINUTES_PER_DAY
    hours, minutes = divmod(total_minutes, MINUTES_PER_HOUR)
    return f"{hours:02d}:{minutes:02d}"


def add_minutes(start_min: int, delta_min: float) -> float:
    return float(start_min) + float(delta_min)
