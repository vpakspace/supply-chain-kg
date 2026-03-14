"""Risk Analysis tab: PageRank, Betweenness, Single Points of Failure."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient

_SEVERITY_COLORS = {
    "CRITICAL": "#FF4444",
    "WARNING": "#FFA500",
    "OK": "#44BB44",
}


def render(client: GraphClient, t: Callable[[str], str]) -> None:
    """Render the Risk Analysis tab."""

    # --- PageRank: critical nodes ---
    st.subheader(t("pagerank_section"))
    try:
        from supply_chain_kg.algorithms.centrality import find_critical_nodes

        with st.spinner("Running PageRank..."):
            critical = find_critical_nodes(client, top_k=10)
        if critical:
            import pandas as pd

            df = pd.DataFrame([
                {
                    t("node_name"): n.name,
                    t("label"): n.label,
                    t("score"): round(n.pagerank_score, 6),
                }
                for n in critical
            ])
            st.bar_chart(df, x=t("node_name"), y=t("score"))
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No PageRank data available. Ensure GDS projection exists.")
    except Exception as exc:
        st.warning(f"{t('db_not_connected')}\n\n{exc}")
        return

    st.divider()

    # --- Betweenness: bottleneck nodes ---
    st.subheader(t("betweenness_section"))
    try:
        from supply_chain_kg.algorithms.centrality import find_bottlenecks

        with st.spinner("Running Betweenness Centrality..."):
            bottlenecks = find_bottlenecks(client, top_k=10)
        if bottlenecks:
            import pandas as pd

            df = pd.DataFrame([
                {
                    t("node_name"): n.name,
                    t("label"): n.label,
                    t("score"): round(n.betweenness_score, 4),
                }
                for n in bottlenecks
            ])
            st.bar_chart(df, x=t("node_name"), y=t("score"))
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No betweenness data available.")
    except Exception as exc:
        st.warning(f"Betweenness error: {exc}")

    st.divider()

    # --- Single Points of Failure ---
    st.subheader(t("spof_section"))
    try:
        from supply_chain_kg.algorithms.centrality import detect_single_points_of_failure

        with st.spinner("Detecting single points of failure..."):
            spofs = detect_single_points_of_failure(client, top_n=5)
        if spofs:
            rows_html: list[str] = []
            for s in spofs:
                color = _SEVERITY_COLORS.get(s.severity, "#999999")
                rows_html.append(
                    f"<tr>"
                    f"<td>{s.name}</td>"
                    f"<td>{s.label}</td>"
                    f"<td>{round(s.betweenness_score, 4)}</td>"
                    f"<td>{s.stores_disconnected}/{s.total_stores}</td>"
                    f"<td style='color:{color};font-weight:bold'>{s.severity}</td>"
                    f"</tr>"
                )
            html = (
                "<table style='width:100%;border-collapse:collapse'>"
                "<tr style='border-bottom:2px solid #ddd'>"
                f"<th>{t('node_name')}</th><th>{t('label')}</th>"
                f"<th>{t('score')}</th><th>{t('stores_disconnected')}</th>"
                f"<th>{t('severity')}</th></tr>"
                + "".join(rows_html)
                + "</table>"
            )
            st.markdown(html, unsafe_allow_html=True)
        else:
            st.info("No SPOF data available.")
    except Exception as exc:
        st.warning(f"SPOF error: {exc}")
