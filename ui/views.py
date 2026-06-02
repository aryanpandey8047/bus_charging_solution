"""Streamlit view sections. Each is a pure function over a ScheduleResult."""
from __future__ import annotations

import streamlit as st

from core.models import Scenario, ScheduleResult
from ui.renderers import (
    metrics_table,
    per_bus_summary_df,
    per_bus_timeline_df,
    per_station_queue_df,
    scenario_buses_df,
    scenario_stations_df,
    weights_table,
)


def render_scenario_input(scenario: Scenario) -> None:
    st.subheader("Scenario input")
    st.markdown(f"**{scenario.name}** — {scenario.description}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Stations**")
        st.dataframe(scenario_stations_df(scenario), use_container_width=True, hide_index=True)
    with c2:
        st.markdown("**Weights**")
        st.dataframe(weights_table(scenario.weights), use_container_width=True, hide_index=True)
    st.markdown("**Buses**")
    st.dataframe(scenario_buses_df(scenario), use_container_width=True, hide_index=True)


def render_metrics(result: ScheduleResult) -> None:
    st.subheader("Network metrics")
    st.dataframe(metrics_table(result), use_container_width=True, hide_index=True)


def render_per_bus(result: ScheduleResult) -> None:
    st.subheader("Per-bus timetable")
    st.dataframe(per_bus_summary_df(result.timelines), use_container_width=True, hide_index=True)
    bus_ids = [t.bus_id for t in result.timelines]
    selected = st.selectbox("Inspect a bus in detail", bus_ids)
    timeline = next(t for t in result.timelines if t.bus_id == selected)
    st.markdown(f"**Plan for {selected}** — stations: {' → '.join(timeline.stations_used) or 'no charging needed'}")
    st.dataframe(per_bus_timeline_df(timeline), use_container_width=True, hide_index=True)


def render_per_station(result: ScheduleResult) -> None:
    st.subheader("Per-station queue")
    for q in result.station_queues:
        with st.expander(f"Station {q.station_id.replace('st_', '')} — {len(q.events)} charging events", expanded=True):
            st.dataframe(per_station_queue_df(q), use_container_width=True, hide_index=True)
