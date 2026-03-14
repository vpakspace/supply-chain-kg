"""Streamlit entry point for Supply Chain Knowledge Graph UI."""

from __future__ import annotations

import contextlib

import streamlit as st

from supply_chain_kg.config import settings
from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.ui.i18n import get_translator


@st.cache_resource
def get_client() -> GraphClient:
    """Create a cached Neo4j GraphClient instance."""
    return GraphClient(
        uri=settings.neo4j_uri,
        user=settings.neo4j_user,
        password=settings.neo4j_password,
    )


def main() -> None:
    """Main Streamlit application."""
    st.set_page_config(page_title="Supply Chain KG", layout="wide", page_icon="🔗")

    # --- Sidebar ---
    with st.sidebar:
        lang = st.selectbox("Language / Язык", ["en", "ru"], key="lang")
        t = get_translator(lang)

        st.title(t("title"))

        if st.button(t("load_graph"), help=t("load_graph_help")):
            with st.spinner(t("loading")):
                try:
                    client = get_client()

                    # Generate data
                    from supply_chain_kg.data.generator import SupplyChainGenerator

                    gen = SupplyChainGenerator(settings)
                    data = gen.generate_all()

                    # Clear and reload
                    client.clear_database()

                    from supply_chain_kg.graph.loader import load_graph
                    from supply_chain_kg.graph.schema import (
                        create_gds_projection,
                        create_schema,
                        drop_gds_projection,
                    )

                    create_schema(client)
                    result = load_graph(client, data)

                    # Drop existing projection if any, then recreate
                    with contextlib.suppress(Exception):
                        drop_gds_projection(client, "supply-chain")
                    create_gds_projection(client)

                    st.success(f"{t('graph_loaded')} Nodes: {result['nodes']}, Edges: {result['edges']}")
                except Exception as exc:
                    st.error(f"{t('db_not_connected')}\n\n{exc}")

        st.divider()
        st.caption(f"Neo4j: {settings.neo4j_uri}")

    t = get_translator(lang)
    client = get_client()

    # --- Tabs ---
    tab_names = [t("tab_explorer"), t("tab_routes"), t("tab_risk"), t("tab_simulator")]
    tab_explorer, tab_routes, tab_risk, tab_simulator = st.tabs(tab_names)

    from supply_chain_kg.ui.tabs import explorer, risk, routes, simulator

    with tab_explorer:
        explorer.render(client, t)

    with tab_routes:
        routes.render(client, t)

    with tab_risk:
        risk.render(client, t)

    with tab_simulator:
        simulator.render(client, t)


if __name__ == "__main__":
    main()
