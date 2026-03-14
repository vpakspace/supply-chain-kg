"""Schema definitions: constraints, indexes, and GDS projections."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient


# ---------------------------------------------------------------------------
# Uniqueness constraints for all 7 node types
# ---------------------------------------------------------------------------
CONSTRAINTS: list[str] = [
    "CREATE CONSTRAINT region_name IF NOT EXISTS FOR (n:Region) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT supplier_name IF NOT EXISTS FOR (n:Supplier) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT product_sku IF NOT EXISTS FOR (n:Product) REQUIRE n.sku IS UNIQUE",
    "CREATE CONSTRAINT warehouse_name IF NOT EXISTS FOR (n:Warehouse) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT dc_name IF NOT EXISTS FOR (n:DistributionCenter) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT store_name IF NOT EXISTS FOR (n:Store) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT carrier_name IF NOT EXISTS FOR (n:Carrier) REQUIRE n.name IS UNIQUE",
]

# ---------------------------------------------------------------------------
# Indexes for frequently filtered properties
# ---------------------------------------------------------------------------
INDEXES: list[str] = [
    "CREATE INDEX supplier_tier IF NOT EXISTS FOR (n:Supplier) ON (n.tier)",
    "CREATE INDEX product_category IF NOT EXISTS FOR (n:Product) ON (n.category)",
    "CREATE INDEX supplier_risk IF NOT EXISTS FOR (n:Supplier) ON (n.risk_level)",
]


def create_schema(client: GraphClient) -> None:
    """Apply all constraints and indexes to the database."""
    for cypher in CONSTRAINTS:
        client.execute_write(cypher)
    for cypher in INDEXES:
        client.execute_write(cypher)


def create_gds_projection(
    client: GraphClient,
    name: str = "supply-chain",
) -> None:
    """Create a GDS named graph projection for supply chain analysis.

    Includes logistics node types and relationship types with
    numeric weight properties for algorithm use.
    """
    query = """
    CALL gds.graph.project(
        $name,
        ['Supplier', 'Warehouse', 'DistributionCenter', 'Store', 'Carrier'],
        {
            SHIPS_TO:      {properties: ['cost', 'transit_days', 'distance_km', 'carbon']},
            FEEDS:         {properties: ['cost', 'transit_days', 'distance_km', 'carbon']},
            DELIVERS_TO:   {properties: ['cost', 'transit_days', 'distance_km', 'carbon']},
            DEPENDS_ON:    {properties: ['cost', 'transit_days', 'distance_km', 'carbon']},
            BACKUP_FOR:    {properties: ['cost', 'transit_days', 'distance_km', 'carbon']}
        }
    )
    """
    client.execute_write(query, {"name": name})


def drop_gds_projection(client: GraphClient, name: str) -> None:
    """Drop a GDS named graph projection."""
    client.execute_write(
        "CALL gds.graph.drop($name)",
        {"name": name},
    )
