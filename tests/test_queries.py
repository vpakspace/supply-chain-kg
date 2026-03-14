"""Tests for graph loader and base Cypher queries."""

from __future__ import annotations

from unittest.mock import MagicMock, call

import pytest

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.graph.loader import load_edges, load_graph, load_nodes
from supply_chain_kg.graph.queries import (
    get_neighbors,
    get_network_stats,
    get_nodes_by_label,
    get_subgraph,
    get_supply_path,
)


@pytest.fixture()
def mock_client():
    """GraphClient with mocked execute_read and execute_write."""
    client = MagicMock(spec=GraphClient)
    return client


# ── Loader tests ──────────────────────────────────────────────


class TestLoadNodes:
    def test_load_nodes_returns_count(self, mock_client):
        nodes = [
            {"label": "Supplier", "name": "S1", "region": "US"},
            {"label": "Warehouse", "name": "W1", "capacity": 100},
        ]
        result = load_nodes(mock_client, nodes)
        assert result == 2
        assert mock_client.execute_write.call_count == 2

    def test_load_nodes_empty_list(self, mock_client):
        result = load_nodes(mock_client, [])
        assert result == 0
        mock_client.execute_write.assert_not_called()


class TestLoadEdges:
    def test_load_edges_returns_count(self, mock_client):
        edges = [
            {"type": "SHIPS_TO", "source": "S1", "target": "W1", "cost": 10},
            {"type": "DELIVERS_TO", "source": "DC1", "target": "Store1", "cost": 3},
        ]
        result = load_edges(mock_client, edges)
        assert result == 2
        assert mock_client.execute_write.call_count == 2

    def test_load_edges_empty_list(self, mock_client):
        result = load_edges(mock_client, [])
        assert result == 0


class TestLoadGraph:
    def test_load_graph_returns_summary(self, mock_client):
        data = {
            "nodes": [
                {"label": "Supplier", "name": "S1"},
                {"label": "Warehouse", "name": "W1"},
            ],
            "edges": [
                {"type": "SHIPS_TO", "source": "S1", "target": "W1"},
            ],
        }
        result = load_graph(mock_client, data)
        assert result == {"nodes": 2, "edges": 1}


# ── Query tests ───────────────────────────────────────────────


class TestGetNetworkStats:
    def test_returns_label_counts(self, mock_client):
        mock_client.execute_read.return_value = [
            {"label": "Supplier", "count": 5},
            {"label": "Warehouse", "count": 3},
        ]
        result = get_network_stats(mock_client)
        assert result == [
            {"label": "Supplier", "count": 5},
            {"label": "Warehouse", "count": 3},
        ]
        mock_client.execute_read.assert_called_once()
        query = mock_client.execute_read.call_args[0][0]
        assert "labels(n)" in query


class TestGetNodesByLabel:
    def test_returns_node_properties(self, mock_client):
        mock_client.execute_read.return_value = [
            {"name": "S1", "region": "US"},
            {"name": "S2", "region": "EU"},
        ]
        result = get_nodes_by_label(mock_client, "Supplier", limit=50)
        assert len(result) == 2
        assert result[0]["name"] == "S1"
        query = mock_client.execute_read.call_args[0][0]
        assert "Supplier" in query


class TestGetNeighbors:
    def test_returns_connected_nodes(self, mock_client):
        mock_client.execute_read.return_value = [
            {"neighbor": "W1", "rel_type": "SHIPS_TO", "props": {"cost": 10}},
            {"neighbor": "W2", "rel_type": "SHIPS_TO", "props": {"cost": 20}},
        ]
        result = get_neighbors(mock_client, "S1")
        assert len(result) == 2
        assert result[0]["rel_type"] == "SHIPS_TO"
        params = mock_client.execute_read.call_args[1].get(
            "params", mock_client.execute_read.call_args[0][1] if len(mock_client.execute_read.call_args[0]) > 1 else None
        )
        assert params["name"] == "S1"


class TestGetSubgraph:
    def test_returns_edges_for_visualization(self, mock_client):
        mock_client.execute_read.return_value = [
            {"source": "S1", "target": "W1", "type": "SHIPS_TO", "props": {}},
        ]
        result = get_subgraph(mock_client, limit=50)
        assert len(result) == 1
        assert result[0]["source"] == "S1"

    def test_with_label_filter(self, mock_client):
        mock_client.execute_read.return_value = []
        get_subgraph(mock_client, node_labels=["Supplier", "Warehouse"], limit=10)
        query = mock_client.execute_read.call_args[0][0]
        assert "Supplier" in query or "labels" in query.lower()


class TestGetSupplyPath:
    def test_returns_path_when_found(self, mock_client):
        mock_client.execute_read.return_value = [
            {"path_nodes": ["S1", "W1", "DC1", "Store1"], "path_length": 3},
        ]
        result = get_supply_path(mock_client, "S1", "Store1")
        assert result is not None
        assert result["path_nodes"] == ["S1", "W1", "DC1", "Store1"]
        assert result["path_length"] == 3

    def test_returns_none_when_no_path(self, mock_client):
        mock_client.execute_read.return_value = []
        result = get_supply_path(mock_client, "S1", "Nonexistent")
        assert result is None
