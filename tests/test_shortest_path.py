"""Tests for shortest-path algorithms (Dijkstra, Yen's K-shortest, route comparison)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from supply_chain_kg.algorithms.shortest_path import (
    compare_routes,
    find_k_shortest_paths,
    find_shortest_path,
)
from supply_chain_kg.models import ComparisonResult, PathResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_client() -> MagicMock:
    """Return a MagicMock standing in for GraphClient."""
    return MagicMock()


def _dijkstra_record(nodes: list[str], total_cost: float) -> dict:
    """Build a record dict matching the expected GDS Dijkstra stream output."""
    return {"nodeNames": nodes, "totalCost": total_cost}


# ---------------------------------------------------------------------------
# find_shortest_path (Dijkstra)
# ---------------------------------------------------------------------------

class TestDijkstra:
    def test_dijkstra_returns_path_result(self) -> None:
        client = _make_client()
        client.execute_read.return_value = [
            _dijkstra_record(["SupplierA", "WarehouseB", "StoreC"], 42.5),
        ]

        result = find_shortest_path(client, "SupplierA", "StoreC", weight="cost")

        assert result is not None
        assert isinstance(result, PathResult)
        assert result.nodes == ["SupplierA", "WarehouseB", "StoreC"]
        assert result.total_cost == 42.5
        # Single-weight optimisation: all metrics equal totalCost for v1.0
        assert result.total_distance == 42.5
        assert result.total_time == 42
        assert result.total_carbon == 42.5

    def test_dijkstra_unreachable(self) -> None:
        client = _make_client()
        client.execute_read.return_value = []

        result = find_shortest_path(client, "A", "Z")

        assert result is None

    def test_dijkstra_by_transit_days(self) -> None:
        client = _make_client()
        client.execute_read.return_value = [
            _dijkstra_record(["A", "B"], 7.0),
        ]

        result = find_shortest_path(client, "A", "B", weight="transit_days")

        assert result is not None
        assert result.total_cost == 7.0
        # Verify the Cypher query used transit_days as weight
        call_args = client.execute_read.call_args
        assert "transit_days" in call_args[0][0]

    def test_dijkstra_by_distance(self) -> None:
        client = _make_client()
        client.execute_read.return_value = [
            _dijkstra_record(["X", "Y", "Z"], 150.0),
        ]

        result = find_shortest_path(client, "X", "Z", weight="distance")

        assert result is not None
        assert result.total_distance == 150.0
        call_args = client.execute_read.call_args
        assert "distance" in call_args[0][0]


# ---------------------------------------------------------------------------
# find_k_shortest_paths (Yen's)
# ---------------------------------------------------------------------------

class TestKShortestPaths:
    def test_k_shortest_paths(self) -> None:
        client = _make_client()
        client.execute_read.return_value = [
            _dijkstra_record(["A", "B", "C"], 10.0),
            _dijkstra_record(["A", "D", "C"], 15.0),
        ]

        results = find_k_shortest_paths(client, "A", "C", k=3, weight="cost")

        assert len(results) == 2
        assert all(isinstance(r, PathResult) for r in results)
        # Verify sorted by total_cost ascending
        assert results[0].total_cost <= results[1].total_cost
        assert results[0].nodes == ["A", "B", "C"]
        assert results[1].nodes == ["A", "D", "C"]

    def test_k_shortest_returns_empty_for_unreachable(self) -> None:
        client = _make_client()
        client.execute_read.return_value = []

        results = find_k_shortest_paths(client, "A", "Z", k=3)

        assert results == []


# ---------------------------------------------------------------------------
# compare_routes
# ---------------------------------------------------------------------------

class TestCompareRoutes:
    def test_compare_routes(self) -> None:
        client = _make_client()
        # Each call to execute_read returns a different path per weight
        client.execute_read.side_effect = [
            [_dijkstra_record(["A", "B"], 100.0)],   # cost
            [_dijkstra_record(["A", "C", "B"], 5.0)], # transit_days
            [_dijkstra_record(["A", "B"], 20.0)],     # carbon
        ]

        result = compare_routes(client, "A", "B")

        assert isinstance(result, ComparisonResult)
        assert set(result.routes.keys()) == {"cost", "transit_days", "carbon"}
        assert result.routes["cost"].total_cost == 100.0
        assert result.routes["transit_days"].total_cost == 5.0
        assert result.routes["carbon"].total_cost == 20.0

    def test_compare_routes_source_target_set(self) -> None:
        client = _make_client()
        client.execute_read.side_effect = [
            [_dijkstra_record(["Src", "Tgt"], 1.0)],
            [_dijkstra_record(["Src", "Tgt"], 2.0)],
            [_dijkstra_record(["Src", "Tgt"], 3.0)],
        ]

        result = compare_routes(client, "Src", "Tgt")

        assert result.source == "Src"
        assert result.target == "Tgt"

    def test_compare_routes_partial(self) -> None:
        """One weight is unreachable — its key should be absent from routes."""
        client = _make_client()
        client.execute_read.side_effect = [
            [_dijkstra_record(["A", "B"], 50.0)],  # cost — reachable
            [],                                       # transit_days — unreachable
            [_dijkstra_record(["A", "B"], 10.0)],   # carbon — reachable
        ]

        result = compare_routes(client, "A", "B")

        assert "cost" in result.routes
        assert "transit_days" not in result.routes
        assert "carbon" in result.routes
