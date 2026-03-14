"""Graph layer: Neo4j client wrapper and schema management."""

from supply_chain_kg.graph.client import GraphClient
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
]
