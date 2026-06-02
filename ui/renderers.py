"""Table formatters used by the Streamlit views."""
from __future__ import annotations

from typing import Iterable

import pandas as pd

from core.models import BusTimeline, ChargingStop, Scenario, ScheduleResult, StationQueue
from core.time_utils import format_hhmm


def scenario_buses_df(scenario: Scenario) -> pd.DataFrame:
    rows = [
        {
            "Bus ID": b.id,
            "Operator": b.operator_id,
            "Direction": "Bengaluru → Kochi" if b.direction == "BK" else "Kochi → Bengaluru",
            "Departure": format_hhmm(b.departure_min),
            "Priority": b.priority,
        }
        for b in scenario.buses
    ]
    return pd.DataFrame(rows)


def scenario_stations_df(scenario: Scenario) -> pd.DataFrame:
    rows = [
        {
            "Station": s.name,
            "ID": s.id,
            "Chargers": s.chargers,
            "Position (km)": s.position_km_from_origin,
            "Routes": ", ".join(s.route_ids),
        }
        for s in scenario.stations
    ]
    return pd.DataFrame(rows)


def per_bus_timeline_df(timeline: BusTimeline) -> pd.DataFrame:
    rows: list[dict] = []
    stops_by_id = {s.station_id: s for s in timeline.charging_stops}
    for v in timeline.visits:
        stop = stops_by_id.get(v.station_id)
        rows.append(
            {
                "Station": v.station_id.replace("st_", ""),
                "Arrive": format_hhmm(int(v.arrival_min)),
                "Charge Start": format_hhmm(int(stop.charge_start_min)) if stop else "—",
                "Charge End": format_hhmm(int(stop.charge_end_min)) if stop else "—",
                "Wait (min)": int(stop.wait_min) if stop else 0,
                "Charged?": "yes" if stop else "no",
            }
        )
    return pd.DataFrame(rows)


def per_bus_summary_row(timeline: BusTimeline) -> dict:
    return {
        "Bus": timeline.bus_id,
        "Operator": timeline.operator_id,
        "Direction": timeline.direction,
        "Departure": format_hhmm(timeline.departure_min),
        "Arrival": format_hhmm(int(timeline.arrival_min)),
        "Stops": len(timeline.charging_stops),
        "Wait (min)": int(timeline.total_wait_time_min),
        "Stations used": " → ".join(s.replace("st_", "") for s in timeline.stations_used) or "—",
    }


def per_bus_summary_df(timelines: Iterable[BusTimeline]) -> pd.DataFrame:
    return pd.DataFrame([per_bus_summary_row(t) for t in timelines])


def per_station_queue_df(station: StationQueue) -> pd.DataFrame:
    rows = [
        {
            "#": i + 1,
            "Bus": e.bus_id,
            "Start": format_hhmm(int(e.charge_start_min)),
            "End": format_hhmm(int(e.charge_end_min)),
            "Wait (min)": int(e.wait_min),
        }
        for i, e in enumerate(station.events)
    ]
    return pd.DataFrame(rows)


def metrics_table(result: ScheduleResult) -> pd.DataFrame:
    m = result.metrics
    rows = [
        ("Makespan (min)", f"{m.makespan_min:.0f}"),
        ("Avg wait / bus (min)", f"{m.avg_wait_per_bus_min:.1f}"),
        ("Max wait (min)", f"{m.max_wait_min:.0f}"),
        ("Total charging events", f"{m.total_charging_events}"),
    ]
    for op, w in m.operator_avg_wait_min.items():
        rows.append((f"Avg wait — {op} (min)", f"{w:.1f}"))
    for sid, n in m.per_station_charges.items():
        rows.append((f"Charges at {sid.replace('st_', '')}", f"{n}"))
    return pd.DataFrame(rows, columns=["Metric", "Value"])


def weights_table(weights) -> pd.DataFrame:
    return pd.DataFrame(
        [{"Weight": k, "Value": v} for k, v in weights.model_dump().items()]
    )
