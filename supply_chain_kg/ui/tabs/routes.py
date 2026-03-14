"""Routes tab: shortest path, K-shortest paths, weight comparison."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient


def _get_node_names(client: GraphClient, labels: list[str]) -> list[str]:
    """Fetch node names for given labels."""
    from supply_chain_kg.graph.queries import get_nodes_by_label

    names: list[str] = []
    for label in labels:
        nodes = get_nodes_by_label(client, label, limit=500)
        for n in nodes:
            name = n.get("name", "")
            if name:
                names.append(name)
    return sorted(names)


def render(client: GraphClient, t: Callable[[str], str]) -> None:
    """Render the Routes tab."""

    try:
        source_names = _get_node_names(client, ["Supplier"])
        target_names = _get_node_names(client, ["Store"])
    except Exception as exc:
        st.warning(f"{t('db_not_connected')}\n\n{exc}")
        return

    if not source_names or not target_names:
        st.info("No Supplier or Store nodes found. Load the graph first.")
        return

    col1, col2 = st.columns(2)
    with col1:
        source = st.selectbox(t("source_node"), source_names, key="route_source")
    with col2:
        target = st.selectbox(t("target_node"), target_names, key="route_target")

    weight = st.radio(
        t("weight"),
        ["cost", "transit_days", "distance_km", "carbon"],
        horizontal=True,
        key="route_weight",
    )

    # --- Find single route ---
    if st.button(t("find_route"), key="btn_find_route"):
        try:
            from supply_chain_kg.algorithms.shortest_path import find_shortest_path

            with st.spinner("Calculating..."):
                result = find_shortest_path(client, source, target, weight=weight)
            if result is None:
                st.warning(t("no_path_found"))
            else:
                st.subheader(t("route_result"))
                st.write(f"**{t('nodes_in_path')}:** {' -> '.join(result.nodes)}")
                import pandas as pd

                metrics = {
                    t("total_cost"): [result.total_cost],
                    "Distance": [result.total_distance],
                    "Time (days)": [result.total_time],
                    "Carbon": [result.total_carbon],
                }
                st.dataframe(pd.DataFrame(metrics), use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Error: {exc}")

    st.divider()

    # --- Compare all weights ---
    if st.button(t("compare_weights"), key="btn_compare"):
        try:
            from supply_chain_kg.algorithms.shortest_path import compare_routes

            with st.spinner("Comparing routes..."):
                comparison = compare_routes(client, source, target)
            if not comparison.routes:
                st.warning(t("no_path_found"))
            else:
                st.subheader(t("trade_off_table"))
                import pandas as pd

                rows = []
                for w_name, path_result in comparison.routes.items():
                    rows.append({
                        t("weight"): w_name,
                        t("nodes_in_path"): " -> ".join(path_result.nodes),
                        t("total_cost"): round(path_result.total_cost, 2),
                        "Hops": len(path_result.nodes) - 1,
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Error: {exc}")

    st.divider()

    # --- K shortest paths ---
    k = st.slider("K", min_value=1, max_value=5, value=3, key="k_slider")
    if st.button(t("k_routes"), key="btn_k_routes"):
        try:
            from supply_chain_kg.algorithms.shortest_path import find_k_shortest_paths

            with st.spinner("Calculating K paths..."):
                paths = find_k_shortest_paths(client, source, target, k=k, weight=weight)
            if not paths:
                st.warning(t("no_path_found"))
            else:
                import pandas as pd

                rows = []
                for i, p in enumerate(paths, 1):
                    rows.append({
                        "#": i,
                        t("nodes_in_path"): " -> ".join(p.nodes),
                        t("total_cost"): round(p.total_cost, 2),
                        "Hops": len(p.nodes) - 1,
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Error: {exc}")
