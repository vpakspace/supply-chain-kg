"""Simulator tab: what-if scenario analysis with before/after comparison."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient


def _init_state() -> None:
    """Initialize session state for scenarios."""
    if "scenarios" not in st.session_state:
        st.session_state.scenarios = []
    if "sim_results" not in st.session_state:
        st.session_state.sim_results = []


def render(client: GraphClient, t: Callable[[str], str]) -> None:
    """Render the Simulator tab."""
    _init_state()

    scenario_types = [t("remove_node"), t("remove_edge"), t("modify_weight"), t("add_node")]
    selected = st.selectbox(t("scenario_type"), scenario_types, key="sim_type")

    from supply_chain_kg.models import (
        AddNode,
        ModifyWeight,
        RemoveEdge,
        RemoveNode,
    )

    modification = None
    scenario_name = ""

    if selected == t("remove_node"):
        node_name = st.text_input(t("node_name_input"), key="sim_rm_node")
        if node_name:
            # Look up node id by name
            scenario_name = f"Remove: {node_name}"
            try:
                rows = client.execute_read(
                    "MATCH (n {name: $name}) RETURN elementId(n) AS nid LIMIT 1",
                    {"name": node_name},
                )
                if rows:
                    modification = RemoveNode(node_id=rows[0]["nid"])
                else:
                    st.warning(f"Node '{node_name}' not found.")
            except Exception as exc:
                st.error(f"Error: {exc}")

    elif selected == t("remove_edge"):
        col1, col2 = st.columns(2)
        with col1:
            src_name = st.text_input(t("source_id"), key="sim_rm_src")
        with col2:
            tgt_name = st.text_input(t("target_id"), key="sim_rm_tgt")
        if src_name and tgt_name:
            scenario_name = f"Remove edge: {src_name} -> {tgt_name}"
            try:
                rows = client.execute_read(
                    "MATCH (a {name: $src})-[r]->(b {name: $tgt}) "
                    "RETURN elementId(a) AS src_id, elementId(b) AS tgt_id LIMIT 1",
                    {"src": src_name, "tgt": tgt_name},
                )
                if rows:
                    modification = RemoveEdge(source_id=rows[0]["src_id"], target_id=rows[0]["tgt_id"])
                else:
                    st.warning(f"Edge '{src_name}' -> '{tgt_name}' not found.")
            except Exception as exc:
                st.error(f"Error: {exc}")

    elif selected == t("modify_weight"):
        rel_types = ["SHIPS_TO", "FEEDS", "DELIVERS_TO", "DEPENDS_ON", "BACKUP_FOR"]
        weight_props = ["cost", "transit_days", "distance_km", "carbon"]

        col1, col2 = st.columns(2)
        with col1:
            rel_type = st.selectbox(t("rel_type"), rel_types, key="sim_mw_rel")
        with col2:
            weight_prop = st.selectbox(t("weight_property"), weight_props, key="sim_mw_weight")

        factor = st.slider(t("factor"), min_value=0.5, max_value=3.0, value=1.5, step=0.1, key="sim_mw_factor")
        scenario_name = f"Modify {rel_type}.{weight_prop} x{factor}"
        modification = ModifyWeight(
            edge_filter={"type": rel_type},
            weight=weight_prop,
            factor=factor,
        )

    elif selected == t("add_node"):
        col1, col2 = st.columns(2)
        with col1:
            label = st.selectbox(t("node_label"), ["Supplier", "Warehouse", "Store", "Carrier"], key="sim_an_label")
            name = st.text_input(t("node_name_input"), value="NewNode-1", key="sim_an_name")
        with col2:
            lat = st.number_input(t("latitude"), value=40.0, key="sim_an_lat")
            lon = st.number_input(t("longitude"), value=-74.0, key="sim_an_lon")

        capacity = st.number_input(t("capacity"), min_value=1, value=1000, key="sim_an_cap")
        if name:
            scenario_name = f"Add {label}: {name}"
            modification = AddNode(
                label=label,
                properties={"name": name, "latitude": lat, "longitude": lon, "capacity": capacity},
            )

    # --- Run simulation ---
    if st.button(t("run_simulation"), key="btn_run_sim"):
        if modification is None:
            st.warning("Please fill in the scenario parameters.")
        else:
            try:
                from supply_chain_kg.algorithms.simulation import create_scenario, run_scenario

                scenario = create_scenario(scenario_name, [modification])
                with st.spinner("Running simulation..."):
                    result = run_scenario(client, scenario)

                # Store in session state
                st.session_state.scenarios.append(scenario)
                st.session_state.sim_results.append(result)

                # Display result
                st.subheader(t("simulation_result"))
                import pandas as pd

                rows = []
                for key in result.baseline_metrics:
                    rows.append({
                        t("metric"): key,
                        t("baseline"): round(result.baseline_metrics[key], 2),
                        t("scenario"): round(result.scenario_metrics[key], 2),
                        t("delta"): round(result.deltas[key], 2),
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            except Exception as exc:
                st.error(f"Simulation error: {exc}")

    st.divider()

    # --- Saved scenarios ---
    st.subheader(t("saved_scenarios"))
    if not st.session_state.sim_results:
        st.info(t("no_scenarios"))
    else:
        for i, res in enumerate(st.session_state.sim_results):
            with st.expander(f"{i + 1}. {res.scenario_name}"):
                import pandas as pd

                rows = []
                for key in res.baseline_metrics:
                    rows.append({
                        t("metric"): key,
                        t("baseline"): round(res.baseline_metrics[key], 2),
                        t("scenario"): round(res.scenario_metrics[key], 2),
                        t("delta"): round(res.deltas[key], 2),
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # --- Compare scenarios ---
    col1, col2 = st.columns(2)
    with col1:
        if st.button(t("compare_scenarios"), key="btn_compare_sc", disabled=len(st.session_state.scenarios) < 2):
            try:
                from supply_chain_kg.algorithms.simulation import compare_scenarios

                with st.spinner("Comparing..."):
                    matrix = compare_scenarios(client, st.session_state.scenarios)

                if matrix.scenario_names:
                    import pandas as pd

                    data = {t("scenario"): matrix.scenario_names}
                    for metric in matrix.metrics:
                        data[metric] = [round(row.get(metric, 0), 2) for row in matrix.values]
                    st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
            except Exception as exc:
                st.error(f"Comparison error: {exc}")

    with col2:
        if st.button(t("clear_scenarios"), key="btn_clear_sc"):
            st.session_state.scenarios = []
            st.session_state.sim_results = []
            st.rerun()
