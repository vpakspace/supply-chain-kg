"""Tests for seed data and supply chain generator."""

from __future__ import annotations

import math

import pytest

from supply_chain_kg.config import Settings
from supply_chain_kg.data.generator import SupplyChainGenerator
from supply_chain_kg.data.seed_data import (
    CARRIER_TYPES,
    PRODUCT_CATEGORIES,
    REGIONS,
    STORE_SIZES,
    WAREHOUSE_TYPES,
)
from supply_chain_kg.models import (
    Carrier,
    DC,
    Product,
    Region,
    Store,
    Supplier,
    Warehouse,
)


# ---------------------------------------------------------------------------
# Small settings for fast tests
# ---------------------------------------------------------------------------

def _small_settings() -> Settings:
    return Settings(
        num_regions=10,
        num_suppliers=20,
        num_products=10,
        num_warehouses=8,
        num_dcs=5,
        num_stores=30,
        num_carriers=6,
    )


# ---------------------------------------------------------------------------
# Seed data sanity
# ---------------------------------------------------------------------------


class TestSeedData:
    def test_regions_count_and_structure(self):
        assert len(REGIONS) == 10
        for r in REGIONS:
            assert {"name", "country", "risk_level", "climate", "latitude", "longitude"} <= set(r)
            assert r["risk_level"] in {"low", "medium", "high"}
            assert -90 <= r["latitude"] <= 90
            assert -180 <= r["longitude"] <= 180

    def test_product_categories_have_ten_each(self):
        expected_cats = {"produce", "dairy", "meat", "frozen", "dry"}
        assert set(PRODUCT_CATEGORIES.keys()) == expected_cats
        for cat, products in PRODUCT_CATEGORIES.items():
            assert len(products) == 10, f"{cat} should have 10 products"

    def test_carrier_types(self):
        assert set(CARRIER_TYPES) == {"truck", "rail", "ocean", "air"}

    def test_warehouse_types(self):
        assert set(WAREHOUSE_TYPES) == {"raw_material", "distribution"}

    def test_store_sizes(self):
        assert set(STORE_SIZES) == {"small", "medium", "large"}


# ---------------------------------------------------------------------------
# Generator: individual node generators
# ---------------------------------------------------------------------------


class TestGenerateNodes:
    def setup_method(self):
        self.settings = _small_settings()
        self.gen = SupplyChainGenerator(self.settings, seed=42)

    def test_generate_regions(self):
        regions = self.gen.generate_regions()
        assert len(regions) == self.settings.num_regions
        assert all(isinstance(r, Region) for r in regions)
        names = [r.name for r in regions]
        assert len(set(names)) == len(names), "region names must be unique"

    def test_generate_suppliers(self):
        suppliers = self.gen.generate_suppliers()
        assert len(suppliers) == self.settings.num_suppliers
        assert all(isinstance(s, Supplier) for s in suppliers)
        # Tier distribution: 40% tier-1, 35% tier-2, 25% tier-3
        tiers = [s.tier for s in suppliers]
        tier1_pct = tiers.count(1) / len(tiers)
        tier2_pct = tiers.count(2) / len(tiers)
        tier3_pct = tiers.count(3) / len(tiers)
        assert 0.25 <= tier1_pct <= 0.55, f"tier-1 {tier1_pct:.0%} out of range"
        assert 0.20 <= tier2_pct <= 0.50, f"tier-2 {tier2_pct:.0%} out of range"
        assert 0.10 <= tier3_pct <= 0.40, f"tier-3 {tier3_pct:.0%} out of range"

    def test_generate_products(self):
        products = self.gen.generate_products()
        assert len(products) == self.settings.num_products
        assert all(isinstance(p, Product) for p in products)
        # SKU format: CAT-001
        for p in products:
            parts = p.sku.split("-")
            assert len(parts) == 2
            assert parts[0].isupper()
            assert parts[1].isdigit() and len(parts[1]) == 3

    def test_generate_warehouses(self):
        regions = self.gen.generate_regions()
        warehouses = self.gen.generate_warehouses()
        assert len(warehouses) == self.settings.num_warehouses
        assert all(isinstance(w, Warehouse) for w in warehouses)
        # Coordinates should be within plausible range for N. America
        for w in warehouses:
            assert -90 <= w.latitude <= 90
            assert -180 <= w.longitude <= 180

    def test_generate_dcs(self):
        self.gen.generate_regions()
        dcs = self.gen.generate_dcs()
        assert len(dcs) == self.settings.num_dcs
        assert all(isinstance(d, DC) for d in dcs)

    def test_generate_stores(self):
        self.gen.generate_regions()
        stores = self.gen.generate_stores()
        assert len(stores) == self.settings.num_stores
        assert all(isinstance(s, Store) for s in stores)

    def test_generate_carriers(self):
        carriers = self.gen.generate_carriers()
        assert len(carriers) == self.settings.num_carriers
        assert all(isinstance(c, Carrier) for c in carriers)


# ---------------------------------------------------------------------------
# Generator: edges
# ---------------------------------------------------------------------------


class TestGenerateEdges:
    def setup_method(self):
        self.settings = _small_settings()
        self.gen = SupplyChainGenerator(self.settings, seed=42)
        self.gen.generate_all_nodes()
        self.edges = self.gen.generate_edges()

    def test_edges_non_empty(self):
        assert len(self.edges) > 0

    def test_all_edge_types_present(self):
        types = {e["type"] for e in self.edges}
        expected = {
            "SUPPLIES",
            "SHIPS_TO",
            "FEEDS",
            "DELIVERS_TO",
            "OPERATED_BY",
            "DEPENDS_ON",
            "BACKUP_FOR",
            "LOCATED_IN",
        }
        assert expected <= types, f"Missing edge types: {expected - types}"

    def test_weighted_edges_have_properties(self):
        ships_to = [e for e in self.edges if e["type"] == "SHIPS_TO"]
        assert len(ships_to) > 0
        for e in ships_to:
            props = e["properties"]
            assert "cost" in props
            assert "transit_days" in props
            assert "distance_km" in props
            assert "carbon" in props
            assert props["distance_km"] > 0

    def test_supplies_edges_have_properties(self):
        supplies = [e for e in self.edges if e["type"] == "SUPPLIES"]
        assert len(supplies) > 0
        for e in supplies:
            props = e["properties"]
            assert "lead_time" in props
            assert "cost_per_unit" in props
            assert "min_order_qty" in props

    def test_tier_n_dependencies(self):
        depends = [e for e in self.edges if e["type"] == "DEPENDS_ON"]
        assert len(depends) > 0, "Must have DEPENDS_ON edges for tier chain"

    def test_backup_suppliers(self):
        backups = [e for e in self.edges if e["type"] == "BACKUP_FOR"]
        assert len(backups) > 0, "Must have BACKUP_FOR edges"


# ---------------------------------------------------------------------------
# Generator: full graph
# ---------------------------------------------------------------------------


class TestGenerateAll:
    def test_generate_all_returns_nodes_and_edges(self):
        settings = _small_settings()
        gen = SupplyChainGenerator(settings, seed=42)
        result = gen.generate_all()
        assert "nodes" in result
        assert "edges" in result
        assert len(result["nodes"]) > 0
        assert len(result["edges"]) > 0

    def test_deterministic_with_seed(self):
        settings = _small_settings()
        gen1 = SupplyChainGenerator(settings, seed=42)
        gen2 = SupplyChainGenerator(settings, seed=42)
        r1 = gen1.generate_all()
        r2 = gen2.generate_all()
        # Same seed => identical output
        assert len(r1["nodes"]) == len(r2["nodes"])
        assert len(r1["edges"]) == len(r2["edges"])
        # Check node names match
        names1 = sorted(n["name"] for n in r1["nodes"])
        names2 = sorted(n["name"] for n in r2["nodes"])
        assert names1 == names2

    def test_different_seed_different_output(self):
        settings = _small_settings()
        gen1 = SupplyChainGenerator(settings, seed=42)
        gen2 = SupplyChainGenerator(settings, seed=99)
        r1 = gen1.generate_all()
        r2 = gen2.generate_all()
        names1 = sorted(n["name"] for n in r1["nodes"])
        names2 = sorted(n["name"] for n in r2["nodes"])
        # With different seeds, supplier/warehouse names should differ
        assert names1 != names2
