"""Shared fixtures for supply-chain-kg tests."""

from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture()
def mock_driver():
    """Mock Neo4j driver that returns a controllable session.

    Usage:
        def test_something(mock_driver):
            driver, session, tx = mock_driver
            tx.run.return_value = [...]
    """
    driver = MagicMock()
    session = MagicMock()
    tx = MagicMock()

    driver.session.return_value.__enter__ = MagicMock(return_value=session)
    driver.session.return_value.__exit__ = MagicMock(return_value=False)

    session.begin_transaction.return_value.__enter__ = MagicMock(return_value=tx)
    session.begin_transaction.return_value.__exit__ = MagicMock(return_value=False)

    # Also support session.run directly
    session.run = MagicMock()

    return driver, session, tx


@pytest.fixture()
def sample_regions():
    """5 deterministic test regions with coordinates.

    These represent a small but geographically diverse set
    for testing data generation and geo-based algorithms.
    """
    return [
        {"name": "Northeast US", "lat": 40.7128, "lon": -74.0060},
        {"name": "Southeast US", "lat": 33.7490, "lon": -84.3880},
        {"name": "Midwest US", "lat": 41.8781, "lon": -87.6298},
        {"name": "West Coast US", "lat": 34.0522, "lon": -118.2437},
        {"name": "Central EU", "lat": 48.8566, "lon": 2.3522},
    ]


@pytest.fixture()
def small_graph_records():
    """Deterministic 6-node graph for algorithm tests.

    Topology (edge weights = cost):

        S1 --10--> W1 --5--> DC1 --3--> Store1   (path cost = 18, cheapest)
        S1 --20--> W2 --2--> DC1                  (path cost via W2 = 25)
        DC1 --8--> Store2

    Known answers:
        - Shortest path S1 -> Store1: S1 -> W1 -> DC1 -> Store1, cost = 18
        - Shortest path S1 -> Store2: S1 -> W1 -> DC1 -> Store2, cost = 23
        - Highest betweenness centrality: DC1 (all paths pass through it)
        - Degree centrality highest: DC1 (in=2, out=2, total=4)
    """
    return {
        "nodes": [
            {"id": "S1", "label": "Supplier", "name": "Supplier-1"},
            {"id": "W1", "label": "Warehouse", "name": "Warehouse-1"},
            {"id": "W2", "label": "Warehouse", "name": "Warehouse-2"},
            {"id": "DC1", "label": "DistributionCenter", "name": "DC-1"},
            {"id": "Store1", "label": "Store", "name": "Store-1"},
            {"id": "Store2", "label": "Store", "name": "Store-2"},
        ],
        "edges": [
            {"source": "S1", "target": "W1", "type": "SHIPS_TO", "cost": 10, "lead_time": 3},
            {"source": "S1", "target": "W2", "type": "SHIPS_TO", "cost": 20, "lead_time": 1},
            {"source": "W1", "target": "DC1", "type": "SHIPS_TO", "cost": 5, "lead_time": 2},
            {"source": "W2", "target": "DC1", "type": "SHIPS_TO", "cost": 2, "lead_time": 1},
            {"source": "DC1", "target": "Store1", "type": "DELIVERS_TO", "cost": 3, "lead_time": 1},
            {"source": "DC1", "target": "Store2", "type": "DELIVERS_TO", "cost": 8, "lead_time": 2},
        ],
        "expected": {
            "shortest_path_S1_Store1": {
                "path": ["S1", "W1", "DC1", "Store1"],
                "cost": 18,
            },
            "shortest_path_S1_Store2": {
                "path": ["S1", "W1", "DC1", "Store2"],
                "cost": 23,
            },
            "highest_betweenness": "DC1",
            "highest_degree": "DC1",
        },
    }
