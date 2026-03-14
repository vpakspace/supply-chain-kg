"""Tests for graph simulation engine: scenario creation, apply, cleanup, run, compare."""

from __future__ import annotations

from unittest.mock import MagicMock, call

import pytest

from supply_chain_kg.algorithms.simulation import (
    _apply_modifications,
    _cleanup_scenario,
    _collect_metrics,
    compare_scenarios,
    create_scenario,
    run_scenario,
)
from supply_chain_kg.models import (
    AddNode,
    ComparisonMatrix,
    ModifyWeight,
    RemoveEdge,
    RemoveNode,
    Scenario,
    SimulationResult,
)


@pytest.fixture()
def mock_client() -> MagicMock:
    return MagicMock()


# ── Scenario creation ─────────────────────────────────────────────────


class TestCreateScenario:
    def test_create_remove_node_scenario(self) -> None:
        mods = [RemoveNode(node_id="wh-1")]
        scenario = create_scenario("remove-warehouse", mods)

        assert isinstance(scenario, Scenario)
        assert scenario.name == "remove-warehouse"
        assert len(scenario.modifications) == 1
        assert isinstance(scenario.modifications[0], RemoveNode)
        assert scenario.modifications[0].node_id == "wh-1"

    def test_create_multi_modification_scenario(self) -> None:
        mods = [
            RemoveNode(node_id="wh-1"),
            RemoveEdge(source_id="sup-1", target_id="wh-1"),
            ModifyWeight(edge_filter={"type": "DELIVERS_TO"}, weight="cost", factor=1.5),
        ]
        scenario = create_scenario("multi-mod", mods)

        assert len(scenario.modifications) == 3
        assert scenario.name == "multi-mod"

    def test_create_add_node_scenario(self) -> None:
        mods = [
            AddNode(
                label="Warehouse",
                properties={"name": "WH-New", "capacity": 500},
                connect_to=[("sup-1", "SHIPS_TO", {"cost": 10})],
            ),
        ]
        scenario = create_scenario("add-warehouse", mods)

        assert len(scenario.modifications) == 1
        mod = scenario.modifications[0]
        assert isinstance(mod, AddNode)
        assert mod.label == "Warehouse"
        assert mod.properties["name"] == "WH-New"
        assert len(mod.connect_to) == 1


# ── Apply modifications ───────────────────────────────────────────────


class TestApplyModifications:
    def test_apply_remove_node(self, mock_client: MagicMock) -> None:
        scenario = Scenario(name="rm", modifications=[RemoveNode(node_id="wh-1")])

        _apply_modifications(mock_client, scenario, "sid-1")

        # Verify SET _removed called (not DELETE)
        write_calls = mock_client.execute_write.call_args_list
        assert len(write_calls) >= 1
        query = write_calls[0][0][0]
        assert "_removed" in query
        assert "_scenario_id" in query
        assert "DELETE" not in query.upper().split("DETACH")[0] if "DETACH" in query.upper() else "DELETE" not in query.upper()

    def test_apply_modify_weight(self, mock_client: MagicMock) -> None:
        # Return a fake edge with original weight
        mock_client.execute_read.return_value = [{"id": "edge-1", "original": 10.0}]
        scenario = Scenario(
            name="weight",
            modifications=[
                ModifyWeight(
                    edge_filter={"type": "DELIVERS_TO"},
                    weight="cost",
                    factor=2.0,
                ),
            ],
        )

        snapshot = _apply_modifications(mock_client, scenario, "sid-2")

        # Should have saved original weights
        assert "modified_weights" in snapshot
        # Verify a write was issued to update the weight
        assert mock_client.execute_write.called

    def test_apply_add_node(self, mock_client: MagicMock) -> None:
        scenario = Scenario(
            name="add",
            modifications=[
                AddNode(
                    label="Warehouse",
                    properties={"name": "WH-New"},
                    connect_to=[("sup-1", "SHIPS_TO", {"cost": 5})],
                ),
            ],
        )

        _apply_modifications(mock_client, scenario, "sid-3")

        write_calls = mock_client.execute_write.call_args_list
        # At least one CREATE for the node
        queries = [c[0][0] for c in write_calls]
        create_queries = [q for q in queries if "CREATE" in q.upper()]
        assert len(create_queries) >= 1


# ── Collect metrics ───────────────────────────────────────────────────


class TestCollectMetrics:
    def test_collect_returns_dict(self, mock_client: MagicMock) -> None:
        # Mock 3 sequential execute_read calls
        mock_client.execute_read.side_effect = [
            [{"total_stores": 10}],
            [{"reachable_stores": 8}],
            [{"avg_path_cost": 25.5}],
        ]

        result = _collect_metrics(mock_client)

        assert isinstance(result, dict)
        assert "total_stores" in result
        assert "reachable_stores" in result
        assert "avg_path_cost" in result
        assert "coverage_pct" in result
        assert result["total_stores"] == 10
        assert result["reachable_stores"] == 8
        assert result["avg_path_cost"] == 25.5
        assert result["coverage_pct"] == 80.0


# ── Cleanup ───────────────────────────────────────────────────────────


class TestCleanup:
    def test_cleanup_correct_order(self, mock_client: MagicMock) -> None:
        """Verify: restore nodes → restore edges → delete added nodes → restore weights."""
        _cleanup_scenario(mock_client, "sid-1", snapshot={"modified_weights": []})

        calls = mock_client.execute_write.call_args_list
        queries = [c[0][0] for c in calls]

        # Must have at least 3 queries (restore nodes, restore edges, delete added)
        assert len(queries) >= 3

        # Find indices for each operation
        restore_node_idx = next(
            i for i, q in enumerate(queries) if "REMOVE" in q and "_removed" in q and "n._scenario_id" in q
        )
        restore_edge_idx = next(
            i for i, q in enumerate(queries) if "REMOVE" in q and "r._scenario_id" in q
        )
        delete_added_idx = next(
            i for i, q in enumerate(queries) if "DETACH DELETE" in q.upper()
        )

        # Verify correct order
        assert restore_node_idx < restore_edge_idx
        assert restore_edge_idx < delete_added_idx

    def test_cleanup_removes_tagged_data(self, mock_client: MagicMock) -> None:
        _cleanup_scenario(mock_client, "sid-2")

        calls = mock_client.execute_write.call_args_list
        # All queries should reference the scenario_id
        for c in calls:
            params = c[0][1] if len(c[0]) > 1 else c[1].get("params", {}) if c[1] else {}
            # The scenario id should be passed as parameter
            assert "sid-2" in str(c)


# ── Run scenario ──────────────────────────────────────────────────────


class TestRunScenario:
    def test_run_returns_simulation_result(self, mock_client: MagicMock) -> None:
        baseline = {"total_stores": 10, "reachable_stores": 8, "avg_path_cost": 25.0, "coverage_pct": 80.0}
        scenario_metrics = {"total_stores": 10, "reachable_stores": 6, "avg_path_cost": 30.0, "coverage_pct": 60.0}

        # _collect_metrics is called twice (baseline, scenario); _apply and _cleanup also use execute_write
        mock_client.execute_read.side_effect = [
            # Baseline _collect_metrics: 3 calls
            [{"total_stores": 10}],
            [{"reachable_stores": 8}],
            [{"avg_path_cost": 25.0}],
            # Scenario _collect_metrics: 3 calls
            [{"total_stores": 10}],
            [{"reachable_stores": 6}],
            [{"avg_path_cost": 30.0}],
        ]

        scenario = Scenario(name="test-run", modifications=[RemoveNode(node_id="wh-1")])
        result = run_scenario(mock_client, scenario)

        assert isinstance(result, SimulationResult)
        assert result.scenario_name == "test-run"
        assert result.baseline_metrics["total_stores"] == 10
        assert result.scenario_metrics["reachable_stores"] == 6
        assert result.deltas["reachable_stores"] == pytest.approx(-2.0)
        assert result.deltas["coverage_pct"] == pytest.approx(-20.0)

    def test_run_scenario_cleans_up(self, mock_client: MagicMock) -> None:
        mock_client.execute_read.side_effect = [
            [{"total_stores": 5}],
            [{"reachable_stores": 5}],
            [{"avg_path_cost": 10.0}],
            [{"total_stores": 5}],
            [{"reachable_stores": 3}],
            [{"avg_path_cost": 15.0}],
        ]

        scenario = Scenario(name="cleanup-test", modifications=[RemoveNode(node_id="n-1")])
        run_scenario(mock_client, scenario)

        # Verify cleanup was called: look for DETACH DELETE in write calls
        write_queries = [c[0][0] for c in mock_client.execute_write.call_args_list]
        assert any("DETACH DELETE" in q.upper() for q in write_queries)


# ── Compare scenarios ─────────────────────────────────────────────────


class TestCompareScenarios:
    def test_compare_returns_matrix(self, mock_client: MagicMock) -> None:
        # Two scenarios, each needs 6 execute_read calls (3 baseline + 3 scenario)
        mock_client.execute_read.side_effect = [
            # Scenario 1 baseline
            [{"total_stores": 10}],
            [{"reachable_stores": 10}],
            [{"avg_path_cost": 20.0}],
            # Scenario 1 scenario
            [{"total_stores": 10}],
            [{"reachable_stores": 7}],
            [{"avg_path_cost": 25.0}],
            # Scenario 2 baseline
            [{"total_stores": 10}],
            [{"reachable_stores": 10}],
            [{"avg_path_cost": 20.0}],
            # Scenario 2 scenario
            [{"total_stores": 10}],
            [{"reachable_stores": 9}],
            [{"avg_path_cost": 22.0}],
        ]

        scenarios = [
            Scenario(name="s1", modifications=[RemoveNode(node_id="wh-1")]),
            Scenario(name="s2", modifications=[RemoveNode(node_id="wh-2")]),
        ]

        result = compare_scenarios(mock_client, scenarios)

        assert isinstance(result, ComparisonMatrix)
        assert result.scenario_names == ["s1", "s2"]
        assert len(result.values) == 2
        assert "total_stores" in result.metrics
