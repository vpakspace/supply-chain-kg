"""Neo4j driver wrapper with context manager and GDS support."""

from __future__ import annotations

from neo4j import GraphDatabase


class GraphClient:
    """Thin wrapper around the Neo4j Python driver.

    Provides context-manager support, read/write helpers,
    and convenience methods for node counting and GDS version checks.
    """

    def __init__(self, uri: str, user: str, password: str) -> None:
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        """Close the underlying driver connection."""
        self.driver.close()

    def __enter__(self) -> GraphClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def execute_read(self, query: str, params: dict | None = None) -> list[dict]:
        """Run a read query and return results as a list of dicts."""
        with self.driver.session() as session:
            result = session.run(query, params)
            return [record.data() for record in result]

    def execute_write(self, query: str, params: dict | None = None) -> None:
        """Run a write query (CREATE, MERGE, DELETE, etc.)."""
        with self.driver.session() as session:
            session.run(query, params)

    def node_count(self, label: str) -> int:
        """Return the number of nodes with the given label."""
        rows = self.execute_read(
            f"MATCH (n:{label}) RETURN count(n) AS count"
        )
        return rows[0]["count"]

    def clear_database(self) -> None:
        """Delete all nodes and relationships."""
        self.execute_write("MATCH (n) DETACH DELETE n")

    def gds_version(self) -> str:
        """Return the installed GDS library version."""
        rows = self.execute_read(
            "RETURN gds.version() AS version"
        )
        return rows[0]["version"]
