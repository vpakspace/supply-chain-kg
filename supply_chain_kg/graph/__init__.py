"""Graph layer: Neo4j client wrapper, schema, loader, and queries."""

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.graph.loader import load_edges, load_graph, load_nodes
from supply_chain_kg.graph.queries import (
    get_neighbors,
    get_network_stats,
    get_nodes_by_label,
    get_subgraph,
    get_supply_path,
)
from supply_chain_kg.graph.schema import (
    CONSTRAINTS,
    INDEXES,
    create_gds_projection,
    create_schema,
    drop_gds_projection,
)

__all__ = [
    "GraphClient",
    "CONSTRAINTS",
    "INDEXES",
    "create_schema",
    "create_gds_projection",
    "drop_gds_projection",
    "load_edges",
    "load_graph",
    "load_nodes",
    "get_neighbors",
    "get_network_stats",
    "get_nodes_by_label",
    "get_subgraph",
    "get_supply_path",
]
