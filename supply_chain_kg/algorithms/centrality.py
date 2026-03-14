"""Centrality algorithms: PageRank, Betweenness Centrality, SPOF detection."""

from __future__ import annotations

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.models import BottleneckNode, CriticalNode, RiskAssessment


def find_critical_nodes(
    client: GraphClient,
    node_labels: list[str] | None = None,
    top_k: int = 10,
    projection: str = "supply-chain",
) -> list[CriticalNode]:
    """Run GDS PageRank and return top-k nodes sorted by score descending.

    Parameters
    ----------
    client:
        Neo4j graph client.
    node_labels:
        Optional list of labels to filter results.
    top_k:
        Number of top-ranked nodes to return.
    projection:
        Name of the GDS graph projection.
    """
    if node_labels:
        label_list = "[" + ", ".join(f'"{lbl}"' for lbl in node_labels) + "]"
        query = (
            f"CALL gds.pageRank.stream($projection) YIELD nodeId, score "
            f"WITH gds.util.asNode(nodeId) AS n, score "
            f"WHERE any(l IN labels(n) WHERE l IN {label_list}) "
            f"RETURN elementId(n) AS nodeId, labels(n) AS labels, n.name AS name, score "
            f"ORDER BY score DESC LIMIT $top_k"
        )
    else:
        query = (
            "CALL gds.pageRank.stream($projection) YIELD nodeId, score "
            "WITH gds.util.asNode(nodeId) AS n, score "
            "RETURN elementId(n) AS nodeId, labels(n) AS labels, n.name AS name, score "
            "ORDER BY score DESC LIMIT $top_k"
        )

    rows = client.execute_read(query, {"projection": projection, "top_k": top_k})
    return [
        CriticalNode(
            node_id=row["nodeId"],
            label=row["labels"][0],
            name=row["name"],
            pagerank_score=row["score"],
        )
        for row in rows
    ]


def find_bottlenecks(
    client: GraphClient,
    top_k: int = 10,
    projection: str = "supply-chain",
) -> list[BottleneckNode]:
    """Run GDS Betweenness Centrality and return top-k bottleneck nodes.

    Parameters
    ----------
    client:
        Neo4j graph client.
    top_k:
        Number of top-ranked nodes to return.
    projection:
        Name of the GDS graph projection.
    """
    query = (
        "CALL gds.betweenness.stream($projection) YIELD nodeId, score "
        "WITH gds.util.asNode(nodeId) AS n, score "
        "RETURN elementId(n) AS nodeId, labels(n) AS labels, n.name AS name, score "
        "ORDER BY score DESC LIMIT $top_k"
    )
    rows = client.execute_read(query, {"projection": projection, "top_k": top_k})
    return [
        BottleneckNode(
            node_id=row["nodeId"],
            label=row["labels"][0],
            name=row["name"],
            betweenness_score=row["score"],
        )
        for row in rows
    ]


def detect_single_points_of_failure(
    client: GraphClient,
    product_sku: str | None = None,
    top_n: int = 5,
    projection: str = "supply-chain",
) -> list[RiskAssessment]:
    """Detect single points of failure using betweenness centrality.

    Algorithm:
    1. Run betweenness to rank nodes.
    2. Count total stores.
    3. For each top-N bottleneck, count reachable stores WITHOUT that node.
    4. disconnected = total - reachable.
    5. Classify: >20% CRITICAL, >5% WARNING, else OK.

    Parameters
    ----------
    client:
        Neo4j graph client.
    product_sku:
        Optional product SKU to scope the analysis.
    top_n:
        Number of top bottleneck nodes to evaluate.
    projection:
        Name of the GDS graph projection.
    """
    # Step 1: get top bottleneck nodes
    bottlenecks = find_bottlenecks(client, top_k=top_n, projection=projection)
    if not bottlenecks:
        return []

    # Step 2: count total stores
    store_rows = client.execute_read("MATCH (s:Store) RETURN count(s) AS total")
    total_stores = store_rows[0]["total"]

    # Step 3-5: evaluate each bottleneck
    assessments: list[RiskAssessment] = []
    for bn in bottlenecks:
        reachable_query = (
            "MATCH path = (sup:Supplier)-[:SHIPS_TO|FEEDS|DELIVERS_TO*..6]->(st:Store) "
            "WHERE NOT any(n IN nodes(path) WHERE n.name = $excluded_name) "
            "RETURN count(DISTINCT st) AS reachable"
        )
        rows = client.execute_read(reachable_query, {"excluded_name": bn.name})
        reachable = rows[0]["reachable"]
        disconnected = total_stores - reachable

        # Classify severity
        ratio = disconnected / total_stores if total_stores > 0 else 0.0
        if ratio > 0.20:
            severity = "CRITICAL"
        elif ratio > 0.05:
            severity = "WARNING"
        else:
            severity = "OK"

        assessments.append(
            RiskAssessment(
                node_id=bn.node_id,
                label=bn.label,
                name=bn.name,
                betweenness_score=bn.betweenness_score,
                stores_disconnected=disconnected,
                total_stores=total_stores,
                severity=severity,
            )
        )

    return assessments
