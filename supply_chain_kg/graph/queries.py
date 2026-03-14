"""Base Cypher queries for the supply-chain knowledge graph."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient


def get_network_stats(client: GraphClient) -> list[dict]:
    """Return ``[{label, count}]`` for every node label in the graph."""
    query = (
        "MATCH (n) "
        "RETURN labels(n)[0] AS label, count(n) AS count "
        "ORDER BY count DESC"
    )
    return client.execute_read(query)


def get_nodes_by_label(client: GraphClient, label: str, limit: int = 100) -> list[dict]:
    """Return properties of nodes with the given *label*."""
    query = f"MATCH (n:{label}) RETURN properties(n) AS props LIMIT $limit"
    rows = client.execute_read(query, {"limit": limit})
    return [r["props"] for r in rows] if rows and "props" in rows[0] else rows


def get_neighbors(client: GraphClient, node_name: str) -> list[dict]:
    """Return all direct neighbours of the node identified by *node_name*.

    Each result dict contains ``neighbor``, ``rel_type``, and ``props``.
    """
    query = (
        "MATCH (n {name: $name})-[r]-(m) "
        "RETURN m.name AS neighbor, type(r) AS rel_type, "
        "properties(r) AS props"
    )
    return client.execute_read(query, {"name": node_name})


def get_subgraph(
    client: GraphClient,
    node_labels: list[str] | None = None,
    limit: int = 100,
) -> list[dict]:
    """Return edges for visualization.

    If *node_labels* is provided, only edges where **both** endpoints
    carry one of the listed labels are returned.
    """
    if node_labels:
        label_clause = " OR ".join(f"n:{lbl}" for lbl in node_labels)
        target_clause = " OR ".join(f"m:{lbl}" for lbl in node_labels)
        query = (
            f"MATCH (n)-[r]->(m) "
            f"WHERE ({label_clause}) AND ({target_clause}) "
            f"RETURN n.name AS source, m.name AS target, "
            f"type(r) AS type, properties(r) AS props "
            f"LIMIT $limit"
        )
    else:
        query = (
            "MATCH (n)-[r]->(m) "
            "RETURN n.name AS source, m.name AS target, "
            "type(r) AS type, properties(r) AS props "
            "LIMIT $limit"
        )
    return client.execute_read(query, {"limit": limit})


def get_supply_path(
    client: GraphClient,
    source_name: str,
    target_name: str,
) -> dict | None:
    """Return the unweighted shortest path between two nodes (up to 8 hops).

    Returns ``{path_nodes, path_length}`` or ``None`` if no path exists.
    """
    query = (
        "MATCH (a {name: $source}), (b {name: $target}), "
        "p = shortestPath((a)-[*..8]-(b)) "
        "RETURN [n IN nodes(p) | n.name] AS path_nodes, "
        "length(p) AS path_length"
    )
    rows = client.execute_read(query, {"source": source_name, "target": target_name})
    return rows[0] if rows else None
