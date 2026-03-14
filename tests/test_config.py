"""Tests for supply_chain_kg.config — Settings and defaults."""

import os

import pytest


class TestSettingsDefaults:
    """Verify default configuration values."""

    def test_default_neo4j_uri(self):
        from supply_chain_kg.config import Settings

        s = Settings()
        assert s.neo4j_uri == "bolt://localhost:7688"

    def test_default_neo4j_credentials(self):
        from supply_chain_kg.config import Settings

        s = Settings()
        assert s.neo4j_user == "neo4j"
        assert s.neo4j_password == "password"

    def test_default_neo4j_database(self):
        from supply_chain_kg.config import Settings

        s = Settings()
        assert s.neo4j_database == "neo4j"

    def test_default_streamlit_port(self):
        from supply_chain_kg.config import Settings

        s = Settings()
        assert s.streamlit_port == 8508

    def test_default_generation_params(self):
        from supply_chain_kg.config import Settings

        s = Settings()
        assert s.num_regions == 10
        assert s.num_suppliers == 80
        assert s.num_products == 50
        assert s.num_warehouses == 30
        assert s.num_dcs == 15
        assert s.num_stores == 200
        assert s.num_carriers == 30

    def test_env_prefix_override(self, monkeypatch):
        monkeypatch.setenv("SCKG_NEO4J_URI", "bolt://custom:7687")
        monkeypatch.setenv("SCKG_NUM_REGIONS", "5")

        from supply_chain_kg.config import Settings

        s = Settings()
        assert s.neo4j_uri == "bolt://custom:7687"
        assert s.num_regions == 5

    def test_settings_singleton_importable(self):
        from supply_chain_kg.config import settings

        assert settings is not None
        assert settings.neo4j_uri == "bolt://localhost:7688"


class TestConftest:
    """Verify conftest fixtures are usable."""

    def test_mock_driver_fixture(self, mock_driver):
        driver, session, tx = mock_driver
        assert driver is not None
        assert session is not None
        assert tx is not None

    def test_sample_regions_count(self, sample_regions):
        assert len(sample_regions) == 5
        for r in sample_regions:
            assert "name" in r
            assert "lat" in r
            assert "lon" in r

    def test_small_graph_structure(self, small_graph_records):
        g = small_graph_records
        assert len(g["nodes"]) == 6
        assert len(g["edges"]) == 6

    def test_small_graph_expected_shortest_path(self, small_graph_records):
        expected = small_graph_records["expected"]
        # S1 -> W1 (10) -> DC1 (5) -> Store1 (3) = 18
        assert expected["shortest_path_S1_Store1"]["cost"] == 18
        assert expected["shortest_path_S1_Store1"]["path"] == ["S1", "W1", "DC1", "Store1"]

    def test_small_graph_expected_centrality(self, small_graph_records):
        expected = small_graph_records["expected"]
        assert expected["highest_betweenness"] == "DC1"
        assert expected["highest_degree"] == "DC1"
