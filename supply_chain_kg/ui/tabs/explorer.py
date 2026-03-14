"""Explorer tab: network stats, PyVis graph visualization, top suppliers."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from typing import TYPE_CHECKING

import streamlit as st
import streamlit.components.v1 as components

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient


def _render_pyvis(edges: list[dict]) -> str:
    """Build a PyVis network from edge dicts and return the HTML string."""
    from pyvis.network import Network

    net = Network(height="500px", width="100%", directed=True, bgcolor="#ffffff")
    net.barnes_hut(gravity=-5000, central_gravity=0.3, spring_length=150)

    # Color palette per label prefix
    colors = {
        "Supplier": "#FF6B6B",
        "Warehouse": "#4ECDC4",
        "DC": "#45B7D1",
        "DistributionCenter": "#45B7D1",
        "Store": "#96CEB4",
        "Carrier": "#FFEAA7",
        "Region": "#DDA0DD",
        "Product": "#FFA07A",
    }

    added_nodes: set[str] = set()
    for edge in edges:
        src = edge.get("source", "")
        tgt = edge.get("target", "")
        rel = edge.get("type", "")

        for node_name in (src, tgt):
            if node_name and node_name not in added_nodes:
                # Guess color from name prefix
                color = "#97C2FC"
                for prefix, c in colors.items():
                    if node_name.startswith(prefix[:3]):
                        color = c
                        break
                net.add_node(node_name, label=node_name, color=color, title=node_name)
                added_nodes.add(node_name)

        if src and tgt:
            props = edge.get("props", {})
            title = f"{rel}"
            if props:
                title += "\n" + "\n".join(f"  {k}: {v}" for k, v in props.items() if not str(k).startswith("_"))
            net.add_edge(src, tgt, title=title, label=rel, font={"size": 8})

    with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False) as f:
        net.save_graph(f.name)
        f.seek(0)
        return open(f.name).read()


def render(client: GraphClient, t: Callable[[str], str]) -> None:
    """Render the Explorer tab."""

    # --- Network statistics ---
    st.subheader(t("network_stats"))
    try:
        from supply_chain_kg.graph.queries import get_network_stats

        stats = get_network_stats(client)
        if stats:
            import pandas as pd

            df = pd.DataFrame(stats)
            df.columns = [t("label"), t("count")]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No data in graph. Use 'Load Graph' in the sidebar.")
    except Exception as exc:
        st.warning(f"{t('db_not_connected')}\n\n{exc}")
        return

    # --- Graph visualization ---
    st.subheader(t("graph_visualization"))
    try:
        from supply_chain_kg.graph.queries import get_subgraph

        with st.spinner("Building graph..."):
            edges = get_subgraph(client, limit=200)
        if edges:
            html = _render_pyvis(edges)
            components.html(html, height=520, scrolling=True)
        else:
            st.info("No edges found.")
    except Exception as exc:
        st.warning(f"Visualization error: {exc}")

    # --- Top-10 suppliers ---
    st.subheader(t("top_suppliers"))
    try:
        from supply_chain_kg.graph.queries import get_nodes_by_label

        suppliers = get_nodes_by_label(client, "Supplier", limit=100)
        if suppliers:
            import pandas as pd

            sorted_suppliers = sorted(suppliers, key=lambda s: s.get("quality_score", 0), reverse=True)[:10]
            df = pd.DataFrame(sorted_suppliers)
            display_cols = [c for c in ["name", "tier", "quality_score", "financial_health", "lead_time_days"] if c in df.columns]
            if display_cols:
                st.dataframe(df[display_cols], use_container_width=True, hide_index=True)
            else:
                st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No suppliers found.")
    except Exception as exc:
        st.warning(f"Error loading suppliers: {exc}")
