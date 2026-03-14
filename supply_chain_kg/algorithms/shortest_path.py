"""Shortest-path algorithms using Neo4j GDS (Dijkstra, Yen's K-shortest)."""

from __future__ import annotations

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.models import ComparisonResult, PathResult

_DEFAULT_WEIGHTS = ["cost", "transit_days", "carbon"]


def _record_to_path_result(record: dict) -> PathResult:
    """Convert a GDS stream record to a PathResult.

    For v1.0 single-weight optimisation, all metric fields are set to
    the totalCost value returned by GDS (the optimised weight).
    """
    total = record["totalCost"]
    return PathResult(
        nodes=record["nodeNames"],
        total_cost=total,
        total_distance=total,
        total_time=int(total),
        total_carbon=total,
    )


def find_shortest_path(
    client: GraphClient,
    source: str,
    target: str,
    weight: str = "cost",
    projection: str = "supply-chain",
) -> PathResult | None:
    """Run GDS Dijkstra shortest path.

    Returns a *PathResult* or *None* if the target is unreachable from source.
    """
    query = (
        "MATCH (s {name: $source}), (t {name: $target}) "
        "CALL gds.shortestPath.dijkstra.stream($projection, "
        "{sourceNode: s, targetNode: t, "
        f"relationshipWeightProperty: '{weight}'"
        "}) "
        "YIELD totalCost, path "
        "RETURN totalCost, [n IN nodes(path) | n.name] AS nodeNames"
    )
    records = client.execute_read(query, {"source": source, "target": target, "projection": projection})
    if not records:
        return None
    return _record_to_path_result(records[0])


def find_k_shortest_paths(
    client: GraphClient,
    source: str,
    target: str,
    k: int = 3,
    weight: str = "cost",
    projection: str = "supply-chain",
) -> list[PathResult]:
    """Run GDS Yen's K-shortest paths.

    Returns a list of *PathResult* sorted by ascending cost.
    Empty list if unreachable.
    """
    query = (
        "MATCH (s {name: $source}), (t {name: $target}) "
        "CALL gds.shortestPath.yens.stream($projection, "
        "{sourceNode: s, targetNode: t, "
        f"relationshipWeightProperty: '{weight}', "
        "k: $k}) "
        "YIELD totalCost, path "
        "RETURN totalCost, [n IN nodes(path) | n.name] AS nodeNames "
        "ORDER BY totalCost"
    )
    records = client.execute_read(
        query, {"source": source, "target": target, "projection": projection, "k": k}
    )
    return [_record_to_path_result(r) for r in records]


def compare_routes(
    client: GraphClient,
    source: str,
    target: str,
    weights: list[str] | None = None,
    projection: str = "supply-chain",
) -> ComparisonResult:
    """Run Dijkstra for each weight metric and return a trade-off comparison.

    Unreachable routes are omitted from the result dict.
    Default weights: cost, transit_days, carbon.
    """
    if weights is None:
        weights = list(_DEFAULT_WEIGHTS)

    routes: dict[str, PathResult] = {}
    for w in weights:
        result = find_shortest_path(client, source, target, weight=w, projection=projection)
        if result is not None:
            routes[w] = result

    return ComparisonResult(source=source, target=target, routes=routes)
