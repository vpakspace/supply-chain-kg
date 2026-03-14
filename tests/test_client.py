"""Tests for Neo4j GraphClient wrapper and schema management."""

from unittest.mock import MagicMock, patch

import pytest

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.graph.schema import (
    CONSTRAINTS,
    INDEXES,
    create_gds_projection,
    create_schema,
    drop_gds_projection,
)


# ---------------------------------------------------------------------------
# GraphClient tests
# ---------------------------------------------------------------------------


@patch("supply_chain_kg.graph.client.GraphDatabase")
class TestGraphClient:
    """Tests for GraphClient using mocked Neo4j driver."""

    def test_init(self, mock_gdb):
        """Constructor calls GraphDatabase.driver with correct args."""
        client = GraphClient("bolt://localhost:7687", "neo4j", "secret")

        mock_gdb.driver.assert_called_once_with(
            "bolt://localhost:7687", auth=("neo4j", "secret")
        )
        assert client.driver is mock_gdb.driver.return_value
        client.close()

    def test_close(self, mock_gdb):
        """close() delegates to driver.close()."""
        client = GraphClient("bolt://x", "u", "p")
        client.close()
        client.driver.close.assert_called_once()

    def test_context_manager(self, mock_gdb):
        """GraphClient works as a context manager and closes on exit."""
        with GraphClient("bolt://x", "u", "p") as client:
            assert isinstance(client, GraphClient)
        client.driver.close.assert_called_once()

    def test_execute_read(self, mock_gdb):
        """execute_read runs query inside a session and returns list[dict]."""
        client = GraphClient("bolt://x", "u", "p")

        # Prepare mock records
        rec1 = MagicMock()
        rec1.data.return_value = {"name": "Alice"}
        rec2 = MagicMock()
        rec2.data.return_value = {"name": "Bob"}

        session = MagicMock()
        result = MagicMock()
        result.__iter__ = MagicMock(return_value=iter([rec1, rec2]))
        session.run.return_value = result
        client.driver.session.return_value.__enter__ = MagicMock(return_value=session)
        client.driver.session.return_value.__exit__ = MagicMock(return_value=False)

        rows = client.execute_read("MATCH (n) RETURN n.name AS name", {"limit": 10})

        session.run.assert_called_once_with(
            "MATCH (n) RETURN n.name AS name", {"limit": 10}
        )
        assert rows == [{"name": "Alice"}, {"name": "Bob"}]
        client.close()

    def test_execute_write(self, mock_gdb):
        """execute_write runs a write query inside a session."""
        client = GraphClient("bolt://x", "u", "p")

        session = MagicMock()
        client.driver.session.return_value.__enter__ = MagicMock(return_value=session)
        client.driver.session.return_value.__exit__ = MagicMock(return_value=False)

        client.execute_write("CREATE (n:Test {name: $name})", {"name": "X"})

        session.run.assert_called_once_with(
            "CREATE (n:Test {name: $name})", {"name": "X"}
        )
        client.close()

    def test_node_count(self, mock_gdb):
        """node_count returns the integer count for a given label."""
        client = GraphClient("bolt://x", "u", "p")

        rec = MagicMock()
        rec.data.return_value = {"count": 42}

        session = MagicMock()
        result = MagicMock()
        result.__iter__ = MagicMock(return_value=iter([rec]))
        session.run.return_value = result
        client.driver.session.return_value.__enter__ = MagicMock(return_value=session)
        client.driver.session.return_value.__exit__ = MagicMock(return_value=False)

        assert client.node_count("Supplier") == 42
        client.close()

    def test_clear_database(self, mock_gdb):
        """clear_database runs MATCH (n) DETACH DELETE n."""
        client = GraphClient("bolt://x", "u", "p")

        session = MagicMock()
        client.driver.session.return_value.__enter__ = MagicMock(return_value=session)
        client.driver.session.return_value.__exit__ = MagicMock(return_value=False)

        client.clear_database()

        session.run.assert_called_once_with("MATCH (n) DETACH DELETE n", None)
        client.close()

    def test_gds_version(self, mock_gdb):
        """gds_version returns the GDS library version string."""
        client = GraphClient("bolt://x", "u", "p")

        rec = MagicMock()
        rec.data.return_value = {"version": "2.6.0"}

        session = MagicMock()
        result = MagicMock()
        result.__iter__ = MagicMock(return_value=iter([rec]))
        session.run.return_value = result
        client.driver.session.return_value.__enter__ = MagicMock(return_value=session)
        client.driver.session.return_value.__exit__ = MagicMock(return_value=False)

        assert client.gds_version() == "2.6.0"
        client.close()


# ---------------------------------------------------------------------------
# Schema tests
# ---------------------------------------------------------------------------


class TestSchema:
    """Tests for schema constants and helpers."""

    def test_constraints_cover_all_node_types(self):
        """CONSTRAINTS list covers all 7 node types."""
        assert len(CONSTRAINTS) == 7
        # Each constraint is a Cypher string
        for c in CONSTRAINTS:
            assert "CREATE CONSTRAINT" in c or "CONSTRAINT" in c.upper()

    def test_indexes_exist(self):
        """INDEXES list contains index definitions."""
        assert len(INDEXES) >= 3
        for idx in INDEXES:
            assert "CREATE INDEX" in idx or "INDEX" in idx.upper()

    def test_create_schema(self):
        """create_schema executes all constraints and indexes via client."""
        client = MagicMock()
        create_schema(client)
        total_calls = len(CONSTRAINTS) + len(INDEXES)
        assert client.execute_write.call_count == total_calls

    def test_create_gds_projection(self):
        """create_gds_projection calls gds.graph.project."""
        client = MagicMock()
        create_gds_projection(client, name="test-graph")
        client.execute_write.assert_called_once()
        query = client.execute_write.call_args[0][0]
        assert "gds.graph.project" in query
        assert "test-graph" in str(client.execute_write.call_args)

    def test_drop_gds_projection(self):
        """drop_gds_projection calls gds.graph.drop."""
        client = MagicMock()
        drop_gds_projection(client, "test-graph")
        client.execute_write.assert_called_once()
        query = client.execute_write.call_args[0][0]
        assert "gds.graph.drop" in query
