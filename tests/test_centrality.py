"""Tests for centrality algorithms: PageRank, Betweenness, SPOF detection."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from supply_chain_kg.algorithms.centrality import (
    detect_single_points_of_failure,
    find_bottlenecks,
    find_critical_nodes,
)
from supply_chain_kg.models import BottleneckNode, CriticalNode, RiskAssessment


@pytest.fixture()
def mock_client() -> MagicMock:
    return MagicMock()


# ── PageRank ──────────────────────────────────────────────────────────


class TestFindCriticalNodes:
    def test_pagerank_returns_critical_nodes(self, mock_client: MagicMock) -> None:
        mock_client.execute_read.return_value = [
            {"nodeId": "4:abc:0", "labels": ["Warehouse"], "name": "WH-East", "score": 0.85},
            {"nodeId": "4:abc:1", "labels": ["Supplier"], "name": "Sup-Alpha", "score": 0.72},
        ]

        result = find_critical_nodes(mock_client, top_k=10)

        assert len(result) == 2
        assert all(isinstance(r, CriticalNode) for r in result)
        assert result[0].pagerank_score == 0.85
        assert result[0].name == "WH-East"
        assert result[0].label == "Warehouse"
        assert result[1].pagerank_score == 0.72

    def test_pagerank_with_label_filter(self, mock_client: MagicMock) -> None:
        mock_client.execute_read.return_value = [
            {"nodeId": "4:abc:0", "labels": ["Warehouse"], "name": "WH-East", "score": 0.85},
        ]

        result = find_critical_nodes(mock_client, node_labels=["Warehouse"], top_k=5)

        assert len(result) == 1
        assert result[0].label == "Warehouse"
        # Verify the query contains a WHERE clause for labels
        call_args = mock_client.execute_read.call_args
        query = call_args[0][0]
        assert "WHERE" in query
        assert "labels(n)" in query or "labels" in query.lower()

    def test_pagerank_empty_graph(self, mock_client: MagicMock) -> None:
        mock_client.execute_read.return_value = []

        result = find_critical_nodes(mock_client, top_k=10)

        assert result == []


# ── Betweenness ───────────────────────────────────────────────────────


class TestFindBottlenecks:
    def test_betweenness_returns_bottlenecks(self, mock_client: MagicMock) -> None:
        mock_client.execute_read.return_value = [
            {"nodeId": "4:abc:2", "labels": ["DC"], "name": "DC-Central", "score": 120.5},
            {"nodeId": "4:abc:3", "labels": ["Warehouse"], "name": "WH-West", "score": 80.3},
        ]

        result = find_bottlenecks(mock_client, top_k=10)

        assert len(result) == 2
        assert all(isinstance(r, BottleneckNode) for r in result)
        assert result[0].betweenness_score == 120.5
        assert result[0].name == "DC-Central"
        assert result[1].betweenness_score == 80.3

    def test_betweenness_empty(self, mock_client: MagicMock) -> None:
        mock_client.execute_read.return_value = []

        result = find_bottlenecks(mock_client, top_k=10)

        assert result == []


# ── SPOF detection ────────────────────────────────────────────────────


class TestDetectSinglePointsOfFailure:
    def _setup_spof_mock(
        self,
        mock_client: MagicMock,
        bottleneck_results: list[dict],
        total_stores: int,
        reachable_per_node: list[int],
    ) -> None:
        """Configure side_effect for SPOF: bottlenecks, total stores, reachable stores."""
        responses: list[list[dict]] = [
            # 1st call: betweenness (from find_bottlenecks)
            bottleneck_results,
            # 2nd call: total store count
            [{"total": total_stores}],
        ]
        # 3rd+ calls: reachable stores per excluded node
        for count in reachable_per_node:
            responses.append([{"reachable": count}])

        mock_client.execute_read.side_effect = responses

    def test_spof_critical(self, mock_client: MagicMock) -> None:
        """80 of 200 stores disconnected = 40% → CRITICAL."""
        self._setup_spof_mock(
            mock_client,
            bottleneck_results=[
                {"nodeId": "4:abc:0", "labels": ["DC"], "name": "DC-Central", "score": 150.0},
            ],
            total_stores=200,
            reachable_per_node=[120],  # 200 - 120 = 80 disconnected = 40%
        )

        result = detect_single_points_of_failure(mock_client, top_n=1)

        assert len(result) == 1
        assert isinstance(result[0], RiskAssessment)
        assert result[0].severity == "CRITICAL"
        assert result[0].stores_disconnected == 80
        assert result[0].total_stores == 200

    def test_spof_warning(self, mock_client: MagicMock) -> None:
        """20 of 200 stores disconnected = 10% → WARNING."""
        self._setup_spof_mock(
            mock_client,
            bottleneck_results=[
                {"nodeId": "4:abc:1", "labels": ["Warehouse"], "name": "WH-South", "score": 90.0},
            ],
            total_stores=200,
            reachable_per_node=[180],  # 200 - 180 = 20 disconnected = 10%
        )

        result = detect_single_points_of_failure(mock_client, top_n=1)

        assert len(result) == 1
        assert result[0].severity == "WARNING"
        assert result[0].stores_disconnected == 20

    def test_spof_ok(self, mock_client: MagicMock) -> None:
        """5 of 200 stores disconnected = 2.5% → OK."""
        self._setup_spof_mock(
            mock_client,
            bottleneck_results=[
                {"nodeId": "4:abc:2", "labels": ["Supplier"], "name": "Sup-Minor", "score": 10.0},
            ],
            total_stores=200,
            reachable_per_node=[195],  # 200 - 195 = 5 disconnected = 2.5%
        )

        result = detect_single_points_of_failure(mock_client, top_n=1)

        assert len(result) == 1
        assert result[0].severity == "OK"
        assert result[0].stores_disconnected == 5

    def test_spof_no_bottlenecks(self, mock_client: MagicMock) -> None:
        """No bottlenecks found → empty result."""
        mock_client.execute_read.side_effect = [
            [],  # betweenness returns nothing
        ]

        result = detect_single_points_of_failure(mock_client, top_n=5)

        assert result == []
