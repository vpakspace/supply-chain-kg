"""Graph simulation engine: what-if scenario analysis for supply chain networks.

Supports removing nodes/edges, adding nodes, modifying edge weights,
and comparing multiple scenarios against a baseline.
"""

from __future__ import annotations

import uuid
from typing import Any

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.models import (
    AddNode,
    ComparisonMatrix,
    Modification,
    ModifyWeight,
    RemoveEdge,
    RemoveNode,
    Scenario,
    SimulationResult,
)


def create_scenario(name: str, modifications: list[Modification]) -> Scenario:
    """Simple factory for creating a named scenario."""
    return Scenario(name=name, modifications=modifications)


def _apply_modifications(
    client: GraphClient,
    scenario: Scenario,
    scenario_id: str,
) -> dict[str, Any]:
    """Apply modifications tagged with *scenario_id*.  Returns a snapshot for rollback.

    - ``RemoveNode``: flags the node with ``_scenario_id`` and ``_removed = true``.
    - ``RemoveEdge``: flags the relationship similarly.
    - ``AddNode``: creates a new node (and optional edges) with ``_scenario_id``.
    - ``ModifyWeight``: saves originals, scales the weight, tags with ``_scenario_id``.
    """
    snapshot: dict[str, Any] = {"modified_weights": []}

    for mod in scenario.modifications:
        if isinstance(mod, RemoveNode):
            client.execute_write(
                "MATCH (n) WHERE elementId(n) = $nid "
                "SET n._scenario_id = $sid, n._removed = true",
                {"nid": mod.node_id, "sid": scenario_id},
            )

        elif isinstance(mod, RemoveEdge):
            client.execute_write(
                "MATCH (a)-[r]->(b) "
                "WHERE elementId(a) = $src AND elementId(b) = $tgt "
                "SET r._scenario_id = $sid, r._removed = true",
                {"src": mod.source_id, "tgt": mod.target_id, "sid": scenario_id},
            )

        elif isinstance(mod, AddNode):
            # Create the node with _scenario_id tag
            props = {**mod.properties, "_scenario_id": scenario_id}
            prop_str = ", ".join(f"{k}: ${k}" for k in props)
            client.execute_write(
                f"CREATE (n:{mod.label} {{{prop_str}}})",
                props,
            )
            # Create edges to existing nodes
            for target_id, rel_type, rel_props in mod.connect_to:
                edge_props = {**rel_props, "_scenario_id": scenario_id}
                ep_str = ", ".join(f"{k}: $ep_{k}" for k in edge_props)
                params = {f"ep_{k}": v for k, v in edge_props.items()}
                params["node_name"] = mod.properties.get("name", "")
                params["tgt"] = target_id
                client.execute_write(
                    f"MATCH (a:{mod.label} {{name: $node_name}}), (b) "
                    f"WHERE elementId(b) = $tgt "
                    f"CREATE (a)-[:{rel_type} {{{ep_str}}}]->(b)",
                    params,
                )

        elif isinstance(mod, ModifyWeight):
            # Read current weights
            filter_clauses = " AND ".join(
                f"r.{k} = ${k}" for k in mod.edge_filter if k != "type"
            )
            rel_type = mod.edge_filter.get("type", "")
            type_match = f":{rel_type}" if rel_type else ""
            where = f"WHERE {filter_clauses}" if filter_clauses else ""

            rows = client.execute_read(
                f"MATCH ()-[r{type_match}]->() {where} "
                f"RETURN elementId(r) AS id, r.{mod.weight} AS original",
                {k: v for k, v in mod.edge_filter.items() if k != "type"},
            )

            for row in rows:
                snapshot["modified_weights"].append(
                    {"id": row["id"], "weight": mod.weight, "original": row["original"]}
                )

            # Apply factor
            client.execute_write(
                f"MATCH ()-[r{type_match}]->() {where} "
                f"SET r.{mod.weight} = r.{mod.weight} * $factor, "
                f"r._scenario_id = $sid",
                {
                    **{k: v for k, v in mod.edge_filter.items() if k != "type"},
                    "factor": mod.factor,
                    "sid": scenario_id,
                },
            )

    return snapshot


def _collect_metrics(client: GraphClient) -> dict[str, float]:
    """Collect network metrics from the current graph state.

    Metrics:
    - ``total_stores``: count of Store nodes
    - ``reachable_stores``: stores reachable from any Supplier (excluding _removed)
    - ``avg_path_cost``: average cost on DELIVERS_TO edges (excluding _removed)
    - ``coverage_pct``: reachable / total * 100
    """
    rows_total = client.execute_read(
        "MATCH (s:Store) WHERE s._removed IS NULL RETURN count(s) AS total_stores"
    )
    total_stores = rows_total[0]["total_stores"]

    rows_reach = client.execute_read(
        "MATCH (sup:Supplier) WHERE sup._removed IS NULL "
        "MATCH (sup)-[:SHIPS_TO|FEEDS|DELIVERS_TO*]->(st:Store) "
        "WHERE st._removed IS NULL "
        "RETURN count(DISTINCT st) AS reachable_stores"
    )
    reachable_stores = rows_reach[0]["reachable_stores"]

    rows_cost = client.execute_read(
        "MATCH ()-[r:DELIVERS_TO]->() WHERE r._removed IS NULL "
        "RETURN avg(r.cost) AS avg_path_cost"
    )
    avg_path_cost = rows_cost[0]["avg_path_cost"] or 0.0

    coverage_pct = (reachable_stores / total_stores * 100) if total_stores > 0 else 0.0

    return {
        "total_stores": total_stores,
        "reachable_stores": reachable_stores,
        "avg_path_cost": avg_path_cost,
        "coverage_pct": coverage_pct,
    }


def _cleanup_scenario(
    client: GraphClient,
    scenario_id: str,
    snapshot: dict[str, Any] | None = None,
) -> None:
    """Roll back a scenario.  **Order matters**:

    1. Restore tags on existing nodes (flagged ``_removed``).
    2. Restore tags on existing edges (flagged ``_removed``).
    3. Delete nodes that were *added* (they still carry ``_scenario_id``).
    4. Restore modified weights from snapshot.
    """
    # 1. Restore existing nodes
    client.execute_write(
        "MATCH (n) WHERE n._removed = true AND n._scenario_id = $sid "
        "REMOVE n._scenario_id, n._removed",
        {"sid": scenario_id},
    )

    # 2. Restore existing edges
    client.execute_write(
        "MATCH ()-[r]->() WHERE r._removed IS NOT NULL AND r._scenario_id = $sid "
        "REMOVE r._scenario_id, r._removed",
        {"sid": scenario_id},
    )

    # 3. Delete added nodes (still have _scenario_id after step 1)
    client.execute_write(
        "MATCH (n) WHERE n._scenario_id = $sid DETACH DELETE n",
        {"sid": scenario_id},
    )

    # 4. Restore modified weights
    if snapshot and snapshot.get("modified_weights"):
        for entry in snapshot["modified_weights"]:
            client.execute_write(
                f"MATCH ()-[r]->() WHERE elementId(r) = $rid "
                f"SET r.{entry['weight']} = $original "
                f"REMOVE r._scenario_id",
                {"rid": entry["id"], "original": entry["original"]},
            )


def run_scenario(client: GraphClient, scenario: Scenario) -> SimulationResult:
    """Run a single scenario against the current graph baseline.

    1. Collect baseline metrics.
    2. Apply modifications (get snapshot for rollback).
    3. Collect scenario metrics.
    4. Cleanup (restore graph).
    5. Return result with deltas.
    """
    scenario_id = str(uuid.uuid4())

    baseline = _collect_metrics(client)
    snapshot = _apply_modifications(client, scenario, scenario_id)
    scenario_metrics = _collect_metrics(client)
    _cleanup_scenario(client, scenario_id, snapshot)

    deltas = {
        key: scenario_metrics[key] - baseline[key] for key in baseline
    }

    return SimulationResult(
        scenario_name=scenario.name,
        baseline_metrics=baseline,
        scenario_metrics=scenario_metrics,
        deltas=deltas,
    )


def compare_scenarios(
    client: GraphClient,
    scenarios: list[Scenario],
) -> ComparisonMatrix:
    """Run each scenario sequentially and collect results into a comparison matrix."""
    results: list[SimulationResult] = []
    for scenario in scenarios:
        results.append(run_scenario(client, scenario))

    if not results:
        return ComparisonMatrix(scenario_names=[], metrics=[], values=[])

    metrics = list(results[0].deltas.keys())

    return ComparisonMatrix(
        scenario_names=[r.scenario_name for r in results],
        metrics=metrics,
        values=[r.deltas for r in results],
    )
