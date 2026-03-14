"""Load nodes and edges into Neo4j via GraphClient."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from supply_chain_kg.graph.client import GraphClient


def load_nodes(client: GraphClient, nodes: list[dict]) -> int:
    """Load nodes into Neo4j using MERGE on name.

    Each node dict must have a ``label`` key; remaining keys become
    node properties.  Returns the number of nodes processed.
    """
    for node in nodes:
        props = {k: v for k, v in node.items() if k != "label"}
        label = node["label"]
        query = (
            f"MERGE (n:{label} {{name: $name}}) "
            f"SET n += $props"
        )
        client.execute_write(query, {"name": props["name"], "props": props})
    return len(nodes)


def load_edges(client: GraphClient, edges: list[dict]) -> int:
    """Load edges into Neo4j using MERGE between source and target nodes.

    Each edge dict must have ``type``, ``source``, and ``target`` keys;
    remaining keys become relationship properties.  Returns the number
    of edges processed.
    """
    for edge in edges:
        props = {k: v for k, v in edge.items() if k not in ("type", "source", "target")}
        rel_type = edge["type"]
        query = (
            f"MATCH (a {{name: $source}}), (b {{name: $target}}) "
            f"MERGE (a)-[r:{rel_type}]->(b) "
            f"SET r += $props"
        )
        client.execute_write(query, {
            "source": edge["source"],
            "target": edge["target"],
            "props": props,
        })
    return len(edges)


def load_graph(client: GraphClient, data: dict) -> dict[str, int]:
    """Load a full graph (nodes + edges) and return a summary.

    *data* must contain ``"nodes"`` and ``"edges"`` lists.
    Returns ``{"nodes": <count>, "edges": <count>}``.
    """
    node_count = load_nodes(client, data.get("nodes", []))
    edge_count = load_edges(client, data.get("edges", []))
    return {"nodes": node_count, "edges": edge_count}
