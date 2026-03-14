"""Tests for supply_chain_kg.models — Pydantic node, algorithm, and simulation models."""

import pytest
from pydantic import ValidationError


# ---------------------------------------------------------------------------
# Node model tests
# ---------------------------------------------------------------------------

class TestRegion:
    def test_valid_region(self):
        from supply_chain_kg.models import Region

        r = Region(
            name="Northeast US",
            country="US",
            risk_level="low",
            climate="temperate",
            latitude=40.71,
            longitude=-74.01,
        )
        assert r.name == "Northeast US"
        assert r.risk_level == "low"

    def test_invalid_risk_level(self):
        from supply_chain_kg.models import Region

        with pytest.raises(ValidationError):
            Region(
                name="X",
                country="US",
                risk_level="extreme",
                climate="arid",
                latitude=0,
                longitude=0,
            )


class TestSupplier:
    def test_valid_supplier(self):
        from supply_chain_kg.models import Supplier

        s = Supplier(
            name="Acme Foods",
            tier=1,
            quality_score=85.0,
            financial_health=70.0,
            lead_time_days=5,
        )
        assert s.tier == 1
        assert s.lead_time_days == 5

    def test_invalid_tier(self):
        from supply_chain_kg.models import Supplier

        with pytest.raises(ValidationError):
            Supplier(
                name="Bad",
                tier=4,
                quality_score=50,
                financial_health=50,
                lead_time_days=1,
            )

    def test_quality_score_out_of_range(self):
        from supply_chain_kg.models import Supplier

        with pytest.raises(ValidationError):
            Supplier(
                name="Bad",
                tier=1,
                quality_score=200,
                financial_health=50,
                lead_time_days=1,
            )

    def test_lead_time_zero(self):
        from supply_chain_kg.models import Supplier

        with pytest.raises(ValidationError):
            Supplier(
                name="Bad",
                tier=1,
                quality_score=50,
                financial_health=50,
                lead_time_days=0,
            )


class TestProduct:
    def test_valid_product(self):
        from supply_chain_kg.models import Product

        p = Product(
            name="Organic Milk",
            category="dairy",
            sku="DRY-001",
            perishable=True,
            shelf_life_days=14,
        )
        assert p.category == "dairy"
        assert p.perishable is True

    def test_invalid_category(self):
        from supply_chain_kg.models import Product

        with pytest.raises(ValidationError):
            Product(
                name="X",
                category="electronics",
                sku="X-1",
                perishable=False,
                shelf_life_days=1,
            )


class TestWarehouse:
    def test_valid_warehouse(self):
        from supply_chain_kg.models import Warehouse

        w = Warehouse(
            name="WH-East",
            type="raw_material",
            capacity=10000,
            current_utilization=65.0,
            latitude=40.0,
            longitude=-74.0,
        )
        assert w.type == "raw_material"

    def test_utilization_over_100(self):
        from supply_chain_kg.models import Warehouse

        with pytest.raises(ValidationError):
            Warehouse(
                name="WH",
                type="distribution",
                capacity=100,
                current_utilization=150.0,
                latitude=0,
                longitude=0,
            )


class TestDC:
    def test_valid_dc(self):
        from supply_chain_kg.models import DC

        dc = DC(
            name="DC-Central",
            capacity=50000,
            cold_chain=True,
            automation_level="high",
            latitude=41.88,
            longitude=-87.63,
        )
        assert dc.cold_chain is True
        assert dc.automation_level == "high"

    def test_invalid_automation_level(self):
        from supply_chain_kg.models import DC

        with pytest.raises(ValidationError):
            DC(
                name="DC",
                capacity=100,
                cold_chain=False,
                automation_level="ultra",
                latitude=0,
                longitude=0,
            )


class TestStore:
    def test_valid_store(self):
        from supply_chain_kg.models import Store

        s = Store(
            name="Store-42",
            size="large",
            daily_demand=500,
            latitude=34.05,
            longitude=-118.24,
        )
        assert s.size == "large"

    def test_daily_demand_zero(self):
        from supply_chain_kg.models import Store

        with pytest.raises(ValidationError):
            Store(
                name="S",
                size="small",
                daily_demand=0,
                latitude=0,
                longitude=0,
            )


class TestCarrier:
    def test_valid_carrier(self):
        from supply_chain_kg.models import Carrier

        c = Carrier(
            name="FastFreight",
            type="truck",
            capacity=20000,
            reliability_score=92.5,
            carbon_per_km=0.15,
        )
        assert c.type == "truck"

    def test_negative_carbon(self):
        from supply_chain_kg.models import Carrier

        with pytest.raises(ValidationError):
            Carrier(
                name="C",
                type="rail",
                capacity=1,
                reliability_score=50,
                carbon_per_km=-1.0,
            )


# ---------------------------------------------------------------------------
# Algorithm result model tests
# ---------------------------------------------------------------------------

class TestAlgorithmResults:
    def test_path_result(self):
        from supply_chain_kg.models import PathResult

        pr = PathResult(
            nodes=["S1", "W1", "DC1", "Store1"],
            total_cost=18.0,
            total_distance=120.5,
            total_time=6,
            total_carbon=3.2,
        )
        assert len(pr.nodes) == 4
        assert pr.total_cost == 18.0

    def test_comparison_result(self):
        from supply_chain_kg.models import ComparisonResult, PathResult

        route = PathResult(
            nodes=["A", "B"],
            total_cost=10.0,
            total_distance=50.0,
            total_time=2,
            total_carbon=1.0,
        )
        cr = ComparisonResult(
            source="A",
            target="B",
            routes={"cheapest": route},
        )
        assert "cheapest" in cr.routes

    def test_critical_node(self):
        from supply_chain_kg.models import CriticalNode

        cn = CriticalNode(
            node_id="DC1",
            label="DistributionCenter",
            name="DC-1",
            pagerank_score=0.35,
        )
        assert cn.pagerank_score == 0.35

    def test_bottleneck_node(self):
        from supply_chain_kg.models import BottleneckNode

        bn = BottleneckNode(
            node_id="DC1",
            label="DistributionCenter",
            name="DC-1",
            betweenness_score=0.8,
        )
        assert bn.betweenness_score == 0.8

    def test_risk_assessment(self):
        from supply_chain_kg.models import RiskAssessment

        ra = RiskAssessment(
            node_id="DC1",
            label="DistributionCenter",
            name="DC-1",
            betweenness_score=0.9,
            stores_disconnected=15,
            total_stores=200,
            severity="CRITICAL",
        )
        assert ra.severity == "CRITICAL"
        assert ra.stores_disconnected == 15


# ---------------------------------------------------------------------------
# Simulation model tests
# ---------------------------------------------------------------------------

class TestSimulationModels:
    def test_remove_node(self):
        from supply_chain_kg.models import RemoveNode

        rn = RemoveNode(node_id="DC1")
        assert rn.node_id == "DC1"

    def test_remove_edge(self):
        from supply_chain_kg.models import RemoveEdge

        re = RemoveEdge(source_id="S1", target_id="W1")
        assert re.source_id == "S1"

    def test_add_node(self):
        from supply_chain_kg.models import AddNode

        an = AddNode(
            label="Warehouse",
            properties={"name": "WH-New", "capacity": 5000},
            connect_to=[("W1", "SHIPS_TO", {"cost": 10})],
        )
        assert an.label == "Warehouse"
        assert len(an.connect_to) == 1

    def test_modify_weight(self):
        from supply_chain_kg.models import ModifyWeight

        mw = ModifyWeight(
            edge_filter={"type": "SHIPS_TO"},
            weight="cost",
            factor=1.5,
        )
        assert mw.factor == 1.5

    def test_scenario(self):
        from supply_chain_kg.models import RemoveNode, Scenario

        sc = Scenario(
            name="DC1 failure",
            modifications=[RemoveNode(node_id="DC1")],
        )
        assert sc.name == "DC1 failure"
        assert len(sc.modifications) == 1

    def test_simulation_result(self):
        from supply_chain_kg.models import SimulationResult

        sr = SimulationResult(
            scenario_name="DC1 failure",
            baseline_metrics={"avg_cost": 18.0},
            scenario_metrics={"avg_cost": 25.0},
            deltas={"avg_cost": 7.0},
        )
        assert sr.deltas["avg_cost"] == 7.0

    def test_comparison_matrix(self):
        from supply_chain_kg.models import ComparisonMatrix

        cm = ComparisonMatrix(
            scenario_names=["baseline", "DC1 failure"],
            metrics=["avg_cost", "avg_time"],
            values=[
                {"avg_cost": 18.0, "avg_time": 6.0},
                {"avg_cost": 25.0, "avg_time": 9.0},
            ],
        )
        assert len(cm.scenario_names) == 2
        assert cm.values[1]["avg_cost"] == 25.0
