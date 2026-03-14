# Supply Chain Graph Analytics — Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a supply chain knowledge graph with weighted shortest path, centrality analysis, and graph simulation powered by Neo4j GDS.

**Architecture:** Python package `supply_chain_kg` with 4 layers: data generation → Neo4j graph storage → GDS algorithms → Streamlit UI. Synthetic data (~415 nodes, ~2000 edges) represents a retail supply chain (Suppliers, Warehouses, DCs, Stores, Carriers, Products, Regions).

**Tech Stack:** Python 3.12, Neo4j 5 Enterprise + GDS, Pydantic Settings, Streamlit, PyVis, pytest, ruff

**Spec:** `docs/superpowers/specs/2026-03-14-supply-chain-kg-design.md`

---

## Chunk 1: Foundation (Tasks 1-3)

### Task 1: Project scaffolding + infrastructure

**Files:**
- Create: `supply_chain_kg/__init__.py`
- Create: `supply_chain_kg/config.py`
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `requirements.txt`
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Create package structure**

```bash
mkdir -p supply_chain_kg/{data,graph,algorithms,ui/tabs}
mkdir -p tests
touch supply_chain_kg/__init__.py
touch supply_chain_kg/data/__init__.py
touch supply_chain_kg/graph/__init__.py
touch supply_chain_kg/algorithms/__init__.py
touch supply_chain_kg/ui/__init__.py
touch supply_chain_kg/ui/tabs/__init__.py
touch tests/__init__.py
```

- [ ] **Step 2: Write config.py**

```python
# supply_chain_kg/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    neo4j_uri: str = "bolt://localhost:7688"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password"
    neo4j_database: str = "neo4j"

    streamlit_port: int = 8508

    # Data generation
    num_regions: int = 10
    num_suppliers: int = 80
    num_products: int = 50
    num_warehouses: int = 30
    num_dcs: int = 15
    num_stores: int = 200
    num_carriers: int = 30

    model_config = {"env_prefix": "SCKG_", "env_file": ".env"}


settings = Settings()
```

- [ ] **Step 3: Write docker-compose.yml**

```yaml
# docker-compose.yml
services:
  neo4j:
    image: neo4j:5-enterprise
    container_name: supply-chain-neo4j
    ports:
      - "7475:7474"
      - "7688:7687"
    environment:
      - NEO4J_AUTH=${NEO4J_USER:-neo4j}/${NEO4J_PASSWORD:-password}
      - NEO4J_ACCEPT_LICENSE_AGREEMENT=yes
      - NEO4J_PLUGINS=["graph-data-science"]
    volumes:
      - neo4j_supply_chain_data:/data
    healthcheck:
      test: ["CMD-SHELL", "cypher-shell -u ${NEO4J_USER:-neo4j} -p ${NEO4J_PASSWORD:-password} 'CALL gds.version()'"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  neo4j_supply_chain_data:
```

- [ ] **Step 4: Write .env.example, requirements.txt, pyproject.toml, .gitignore**

`.env.example`:
```
NEO4J_USER=neo4j
NEO4J_PASSWORD=password
SCKG_NEO4J_URI=bolt://localhost:7688
```

`requirements.txt`:
```
neo4j>=5.0
pydantic>=2.0
pydantic-settings>=2.0
streamlit>=1.30
pyvis>=0.3
```

`pyproject.toml`:
```toml
[project]
name = "supply-chain-kg"
version = "0.1.0"
requires-python = ">=3.11"

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --tb=short"

[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "W"]
```

`.gitignore`:
```
__pycache__/
*.pyc
.env
.venv/
venv/
*.egg-info/
.pytest_cache/
.ruff_cache/
```

- [ ] **Step 5: Write conftest.py with mock Neo4j driver**

```python
# tests/conftest.py
from unittest.mock import MagicMock, AsyncMock
import pytest


@pytest.fixture
def mock_driver():
    """Mock Neo4j driver that returns configurable results."""
    driver = MagicMock()
    session = MagicMock()
    driver.session.return_value.__enter__ = MagicMock(return_value=session)
    driver.session.return_value.__exit__ = MagicMock(return_value=False)
    return driver, session


@pytest.fixture
def sample_regions():
    """10 regions with coordinates for testing."""
    return [
        {"name": "West Coast", "country": "US", "risk_level": "medium", "climate": "temperate", "latitude": 37.7749, "longitude": -122.4194},
        {"name": "East Coast", "country": "US", "risk_level": "low", "climate": "temperate", "latitude": 40.7128, "longitude": -74.0060},
        {"name": "Midwest", "country": "US", "risk_level": "low", "climate": "continental", "latitude": 41.8781, "longitude": -87.6298},
        {"name": "South", "country": "US", "risk_level": "medium", "climate": "subtropical", "latitude": 29.7604, "longitude": -95.3698},
        {"name": "Mexico", "country": "MX", "risk_level": "high", "climate": "tropical", "latitude": 19.4326, "longitude": -99.1332},
    ]


@pytest.fixture
def small_graph_records():
    """Small deterministic graph (5 nodes) for algorithm tests.

    Graph: S1 --10--> W1 --5--> DC1 --3--> Store1
                                DC1 --8--> Store2
           S1 --20--> W2 --2--> DC1

    Shortest S1->Store1 by cost: S1->W1->DC1->Store1 = 18
    Shortest S1->Store1 via W2:  S1->W2->DC1->Store1 = 25
    """
    return {
        "nodes": [
            {"id": "S1", "label": "Supplier", "name": "Supplier-1", "latitude": 37.0, "longitude": -122.0},
            {"id": "W1", "label": "Warehouse", "name": "Warehouse-1", "latitude": 38.0, "longitude": -121.0},
            {"id": "W2", "label": "Warehouse", "name": "Warehouse-2", "latitude": 36.0, "longitude": -120.0},
            {"id": "DC1", "label": "DC", "name": "DC-Central", "latitude": 39.0, "longitude": -119.0},
            {"id": "Store1", "label": "Store", "name": "Store-42", "latitude": 40.0, "longitude": -118.0},
            {"id": "Store2", "label": "Store", "name": "Store-99", "latitude": 41.0, "longitude": -117.0},
        ],
        "edges": [
            {"source": "S1", "target": "W1", "type": "SHIPS_TO", "cost": 10, "transit_days": 2, "distance_km": 100, "carbon": 50},
            {"source": "S1", "target": "W2", "type": "SHIPS_TO", "cost": 20, "transit_days": 1, "distance_km": 80, "carbon": 40},
            {"source": "W1", "target": "DC1", "type": "FEEDS", "cost": 5, "transit_days": 1, "distance_km": 50, "carbon": 25},
            {"source": "W2", "target": "DC1", "type": "FEEDS", "cost": 2, "transit_days": 1, "distance_km": 30, "carbon": 15},
            {"source": "DC1", "target": "Store1", "type": "DELIVERS_TO", "cost": 3, "transit_days": 1, "distance_km": 20, "carbon": 10},
            {"source": "DC1", "target": "Store2", "type": "DELIVERS_TO", "cost": 8, "transit_days": 2, "distance_km": 60, "carbon": 30},
        ],
    }
```

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: project scaffolding — config, docker-compose, conftest"
```

---

### Task 2: Pydantic models

**Files:**
- Create: `supply_chain_kg/models.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: Write failing tests for models**

```python
# tests/test_models.py
import pytest
from supply_chain_kg.models import (
    Region, Supplier, Product, Warehouse, DC, Store, Carrier,
    PathResult, CriticalNode, BottleneckNode, RiskAssessment,
    RemoveNode, RemoveEdge, AddNode, ModifyWeight, Scenario,
    SimulationResult, ComparisonMatrix,
)


class TestNodeModels:
    def test_region_valid(self):
        r = Region(name="West Coast", country="US", risk_level="medium", climate="temperate", latitude=37.77, longitude=-122.42)
        assert r.name == "West Coast"
        assert r.risk_level == "medium"

    def test_region_invalid_risk_level(self):
        with pytest.raises(ValueError):
            Region(name="X", country="US", risk_level="extreme", climate="temperate", latitude=0, longitude=0)

    def test_supplier_valid(self):
        s = Supplier(name="MexFarms", tier=1, quality_score=85, financial_health=90, lead_time_days=5)
        assert s.tier == 1
        assert 0 <= s.quality_score <= 100

    def test_supplier_invalid_tier(self):
        with pytest.raises(ValueError):
            Supplier(name="X", tier=4, quality_score=50, financial_health=50, lead_time_days=5)

    def test_product_valid(self):
        p = Product(name="Avocado", category="produce", sku="AVO-001", perishable=True, shelf_life_days=7)
        assert p.perishable is True

    def test_warehouse_valid(self):
        w = Warehouse(name="WH-West", type="distribution", capacity=10000, current_utilization=65.5, latitude=37.0, longitude=-122.0)
        assert 0 <= w.current_utilization <= 100

    def test_dc_valid(self):
        dc = DC(name="DC-Central", capacity=50000, cold_chain=True, automation_level="high", latitude=39.0, longitude=-119.0)
        assert dc.cold_chain is True

    def test_store_valid(self):
        st = Store(name="Store-42", size="large", daily_demand=500, latitude=40.0, longitude=-118.0)
        assert st.size == "large"

    def test_carrier_valid(self):
        c = Carrier(name="FastFreight", type="truck", capacity=20000, reliability_score=92, carbon_per_km=0.5)
        assert c.type == "truck"


class TestAlgorithmModels:
    def test_path_result(self):
        pr = PathResult(nodes=["S1", "W1", "DC1"], total_cost=15.0, total_distance=150.0, total_time=3, total_carbon=75.0)
        assert len(pr.nodes) == 3

    def test_remove_node(self):
        m = RemoveNode(node_id="DC1")
        assert m.node_id == "DC1"

    def test_modify_weight(self):
        m = ModifyWeight(edge_filter={"rel_type": "SHIPS_TO"}, weight="cost", factor=1.3)
        assert m.factor == 1.3

    def test_scenario(self):
        s = Scenario(name="DC closure", modifications=[RemoveNode(node_id="DC1")])
        assert len(s.modifications) == 1
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_models.py -v
```

Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Write models.py**

```python
# supply_chain_kg/models.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# --- Node Models ---

class Region(BaseModel):
    name: str
    country: str
    risk_level: Literal["low", "medium", "high"]
    climate: str
    latitude: float
    longitude: float


class Supplier(BaseModel):
    name: str
    tier: Literal[1, 2, 3]
    quality_score: int = Field(ge=0, le=100)
    financial_health: int = Field(ge=0, le=100)
    lead_time_days: int = Field(ge=1)


class Product(BaseModel):
    name: str
    category: Literal["produce", "dairy", "meat", "frozen", "dry"]
    sku: str
    perishable: bool
    shelf_life_days: int = Field(ge=1)


class Warehouse(BaseModel):
    name: str
    type: Literal["raw_material", "distribution"]
    capacity: int = Field(ge=1)
    current_utilization: float = Field(ge=0, le=100)
    latitude: float
    longitude: float


class DC(BaseModel):
    name: str
    capacity: int = Field(ge=1)
    cold_chain: bool
    automation_level: Literal["low", "medium", "high"]
    latitude: float
    longitude: float


class Store(BaseModel):
    name: str
    size: Literal["small", "medium", "large"]
    daily_demand: int = Field(ge=1)
    latitude: float
    longitude: float


class Carrier(BaseModel):
    name: str
    type: Literal["truck", "rail", "ocean", "air"]
    capacity: int = Field(ge=1)
    reliability_score: int = Field(ge=0, le=100)
    carbon_per_km: float = Field(ge=0)


# --- Algorithm Result Models ---

class PathResult(BaseModel):
    nodes: list[str]
    total_cost: float
    total_distance: float
    total_time: int
    total_carbon: float


class ComparisonResult(BaseModel):
    source: str
    target: str
    routes: dict[str, PathResult]  # weight_name -> path


class CriticalNode(BaseModel):
    node_id: str
    label: str
    name: str
    pagerank_score: float


class BottleneckNode(BaseModel):
    node_id: str
    label: str
    name: str
    betweenness_score: float


class RiskAssessment(BaseModel):
    node_id: str
    label: str
    name: str
    betweenness_score: float
    stores_disconnected: int
    total_stores: int
    severity: Literal["CRITICAL", "WARNING", "OK"]


# --- Simulation Models ---

EdgeSpec = tuple[str, str, dict[str, Any]]  # (target_id, rel_type, properties)


@dataclass
class RemoveNode:
    node_id: str


@dataclass
class RemoveEdge:
    source_id: str
    target_id: str


@dataclass
class AddNode:
    label: str
    properties: dict[str, Any]
    connect_to: list[EdgeSpec] = field(default_factory=list)


@dataclass
class ModifyWeight:
    edge_filter: dict[str, Any]
    weight: str
    factor: float


Modification = RemoveNode | RemoveEdge | AddNode | ModifyWeight


@dataclass
class Scenario:
    name: str
    modifications: list[Modification]


class SimulationResult(BaseModel):
    scenario_name: str
    baseline_metrics: dict[str, float]
    scenario_metrics: dict[str, float]
    deltas: dict[str, float]


class ComparisonMatrix(BaseModel):
    scenario_names: list[str]
    metrics: list[str]
    values: list[dict[str, float]]  # one dict per scenario
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_models.py -v
```

Expected: 13 PASSED

- [ ] **Step 5: Commit**

```bash
git add supply_chain_kg/models.py tests/test_models.py
git commit -m "feat: add Pydantic models for nodes, algorithms, simulation"
```

---

### Task 3: Neo4j client + schema

**Files:**
- Create: `supply_chain_kg/graph/client.py`
- Create: `supply_chain_kg/graph/schema.py`
- Create: `tests/test_client.py`

- [ ] **Step 1: Write failing tests for client**

```python
# tests/test_client.py
import pytest
from unittest.mock import MagicMock, patch
from supply_chain_kg.graph.client import GraphClient


class TestGraphClient:
    def test_init(self, mock_driver):
        driver, _ = mock_driver
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            assert client.driver is not None

    def test_execute_read(self, mock_driver):
        driver, session = mock_driver
        session.run.return_value = [{"n": "test"}]
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            result = client.execute_read("MATCH (n) RETURN n LIMIT 1")
            assert result is not None

    def test_execute_write(self, mock_driver):
        driver, session = mock_driver
        session.run.return_value = MagicMock(consume=MagicMock())
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            client.execute_write("CREATE (n:Test {name: $name})", {"name": "test"})

    def test_close(self, mock_driver):
        driver, _ = mock_driver
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            client.close()
            driver.close.assert_called_once()

    def test_node_count(self, mock_driver):
        driver, session = mock_driver
        session.run.return_value = [MagicMock(data=lambda: {"count": 42})]
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            count = client.node_count("Supplier")
            assert count == 42

    def test_clear_database(self, mock_driver):
        driver, session = mock_driver
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            client.clear_database()
            session.run.assert_called()

    def test_gds_version(self, mock_driver):
        driver, session = mock_driver
        session.run.return_value = [MagicMock(data=lambda: {"version": "2.6.0"})]
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            client = GraphClient("bolt://localhost:7688", "neo4j", "password")
            version = client.gds_version()
            assert version == "2.6.0"

    def test_context_manager(self, mock_driver):
        driver, _ = mock_driver
        with patch("supply_chain_kg.graph.client.GraphDatabase.driver", return_value=driver):
            with GraphClient("bolt://localhost:7688", "neo4j", "password") as client:
                assert client.driver is not None
            driver.close.assert_called_once()
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_client.py -v
```

- [ ] **Step 3: Write client.py**

```python
# supply_chain_kg/graph/client.py
from __future__ import annotations

from typing import Any

from neo4j import GraphDatabase


class GraphClient:
    def __init__(self, uri: str, user: str, password: str) -> None:
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        self.driver.close()

    def __enter__(self) -> GraphClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def execute_read(self, query: str, params: dict[str, Any] | None = None) -> list[dict]:
        with self.driver.session() as session:
            result = session.run(query, params or {})
            return [record.data() for record in result]

    def execute_write(self, query: str, params: dict[str, Any] | None = None) -> None:
        with self.driver.session() as session:
            session.run(query, params or {}).consume()

    def node_count(self, label: str) -> int:
        result = self.execute_read(f"MATCH (n:{label}) RETURN count(n) AS count")
        return result[0]["count"] if result else 0

    def clear_database(self) -> None:
        self.execute_write("MATCH (n) DETACH DELETE n")

    def gds_version(self) -> str:
        result = self.execute_read("CALL gds.version() YIELD version RETURN version")
        return result[0]["version"] if result else "unknown"
```

- [ ] **Step 4: Write schema.py**

```python
# supply_chain_kg/graph/schema.py
from __future__ import annotations

from supply_chain_kg.graph.client import GraphClient

CONSTRAINTS = [
    "CREATE CONSTRAINT region_name IF NOT EXISTS FOR (r:Region) REQUIRE r.name IS UNIQUE",
    "CREATE CONSTRAINT supplier_name IF NOT EXISTS FOR (s:Supplier) REQUIRE s.name IS UNIQUE",
    "CREATE CONSTRAINT product_sku IF NOT EXISTS FOR (p:Product) REQUIRE p.sku IS UNIQUE",
    "CREATE CONSTRAINT warehouse_name IF NOT EXISTS FOR (w:Warehouse) REQUIRE w.name IS UNIQUE",
    "CREATE CONSTRAINT dc_name IF NOT EXISTS FOR (d:DC) REQUIRE d.name IS UNIQUE",
    "CREATE CONSTRAINT store_name IF NOT EXISTS FOR (s:Store) REQUIRE s.name IS UNIQUE",
    "CREATE CONSTRAINT carrier_name IF NOT EXISTS FOR (c:Carrier) REQUIRE c.name IS UNIQUE",
]

INDEXES = [
    "CREATE INDEX supplier_tier IF NOT EXISTS FOR (s:Supplier) ON (s.tier)",
    "CREATE INDEX product_category IF NOT EXISTS FOR (p:Product) ON (p.category)",
    "CREATE INDEX region_risk IF NOT EXISTS FOR (r:Region) ON (r.risk_level)",
]


def create_schema(client: GraphClient) -> None:
    for constraint in CONSTRAINTS:
        client.execute_write(constraint)
    for index in INDEXES:
        client.execute_write(index)


def create_gds_projection(client: GraphClient, name: str = "supply-chain") -> None:
    drop_query = f"CALL gds.graph.drop('{name}', false)"
    client.execute_write(drop_query)

    projection_query = f"""
    CALL gds.graph.project(
        '{name}',
        ['Supplier', 'Warehouse', 'DC', 'Store', 'Carrier'],
        {{
            SHIPS_TO: {{properties: ['cost', 'transit_days', 'distance_km', 'carbon']}},
            FEEDS: {{properties: ['cost', 'transit_days', 'distance_km', 'carbon']}},
            DELIVERS_TO: {{properties: ['cost', 'transit_days', 'distance_km', 'carbon']}},
            DEPENDS_ON: {{type: 'DEPENDS_ON'}},
            BACKUP_FOR: {{type: 'BACKUP_FOR'}}
        }}
    )
    """
    client.execute_write(projection_query)


def drop_gds_projection(client: GraphClient, name: str = "supply-chain") -> None:
    client.execute_write(f"CALL gds.graph.drop('{name}', false)")
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_client.py -v
```

Expected: 8 PASSED

- [ ] **Step 6: Commit**

```bash
git add supply_chain_kg/graph/ tests/test_client.py
git commit -m "feat: add Neo4j client wrapper and schema management"
```

---

## Chunk 2: Data Generation (Tasks 4-5)

### Task 4: Seed data + generator

**Files:**
- Create: `supply_chain_kg/data/seed_data.py`
- Create: `supply_chain_kg/data/generator.py`
- Create: `tests/test_generator.py`

- [ ] **Step 1: Write seed_data.py**

```python
# supply_chain_kg/data/seed_data.py
REGIONS = [
    {"name": "West Coast", "country": "US", "risk_level": "low", "climate": "temperate", "latitude": 37.77, "longitude": -122.42},
    {"name": "East Coast", "country": "US", "risk_level": "low", "climate": "temperate", "latitude": 40.71, "longitude": -74.01},
    {"name": "Midwest", "country": "US", "risk_level": "low", "climate": "continental", "latitude": 41.88, "longitude": -87.63},
    {"name": "South", "country": "US", "risk_level": "medium", "climate": "subtropical", "latitude": 29.76, "longitude": -95.37},
    {"name": "Southwest", "country": "US", "risk_level": "medium", "climate": "arid", "latitude": 33.45, "longitude": -112.07},
    {"name": "Pacific NW", "country": "US", "risk_level": "low", "climate": "oceanic", "latitude": 47.61, "longitude": -122.33},
    {"name": "Mexico Central", "country": "MX", "risk_level": "high", "climate": "tropical", "latitude": 19.43, "longitude": -99.13},
    {"name": "Mexico North", "country": "MX", "risk_level": "medium", "climate": "arid", "latitude": 25.67, "longitude": -100.31},
    {"name": "Canada West", "country": "CA", "risk_level": "low", "climate": "continental", "latitude": 49.28, "longitude": -123.12},
    {"name": "Canada East", "country": "CA", "risk_level": "low", "climate": "continental", "latitude": 43.65, "longitude": -79.38},
]

PRODUCT_CATEGORIES = {
    "produce": ["Avocado", "Lettuce", "Tomato", "Banana", "Apple", "Orange", "Strawberry", "Grape", "Pepper", "Onion"],
    "dairy": ["Milk", "Cheese", "Yogurt", "Butter", "Cream", "Ice Cream", "Sour Cream", "Cottage Cheese", "Whey", "Kefir"],
    "meat": ["Chicken", "Beef", "Pork", "Turkey", "Salmon", "Shrimp", "Lamb", "Sausage", "Bacon", "Ham"],
    "frozen": ["Pizza", "Vegetables Mix", "Berries", "Fish Sticks", "Waffles", "Burritos", "Nuggets", "Pie", "Fries", "Dumplings"],
    "dry": ["Rice", "Pasta", "Cereal", "Flour", "Sugar", "Coffee", "Tea", "Crackers", "Chips", "Nuts"],
}

CARRIER_TYPES = ["truck", "rail", "ocean", "air"]

WAREHOUSE_TYPES = ["raw_material", "distribution"]

STORE_SIZES = ["small", "medium", "large"]
```

- [ ] **Step 2: Write failing tests for generator**

```python
# tests/test_generator.py
import pytest
from supply_chain_kg.data.generator import SupplyChainGenerator
from supply_chain_kg.config import Settings


class TestSupplyChainGenerator:
    @pytest.fixture
    def generator(self):
        settings = Settings(
            num_regions=10, num_suppliers=20, num_products=10,
            num_warehouses=8, num_dcs=4, num_stores=30, num_carriers=6,
        )
        return SupplyChainGenerator(settings, seed=42)

    def test_generate_regions(self, generator):
        regions = generator.generate_regions()
        assert len(regions) == 10
        assert all(r.latitude != 0 for r in regions)

    def test_generate_suppliers(self, generator):
        generator.generate_regions()
        suppliers = generator.generate_suppliers()
        assert len(suppliers) == 20
        assert all(1 <= s.tier <= 3 for s in suppliers)
        assert all(0 <= s.quality_score <= 100 for s in suppliers)

    def test_generate_products(self, generator):
        products = generator.generate_products()
        assert len(products) == 10
        assert all(p.sku.startswith(p.category[:3].upper()) for p in products)

    def test_generate_warehouses(self, generator):
        generator.generate_regions()
        warehouses = generator.generate_warehouses()
        assert len(warehouses) == 8

    def test_generate_dcs(self, generator):
        generator.generate_regions()
        dcs = generator.generate_dcs()
        assert len(dcs) == 4

    def test_generate_stores(self, generator):
        generator.generate_regions()
        stores = generator.generate_stores()
        assert len(stores) == 30

    def test_generate_carriers(self, generator):
        carriers = generator.generate_carriers()
        assert len(carriers) == 6

    def test_generate_edges(self, generator):
        generator.generate_all_nodes()
        edges = generator.generate_edges()
        assert len(edges) > 50
        weighted_types = {"SHIPS_TO", "FEEDS", "DELIVERS_TO"}
        for e in edges:
            if e["type"] in weighted_types:
                assert "cost" in e
                assert "transit_days" in e
                assert "distance_km" in e
                assert "carbon" in e

    def test_generate_all(self, generator):
        data = generator.generate_all()
        assert "nodes" in data
        assert "edges" in data
        assert len(data["nodes"]) > 50

    def test_deterministic_with_seed(self):
        s1 = Settings(num_regions=5, num_suppliers=10, num_products=5, num_warehouses=4, num_dcs=2, num_stores=10, num_carriers=3)
        g1 = SupplyChainGenerator(s1, seed=42)
        g2 = SupplyChainGenerator(s1, seed=42)
        d1 = g1.generate_all()
        d2 = g2.generate_all()
        assert len(d1["nodes"]) == len(d2["nodes"])
        assert len(d1["edges"]) == len(d2["edges"])

    def test_tier_n_supplier_dependencies(self, generator):
        generator.generate_regions()
        generator.generate_suppliers()
        edges = generator.generate_edges()
        depends_on = [e for e in edges if e["type"] == "DEPENDS_ON"]
        assert len(depends_on) > 0

    def test_backup_suppliers_exist(self, generator):
        generator.generate_all_nodes()
        edges = generator.generate_edges()
        backup = [e for e in edges if e["type"] == "BACKUP_FOR"]
        assert len(backup) > 0
```

- [ ] **Step 3: Run tests — verify they fail**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_generator.py -v
```

- [ ] **Step 4: Write generator.py**

```python
# supply_chain_kg/data/generator.py
from __future__ import annotations

import math
import random
from typing import Any

from supply_chain_kg.config import Settings
from supply_chain_kg.data.seed_data import (
    CARRIER_TYPES, PRODUCT_CATEGORIES, REGIONS, STORE_SIZES, WAREHOUSE_TYPES,
)
from supply_chain_kg.models import (
    Carrier, DC, Product, Region, Store, Supplier, Warehouse,
)


class SupplyChainGenerator:
    def __init__(self, settings: Settings, seed: int = 42) -> None:
        self.settings = settings
        self.rng = random.Random(seed)
        self.regions: list[Region] = []
        self.suppliers: list[Supplier] = []
        self.products: list[Product] = []
        self.warehouses: list[Warehouse] = []
        self.dcs: list[DC] = []
        self.stores: list[Store] = []
        self.carriers: list[Carrier] = []

    def generate_regions(self) -> list[Region]:
        self.regions = [Region(**r) for r in REGIONS[: self.settings.num_regions]]
        return self.regions

    def generate_suppliers(self) -> list[Supplier]:
        self.suppliers = []
        for i in range(self.settings.num_suppliers):
            tier = self.rng.choices([1, 2, 3], weights=[0.4, 0.35, 0.25])[0]
            self.suppliers.append(Supplier(
                name=f"Supplier-{i+1:03d}",
                tier=tier,
                quality_score=self.rng.randint(40, 100),
                financial_health=self.rng.randint(30, 100),
                lead_time_days=self.rng.randint(1, 30),
            ))
        return self.suppliers

    def generate_products(self) -> list[Product]:
        self.products = []
        all_products = [(cat, name) for cat, names in PRODUCT_CATEGORIES.items() for name in names]
        selected = self.rng.sample(all_products, min(self.settings.num_products, len(all_products)))
        for i, (cat, name) in enumerate(selected):
            self.products.append(Product(
                name=name,
                category=cat,
                sku=f"{cat[:3].upper()}-{i+1:03d}",
                perishable=cat in ("produce", "dairy", "meat"),
                shelf_life_days=self.rng.randint(3, 365) if cat != "dry" else self.rng.randint(180, 730),
            ))
        return self.products

    def generate_warehouses(self) -> list[Warehouse]:
        self.warehouses = []
        for i in range(self.settings.num_warehouses):
            region = self.rng.choice(self.regions)
            self.warehouses.append(Warehouse(
                name=f"WH-{region.name[:4]}-{i+1:02d}",
                type=self.rng.choice(WAREHOUSE_TYPES),
                capacity=self.rng.randint(5000, 50000),
                current_utilization=round(self.rng.uniform(30, 95), 1),
                latitude=region.latitude + self.rng.uniform(-1, 1),
                longitude=region.longitude + self.rng.uniform(-1, 1),
            ))
        return self.warehouses

    def generate_dcs(self) -> list[DC]:
        self.dcs = []
        for i in range(self.settings.num_dcs):
            region = self.rng.choice(self.regions)
            self.dcs.append(DC(
                name=f"DC-{region.name[:4]}-{i+1:02d}",
                capacity=self.rng.randint(20000, 100000),
                cold_chain=self.rng.random() < 0.4,
                automation_level=self.rng.choice(["low", "medium", "high"]),
                latitude=region.latitude + self.rng.uniform(-0.5, 0.5),
                longitude=region.longitude + self.rng.uniform(-0.5, 0.5),
            ))
        return self.dcs

    def generate_stores(self) -> list[Store]:
        self.stores = []
        for i in range(self.settings.num_stores):
            region = self.rng.choice(self.regions)
            self.stores.append(Store(
                name=f"Store-{i+1:03d}",
                size=self.rng.choice(STORE_SIZES),
                daily_demand=self.rng.randint(100, 2000),
                latitude=region.latitude + self.rng.uniform(-2, 2),
                longitude=region.longitude + self.rng.uniform(-2, 2),
            ))
        return self.stores

    def generate_carriers(self) -> list[Carrier]:
        self.carriers = []
        for i in range(self.settings.num_carriers):
            ctype = self.rng.choice(CARRIER_TYPES)
            self.carriers.append(Carrier(
                name=f"Carrier-{ctype[:3].title()}-{i+1:02d}",
                type=ctype,
                capacity=self.rng.randint(5000, 40000),
                reliability_score=self.rng.randint(60, 100),
                carbon_per_km=round(self.rng.uniform(0.1, 2.0), 2),
            ))
        return self.carriers

    def generate_all_nodes(self) -> None:
        self.generate_regions()
        self.generate_suppliers()
        self.generate_products()
        self.generate_warehouses()
        self.generate_dcs()
        self.generate_stores()
        self.generate_carriers()

    def _haversine_km(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
        return R * 2 * math.asin(math.sqrt(a))

    def _weighted_edge(self, source_name: str, target_name: str, rel_type: str, src_lat: float, src_lon: float, dst_lat: float, dst_lon: float) -> dict[str, Any]:
        dist = round(self._haversine_km(src_lat, src_lon, dst_lat, dst_lon), 1)
        return {
            "source": source_name, "target": target_name, "type": rel_type,
            "cost": round(dist * self.rng.uniform(0.5, 2.0), 2),
            "transit_days": max(1, int(dist / self.rng.uniform(300, 800))),
            "distance_km": dist,
            "carbon": round(dist * self.rng.uniform(0.1, 0.8), 2),
        }

    def generate_edges(self) -> list[dict[str, Any]]:
        edges: list[dict[str, Any]] = []

        # LOCATED_IN: all entities -> their region
        for region in self.regions:
            edges.append({"source": region.name, "target": region.name, "type": "LOCATED_IN"})

        # SUPPLIES: each supplier -> 2-5 random products
        for supplier in self.suppliers:
            products = self.rng.sample(self.products, min(self.rng.randint(2, 5), len(self.products)))
            for product in products:
                edges.append({
                    "source": supplier.name, "target": product.name, "type": "SUPPLIES",
                    "lead_time": supplier.lead_time_days, "cost_per_unit": round(self.rng.uniform(0.5, 50.0), 2),
                    "min_order_qty": self.rng.randint(100, 5000),
                })

        # SHIPS_TO: supplier -> 1-3 warehouses (weighted)
        for supplier in self.suppliers:
            warehouses = self.rng.sample(self.warehouses, min(self.rng.randint(1, 3), len(self.warehouses)))
            region = self.rng.choice(self.regions)
            for wh in warehouses:
                edges.append(self._weighted_edge(supplier.name, wh.name, "SHIPS_TO", region.latitude, region.longitude, wh.latitude, wh.longitude))

        # FEEDS: warehouse -> 1-3 DCs (weighted)
        for wh in self.warehouses:
            dcs = self.rng.sample(self.dcs, min(self.rng.randint(1, 3), len(self.dcs)))
            for dc in dcs:
                edges.append(self._weighted_edge(wh.name, dc.name, "FEEDS", wh.latitude, wh.longitude, dc.latitude, dc.longitude))

        # DELIVERS_TO: DC -> 5-20 stores (weighted)
        for dc in self.dcs:
            stores = self.rng.sample(self.stores, min(self.rng.randint(5, 20), len(self.stores)))
            for store in stores:
                edges.append(self._weighted_edge(dc.name, store.name, "DELIVERS_TO", dc.latitude, dc.longitude, store.latitude, store.longitude))

        # OPERATED_BY: warehouses/DCs/stores -> carriers
        for entity in [*self.warehouses, *self.dcs]:
            carriers = self.rng.sample(self.carriers, min(self.rng.randint(1, 3), len(self.carriers)))
            for carrier in carriers:
                edges.append({
                    "source": entity.name, "target": carrier.name, "type": "OPERATED_BY",
                    "cost_per_km": round(self.rng.uniform(0.5, 3.0), 2),
                    "speed": self.rng.randint(40, 120),
                    "reliability": carrier.reliability_score,
                })

        # DEPENDS_ON: tier-1 -> tier-2 -> tier-3
        tier1 = [s for s in self.suppliers if s.tier == 1]
        tier2 = [s for s in self.suppliers if s.tier == 2]
        tier3 = [s for s in self.suppliers if s.tier == 3]
        for s1 in tier1:
            deps = self.rng.sample(tier2, min(self.rng.randint(1, 3), len(tier2)))
            for s2 in deps:
                edges.append({"source": s1.name, "target": s2.name, "type": "DEPENDS_ON"})
        for s2 in tier2:
            deps = self.rng.sample(tier3, min(self.rng.randint(1, 2), len(tier3)))
            for s3 in deps:
                edges.append({"source": s2.name, "target": s3.name, "type": "DEPENDS_ON"})

        # BACKUP_FOR: ~20% of suppliers have a backup
        for supplier in self.suppliers:
            if self.rng.random() < 0.2:
                same_tier = [s for s in self.suppliers if s.tier == supplier.tier and s.name != supplier.name]
                if same_tier:
                    backup = self.rng.choice(same_tier)
                    edges.append({"source": backup.name, "target": supplier.name, "type": "BACKUP_FOR"})

        return edges

    def generate_all(self) -> dict[str, Any]:
        self.generate_all_nodes()
        edges = self.generate_edges()
        nodes = []
        for region in self.regions:
            nodes.append({"label": "Region", **region.model_dump()})
        for supplier in self.suppliers:
            nodes.append({"label": "Supplier", **supplier.model_dump()})
        for product in self.products:
            nodes.append({"label": "Product", **product.model_dump()})
        for wh in self.warehouses:
            nodes.append({"label": "Warehouse", **wh.model_dump()})
        for dc in self.dcs:
            nodes.append({"label": "DC", **dc.model_dump()})
        for store in self.stores:
            nodes.append({"label": "Store", **store.model_dump()})
        for carrier in self.carriers:
            nodes.append({"label": "Carrier", **carrier.model_dump()})
        return {"nodes": nodes, "edges": edges}
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_generator.py -v
```

Expected: 12 PASSED

- [ ] **Step 6: Commit**

```bash
git add supply_chain_kg/data/ tests/test_generator.py
git commit -m "feat: add seed data and synthetic graph generator"
```

---

### Task 5: Graph loader + base queries

**Files:**
- Create: `supply_chain_kg/graph/loader.py`
- Create: `supply_chain_kg/graph/queries.py`
- Create: `tests/test_queries.py`

- [ ] **Step 1: Write loader.py**

```python
# supply_chain_kg/graph/loader.py
from __future__ import annotations

from typing import Any

from supply_chain_kg.graph.client import GraphClient


def load_nodes(client: GraphClient, nodes: list[dict[str, Any]]) -> int:
    count = 0
    for node in nodes:
        label = node.pop("label")
        props = ", ".join(f"{k}: ${k}" for k in node)
        query = f"MERGE (n:{label} {{name: $name}}) SET n += {{{props}}}"
        client.execute_write(query, node)
        node["label"] = label
        count += 1
    return count


def load_edges(client: GraphClient, edges: list[dict[str, Any]]) -> int:
    count = 0
    for edge in edges:
        rel_type = edge["type"]
        source = edge["source"]
        target = edge["target"]
        props = {k: v for k, v in edge.items() if k not in ("type", "source", "target")}
        props_str = ", ".join(f"{k}: ${k}" for k in props) if props else ""
        set_clause = f" SET r += {{{props_str}}}" if props_str else ""
        query = f"""
        MATCH (a {{name: $source}}), (b {{name: $target}})
        MERGE (a)-[r:{rel_type}]->(b){set_clause}
        """
        client.execute_write(query, {"source": source, "target": target, **props})
        count += 1
    return count


def load_graph(client: GraphClient, data: dict[str, Any]) -> dict[str, int]:
    node_count = load_nodes(client, data["nodes"])
    edge_count = load_edges(client, data["edges"])
    return {"nodes": node_count, "edges": edge_count}
```

- [ ] **Step 2: Write failing tests for queries**

```python
# tests/test_queries.py
import pytest
from unittest.mock import MagicMock, patch
from supply_chain_kg.graph.queries import (
    get_network_stats, get_nodes_by_label, get_neighbors,
    get_subgraph, get_supply_path,
)


class TestQueries:
    def test_get_network_stats(self, mock_driver):
        driver, session = mock_driver
        session.run.return_value = [MagicMock(data=lambda: {"label": "Supplier", "count": 80})]
        with patch("supply_chain_kg.graph.queries.GraphClient") as MockClient:
            client = MagicMock()
            client.execute_read.return_value = [{"label": "Supplier", "count": 80}]
            stats = get_network_stats(client)
            assert isinstance(stats, list)

    def test_get_nodes_by_label(self, mock_driver):
        driver, session = mock_driver
        client = MagicMock()
        client.execute_read.return_value = [
            {"name": "Supplier-001", "tier": 1, "quality_score": 85},
        ]
        nodes = get_nodes_by_label(client, "Supplier")
        assert len(nodes) == 1
        assert nodes[0]["name"] == "Supplier-001"

    def test_get_neighbors(self, mock_driver):
        driver, session = mock_driver
        client = MagicMock()
        client.execute_read.return_value = [
            {"neighbor": "WH-West-01", "rel_type": "SHIPS_TO", "props": {"cost": 10}},
        ]
        neighbors = get_neighbors(client, "Supplier-001")
        assert len(neighbors) == 1

    def test_get_subgraph(self, mock_driver):
        driver, session = mock_driver
        client = MagicMock()
        client.execute_read.return_value = [
            {"source": "S1", "target": "W1", "type": "SHIPS_TO"},
        ]
        subgraph = get_subgraph(client, node_labels=["Supplier", "Warehouse"], limit=50)
        assert isinstance(subgraph, list)

    def test_get_supply_path(self, mock_driver):
        driver, session = mock_driver
        client = MagicMock()
        client.execute_read.return_value = [
            {"path_nodes": ["S1", "W1", "DC1", "Store1"], "path_length": 3},
        ]
        path = get_supply_path(client, "S1", "Store1")
        assert path is not None
```

- [ ] **Step 3: Write queries.py**

```python
# supply_chain_kg/graph/queries.py
from __future__ import annotations

from typing import Any

from supply_chain_kg.graph.client import GraphClient


def get_network_stats(client: GraphClient) -> list[dict[str, Any]]:
    query = """
    CALL {
        MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count
    }
    RETURN label, count ORDER BY count DESC
    """
    return client.execute_read(query)


def get_nodes_by_label(client: GraphClient, label: str, limit: int = 100) -> list[dict[str, Any]]:
    query = f"MATCH (n:{label}) RETURN properties(n) AS props LIMIT $limit"
    results = client.execute_read(query, {"limit": limit})
    return [r["props"] for r in results]


def get_neighbors(client: GraphClient, node_name: str) -> list[dict[str, Any]]:
    query = """
    MATCH (n {name: $name})-[r]-(m)
    RETURN m.name AS neighbor, type(r) AS rel_type, properties(r) AS props
    """
    return client.execute_read(query, {"name": node_name})


def get_subgraph(client: GraphClient, node_labels: list[str] | None = None, limit: int = 100) -> list[dict[str, Any]]:
    if node_labels:
        label_filter = " OR ".join(f"'{l}' IN labels(a)" for l in node_labels)
        query = f"""
        MATCH (a)-[r]->(b)
        WHERE {label_filter}
        RETURN a.name AS source, b.name AS target, type(r) AS type, properties(r) AS props
        LIMIT $limit
        """
    else:
        query = """
        MATCH (a)-[r]->(b)
        RETURN a.name AS source, b.name AS target, type(r) AS type, properties(r) AS props
        LIMIT $limit
        """
    return client.execute_read(query, {"limit": limit})


def get_supply_path(client: GraphClient, source_name: str, target_name: str) -> dict[str, Any] | None:
    query = """
    MATCH path = shortestPath((a {name: $source})-[*..8]-(b {name: $target}))
    RETURN [n IN nodes(path) | n.name] AS path_nodes, length(path) AS path_length
    """
    results = client.execute_read(query, {"source": source_name, "target": target_name})
    return results[0] if results else None
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_queries.py -v
```

Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add supply_chain_kg/graph/loader.py supply_chain_kg/graph/queries.py tests/test_queries.py
git commit -m "feat: add graph loader and base Cypher queries"
```

---

## Chunk 3: Algorithms (Tasks 6-8)

### Task 6: Shortest path algorithms

**Files:**
- Create: `supply_chain_kg/algorithms/shortest_path.py`
- Create: `tests/test_shortest_path.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_shortest_path.py
import pytest
from unittest.mock import MagicMock
from supply_chain_kg.algorithms.shortest_path import (
    find_shortest_path, find_k_shortest_paths, compare_routes,
)
from supply_chain_kg.models import PathResult


class TestShortestPath:
    @pytest.fixture
    def mock_client(self):
        client = MagicMock()
        return client

    def test_dijkstra_returns_path_result(self, mock_client):
        mock_client.execute_read.return_value = [{
            "index": 0, "sourceNode": "S1", "targetNode": "Store1",
            "totalCost": 18.0, "nodeIds": [0, 1, 2, 3], "costs": [0, 10, 15, 18],
            "path_nodes": ["S1", "W1", "DC1", "Store1"],
        }]
        result = find_shortest_path(mock_client, "S1", "Store1", weight="cost", projection="test")
        assert isinstance(result, PathResult)
        assert result.total_cost > 0

    def test_dijkstra_unreachable(self, mock_client):
        mock_client.execute_read.return_value = []
        result = find_shortest_path(mock_client, "S1", "Isolated", weight="cost", projection="test")
        assert result is None

    def test_dijkstra_by_transit_days(self, mock_client):
        mock_client.execute_read.return_value = [{
            "index": 0, "sourceNode": "S1", "targetNode": "Store1",
            "totalCost": 4.0, "nodeIds": [0, 1, 2, 3], "costs": [0, 2, 3, 4],
            "path_nodes": ["S1", "W2", "DC1", "Store1"],
        }]
        result = find_shortest_path(mock_client, "S1", "Store1", weight="transit_days", projection="test")
        assert result is not None
        assert result.total_cost == 4.0

    def test_k_shortest_paths(self, mock_client):
        mock_client.execute_read.return_value = [
            {"index": 0, "totalCost": 18.0, "path_nodes": ["S1", "W1", "DC1", "Store1"]},
            {"index": 1, "totalCost": 25.0, "path_nodes": ["S1", "W2", "DC1", "Store1"]},
        ]
        results = find_k_shortest_paths(mock_client, "S1", "Store1", k=3, weight="cost", projection="test")
        assert len(results) == 2
        assert results[0].total_cost < results[1].total_cost

    def test_k_shortest_returns_empty_for_unreachable(self, mock_client):
        mock_client.execute_read.return_value = []
        results = find_k_shortest_paths(mock_client, "S1", "Isolated", k=3, weight="cost", projection="test")
        assert results == []

    def test_compare_routes(self, mock_client):
        def side_effect(query, params=None):
            weight = "cost"
            for w in ["cost", "transit_days", "carbon"]:
                if w in query:
                    weight = w
                    break
            return [{
                "totalCost": {"cost": 18.0, "transit_days": 4.0, "carbon": 85.0}[weight],
                "path_nodes": ["S1", "W1", "DC1", "Store1"],
            }]
        mock_client.execute_read.side_effect = side_effect
        result = compare_routes(mock_client, "S1", "Store1", weights=["cost", "transit_days", "carbon"], projection="test")
        assert len(result.routes) == 3
        assert "cost" in result.routes
        assert "transit_days" in result.routes
        assert "carbon" in result.routes

    def test_dijkstra_by_distance(self, mock_client):
        mock_client.execute_read.return_value = [{
            "totalCost": 170.0,
            "path_nodes": ["S1", "W1", "DC1", "Store1"],
        }]
        result = find_shortest_path(mock_client, "S1", "Store1", weight="distance_km", projection="test")
        assert result is not None

    def test_compare_routes_source_target_set(self, mock_client):
        mock_client.execute_read.return_value = [{
            "totalCost": 18.0, "path_nodes": ["S1", "W1", "DC1", "Store1"],
        }]
        result = compare_routes(mock_client, "S1", "Store1", weights=["cost"], projection="test")
        assert result.source == "S1"
        assert result.target == "Store1"
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_shortest_path.py -v
```

- [ ] **Step 3: Write shortest_path.py**

```python
# supply_chain_kg/algorithms/shortest_path.py
from __future__ import annotations

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.models import ComparisonResult, PathResult


def find_shortest_path(
    client: GraphClient,
    source: str,
    target: str,
    weight: str = "cost",
    projection: str = "supply-chain",
) -> PathResult | None:
    query = f"""
    MATCH (s {{name: $source}}), (t {{name: $target}})
    CALL gds.shortestPath.dijkstra.stream('{projection}', {{
        sourceNode: s,
        targetNode: t,
        relationshipWeightProperty: '{weight}'
    }})
    YIELD index, sourceNode, targetNode, totalCost, nodeIds, costs, path
    WITH totalCost, [n IN nodes(path) | n.name] AS path_nodes
    RETURN totalCost, path_nodes
    """
    results = client.execute_read(query, {"source": source, "target": target})
    if not results:
        return None
    row = results[0]
    return PathResult(
        nodes=row["path_nodes"],
        total_cost=row["totalCost"],
        total_distance=row.get("totalCost", 0),
        total_time=int(row.get("totalCost", 0)),
        total_carbon=row.get("totalCost", 0),
    )


def find_k_shortest_paths(
    client: GraphClient,
    source: str,
    target: str,
    k: int = 3,
    weight: str = "cost",
    projection: str = "supply-chain",
) -> list[PathResult]:
    query = f"""
    MATCH (s {{name: $source}}), (t {{name: $target}})
    CALL gds.shortestPath.yens.stream('{projection}', {{
        sourceNode: s,
        targetNode: t,
        relationshipWeightProperty: '{weight}',
        k: $k
    }})
    YIELD index, totalCost, path
    WITH index, totalCost, [n IN nodes(path) | n.name] AS path_nodes
    RETURN index, totalCost, path_nodes
    ORDER BY totalCost ASC
    """
    results = client.execute_read(query, {"source": source, "target": target, "k": k})
    return [
        PathResult(
            nodes=row["path_nodes"],
            total_cost=row["totalCost"],
            total_distance=row["totalCost"],
            total_time=int(row["totalCost"]),
            total_carbon=row["totalCost"],
        )
        for row in results
    ]


def compare_routes(
    client: GraphClient,
    source: str,
    target: str,
    weights: list[str] | None = None,
    projection: str = "supply-chain",
) -> ComparisonResult:
    if weights is None:
        weights = ["cost", "transit_days", "carbon"]
    routes: dict[str, PathResult] = {}
    for weight in weights:
        result = find_shortest_path(client, source, target, weight=weight, projection=projection)
        if result:
            routes[weight] = result
    return ComparisonResult(source=source, target=target, routes=routes)
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_shortest_path.py -v
```

Expected: 9 PASSED

- [ ] **Step 5: Commit**

```bash
git add supply_chain_kg/algorithms/shortest_path.py tests/test_shortest_path.py
git commit -m "feat: add Dijkstra, Yen's K-shortest, route comparison"
```

---

### Task 7: Centrality algorithms

**Files:**
- Create: `supply_chain_kg/algorithms/centrality.py`
- Create: `tests/test_centrality.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_centrality.py
import pytest
from unittest.mock import MagicMock
from supply_chain_kg.algorithms.centrality import (
    find_critical_nodes, find_bottlenecks, detect_single_points_of_failure,
)
from supply_chain_kg.models import CriticalNode, BottleneckNode, RiskAssessment


class TestCentrality:
    @pytest.fixture
    def mock_client(self):
        return MagicMock()

    def test_pagerank_returns_critical_nodes(self, mock_client):
        mock_client.execute_read.return_value = [
            {"nodeId": 1, "name": "DC-Central", "label": "DC", "score": 0.85},
            {"nodeId": 2, "name": "WH-West", "label": "Warehouse", "score": 0.72},
        ]
        result = find_critical_nodes(mock_client, top_k=10, projection="test")
        assert len(result) == 2
        assert isinstance(result[0], CriticalNode)
        assert result[0].pagerank_score > result[1].pagerank_score

    def test_pagerank_with_label_filter(self, mock_client):
        mock_client.execute_read.return_value = [
            {"nodeId": 1, "name": "Supplier-001", "label": "Supplier", "score": 0.65},
        ]
        result = find_critical_nodes(mock_client, node_labels=["Supplier"], top_k=5, projection="test")
        assert len(result) == 1
        assert result[0].label == "Supplier"

    def test_betweenness_returns_bottlenecks(self, mock_client):
        mock_client.execute_read.return_value = [
            {"nodeId": 1, "name": "DC-Central", "label": "DC", "score": 150.5},
            {"nodeId": 2, "name": "WH-West", "label": "Warehouse", "score": 88.3},
        ]
        result = find_bottlenecks(mock_client, top_k=10, projection="test")
        assert len(result) == 2
        assert isinstance(result[0], BottleneckNode)
        assert result[0].betweenness_score > result[1].betweenness_score

    def test_spof_detection(self, mock_client):
        mock_client.execute_read.side_effect = [
            # First call: betweenness
            [{"nodeId": 1, "name": "DC-Central", "label": "DC", "score": 150.5}],
            # Second call: total stores
            [{"count": 200}],
            # Third call: reachable stores without DC-Central
            [{"count": 120}],
        ]
        result = detect_single_points_of_failure(mock_client, top_n=1, projection="test")
        assert len(result) == 1
        assert isinstance(result[0], RiskAssessment)
        assert result[0].stores_disconnected == 80
        assert result[0].severity == "CRITICAL"  # 80/200 = 40% > 20%

    def test_spof_warning_severity(self, mock_client):
        mock_client.execute_read.side_effect = [
            [{"nodeId": 1, "name": "WH-East", "label": "Warehouse", "score": 50.0}],
            [{"count": 200}],
            [{"count": 180}],  # 20 disconnected = 10% -> WARNING
        ]
        result = detect_single_points_of_failure(mock_client, top_n=1, projection="test")
        assert result[0].severity == "WARNING"

    def test_spof_ok_severity(self, mock_client):
        mock_client.execute_read.side_effect = [
            [{"nodeId": 1, "name": "WH-Small", "label": "Warehouse", "score": 10.0}],
            [{"count": 200}],
            [{"count": 195}],  # 5 disconnected = 2.5% -> OK
        ]
        result = detect_single_points_of_failure(mock_client, top_n=1, projection="test")
        assert result[0].severity == "OK"

    def test_empty_graph(self, mock_client):
        mock_client.execute_read.return_value = []
        result = find_critical_nodes(mock_client, projection="test")
        assert result == []

    def test_betweenness_empty(self, mock_client):
        mock_client.execute_read.return_value = []
        result = find_bottlenecks(mock_client, projection="test")
        assert result == []
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_centrality.py -v
```

- [ ] **Step 3: Write centrality.py**

```python
# supply_chain_kg/algorithms/centrality.py
from __future__ import annotations

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.models import BottleneckNode, CriticalNode, RiskAssessment


def find_critical_nodes(
    client: GraphClient,
    node_labels: list[str] | None = None,
    top_k: int = 10,
    projection: str = "supply-chain",
) -> list[CriticalNode]:
    label_filter = ""
    if node_labels:
        labels_str = " OR ".join(f"'{l}' IN labels(gds.util.asNode(nodeId))" for l in node_labels)
        label_filter = f"WHERE {labels_str}"

    query = f"""
    CALL gds.pageRank.stream('{projection}')
    YIELD nodeId, score
    WITH gds.util.asNode(nodeId) AS node, score
    {label_filter}
    RETURN elementId(node) AS nodeId, node.name AS name, labels(node)[0] AS label, score
    ORDER BY score DESC
    LIMIT $top_k
    """
    results = client.execute_read(query, {"top_k": top_k})
    return [
        CriticalNode(
            node_id=str(r["nodeId"]),
            label=r["label"],
            name=r["name"],
            pagerank_score=r["score"],
        )
        for r in results
    ]


def find_bottlenecks(
    client: GraphClient,
    top_k: int = 10,
    projection: str = "supply-chain",
) -> list[BottleneckNode]:
    query = f"""
    CALL gds.betweenness.stream('{projection}')
    YIELD nodeId, score
    WITH gds.util.asNode(nodeId) AS node, score
    RETURN elementId(node) AS nodeId, node.name AS name, labels(node)[0] AS label, score
    ORDER BY score DESC
    LIMIT $top_k
    """
    results = client.execute_read(query, {"top_k": top_k})
    return [
        BottleneckNode(
            node_id=str(r["nodeId"]),
            label=r["label"],
            name=r["name"],
            betweenness_score=r["score"],
        )
        for r in results
    ]


def detect_single_points_of_failure(
    client: GraphClient,
    product_sku: str | None = None,
    top_n: int = 5,
    projection: str = "supply-chain",
) -> list[RiskAssessment]:
    # Step 1: get top-N by betweenness
    bottlenecks = find_bottlenecks(client, top_k=top_n, projection=projection)
    if not bottlenecks:
        return []

    # Step 2: count total stores
    total_result = client.execute_read("MATCH (s:Store) RETURN count(s) AS count")
    total_stores = total_result[0]["count"] if total_result else 0
    if total_stores == 0:
        return []

    assessments: list[RiskAssessment] = []
    for bn in bottlenecks:
        # Step 3: count stores still reachable without this node
        reachable_query = """
        MATCH path = (sup:Supplier)-[:SHIPS_TO|FEEDS|DELIVERS_TO*..6]->(st:Store)
        WHERE NOT any(n IN nodes(path) WHERE n.name = $excluded_name)
        RETURN count(DISTINCT st) AS count
        """
        reachable_result = client.execute_read(reachable_query, {"excluded_name": bn.name})
        reachable = reachable_result[0]["count"] if reachable_result else 0
        disconnected = total_stores - reachable

        # Step 4: classify
        pct = disconnected / total_stores
        if pct > 0.20:
            severity = "CRITICAL"
        elif pct > 0.05:
            severity = "WARNING"
        else:
            severity = "OK"

        assessments.append(RiskAssessment(
            node_id=bn.node_id,
            label=bn.label,
            name=bn.name,
            betweenness_score=bn.betweenness_score,
            stores_disconnected=disconnected,
            total_stores=total_stores,
            severity=severity,
        ))

    return assessments
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_centrality.py -v
```

Expected: 9 PASSED

- [ ] **Step 5: Commit**

```bash
git add supply_chain_kg/algorithms/centrality.py tests/test_centrality.py
git commit -m "feat: add PageRank, Betweenness centrality, SPOF detection"
```

---

### Task 8: Simulation engine

**Files:**
- Create: `supply_chain_kg/algorithms/simulation.py`
- Create: `tests/test_simulation.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_simulation.py
import pytest
from unittest.mock import MagicMock, call
from supply_chain_kg.algorithms.simulation import (
    create_scenario, run_scenario, compare_scenarios,
    _apply_modifications, _collect_metrics, _cleanup_scenario,
)
from supply_chain_kg.models import (
    RemoveNode, RemoveEdge, AddNode, ModifyWeight,
    Scenario, SimulationResult, ComparisonMatrix,
)


class TestScenarioCreation:
    def test_create_remove_node_scenario(self):
        s = create_scenario("Close DC-Central", [RemoveNode(node_id="DC-Central")])
        assert s.name == "Close DC-Central"
        assert len(s.modifications) == 1

    def test_create_multi_modification_scenario(self):
        mods = [
            RemoveNode(node_id="DC-Central"),
            ModifyWeight(edge_filter={"rel_type": "SHIPS_TO"}, weight="cost", factor=1.3),
        ]
        s = create_scenario("Disruption + fuel spike", mods)
        assert len(s.modifications) == 2

    def test_create_add_node_scenario(self):
        s = create_scenario("New DC Nashville", [
            AddNode(label="DC", properties={"name": "DC-Nash", "capacity": 50000, "latitude": 36.16, "longitude": -86.78}, connect_to=[("Store-042", "DELIVERS_TO", {"cost": 5, "transit_days": 1, "distance_km": 50, "carbon": 25})]),
        ])
        assert len(s.modifications) == 1


class TestApplyModifications:
    @pytest.fixture
    def mock_client(self):
        return MagicMock()

    def test_apply_remove_node(self, mock_client):
        scenario = Scenario(name="test", modifications=[RemoveNode(node_id="DC-Central")])
        _apply_modifications(mock_client, scenario, scenario_id="sc-001")
        mock_client.execute_write.assert_called()

    def test_apply_modify_weight(self, mock_client):
        scenario = Scenario(name="test", modifications=[
            ModifyWeight(edge_filter={"rel_type": "SHIPS_TO"}, weight="cost", factor=1.3),
        ])
        _apply_modifications(mock_client, scenario, scenario_id="sc-001")
        mock_client.execute_write.assert_called()

    def test_apply_add_node(self, mock_client):
        scenario = Scenario(name="test", modifications=[
            AddNode(label="DC", properties={"name": "DC-New"}, connect_to=[]),
        ])
        _apply_modifications(mock_client, scenario, scenario_id="sc-001")
        mock_client.execute_write.assert_called()


class TestCollectMetrics:
    def test_collect_returns_dict(self):
        client = MagicMock()
        client.execute_read.side_effect = [
            [{"count": 200}],   # total stores
            [{"count": 180}],   # reachable stores
            [{"avg_cost": 25.5}],  # avg path cost
        ]
        metrics = _collect_metrics(client)
        assert "total_stores" in metrics
        assert "reachable_stores" in metrics
        assert "avg_path_cost" in metrics


class TestCleanup:
    def test_cleanup_removes_tagged_data(self):
        client = MagicMock()
        _cleanup_scenario(client, scenario_id="sc-001")
        mock_calls = client.execute_write.call_args_list
        assert len(mock_calls) >= 1


class TestRunScenario:
    def test_run_returns_simulation_result(self):
        client = MagicMock()
        client.execute_read.side_effect = [
            # baseline metrics
            [{"count": 200}], [{"count": 200}], [{"avg_cost": 20.0}],
            # scenario metrics
            [{"count": 200}], [{"count": 160}], [{"avg_cost": 35.0}],
        ]
        scenario = Scenario(name="test", modifications=[RemoveNode(node_id="DC-Central")])
        result = run_scenario(client, scenario)
        assert isinstance(result, SimulationResult)
        assert result.scenario_name == "test"
        assert "avg_path_cost" in result.deltas

    def test_run_scenario_cleans_up(self):
        client = MagicMock()
        client.execute_read.return_value = [{"count": 100}, {"avg_cost": 10.0}]
        scenario = Scenario(name="test", modifications=[RemoveNode(node_id="X")])
        run_scenario(client, scenario)
        # Verify cleanup was called (execute_write with scenario_id deletion)
        write_calls = [str(c) for c in client.execute_write.call_args_list]
        assert any("sc-" in c or "scenario" in c.lower() for c in write_calls)


class TestCompareScenarios:
    def test_compare_returns_matrix(self):
        client = MagicMock()
        client.execute_read.return_value = [{"count": 100}, {"avg_cost": 10.0}]
        scenarios = [
            Scenario(name="A", modifications=[RemoveNode(node_id="X")]),
            Scenario(name="B", modifications=[RemoveNode(node_id="Y")]),
        ]
        result = compare_scenarios(client, scenarios)
        assert isinstance(result, ComparisonMatrix)
        assert len(result.scenario_names) == 2
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_simulation.py -v
```

- [ ] **Step 3: Write simulation.py**

```python
# supply_chain_kg/algorithms/simulation.py
from __future__ import annotations

import uuid
from typing import Any

from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.models import (
    AddNode, ComparisonMatrix, ModifyWeight, RemoveEdge, RemoveNode,
    Scenario, SimulationResult,
)


def create_scenario(name: str, modifications: list) -> Scenario:
    return Scenario(name=name, modifications=modifications)


def _apply_modifications(client: GraphClient, scenario: Scenario, scenario_id: str) -> dict[str, Any]:
    """Apply scenario modifications to Neo4j, tagging with scenario_id. Returns snapshot for rollback."""
    snapshot: dict[str, Any] = {"modified_weights": [], "added_nodes": [], "removed_flags": []}

    for mod in scenario.modifications:
        if isinstance(mod, RemoveNode):
            # Tag node as removed (don't actually delete — we need it for metrics comparison)
            client.execute_write(
                "MATCH (n {name: $name}) SET n._scenario_id = $sid, n._removed = true",
                {"name": mod.node_id, "sid": scenario_id},
            )
            snapshot["removed_flags"].append(mod.node_id)

        elif isinstance(mod, RemoveEdge):
            client.execute_write(
                "MATCH (a {name: $source})-[r]->(b {name: $target}) SET r._scenario_id = $sid, r._removed = true",
                {"source": mod.source_id, "target": mod.target_id, "sid": scenario_id},
            )

        elif isinstance(mod, AddNode):
            props = {**mod.properties, "_scenario_id": scenario_id}
            props_str = ", ".join(f"{k}: ${k}" for k in props)
            client.execute_write(f"CREATE (n:{mod.label} {{{props_str}}})", props)
            snapshot["added_nodes"].append(mod.properties.get("name", ""))
            for target_id, rel_type, rel_props in mod.connect_to:
                edge_props = {**rel_props, "_scenario_id": scenario_id}
                ep_str = ", ".join(f"{k}: ${k}" for k in edge_props)
                client.execute_write(
                    f"MATCH (a {{name: $source}}), (b {{name: $target}}) CREATE (a)-[:{rel_type} {{{ep_str}}}]->(b)",
                    {"source": mod.properties.get("name", ""), "target": target_id, **edge_props},
                )

        elif isinstance(mod, ModifyWeight):
            rel_type = mod.edge_filter.get("rel_type", "SHIPS_TO")
            # Save original values
            originals = client.execute_read(
                f"MATCH ()-[r:{rel_type}]->() WHERE r._scenario_id IS NULL RETURN elementId(r) AS id, r.{mod.weight} AS val"
            )
            snapshot["modified_weights"].append({
                "rel_type": rel_type, "weight": mod.weight, "originals": originals,
            })
            client.execute_write(
                f"MATCH ()-[r:{rel_type}]->() SET r.{mod.weight} = r.{mod.weight} * $factor, r._scenario_id = $sid",
                {"factor": mod.factor, "sid": scenario_id},
            )

    return snapshot


def _collect_metrics(client: GraphClient) -> dict[str, float]:
    """Collect network health metrics."""
    metrics: dict[str, float] = {}

    total = client.execute_read("MATCH (s:Store) RETURN count(s) AS count")
    metrics["total_stores"] = total[0]["count"] if total else 0

    reachable = client.execute_read(
        "MATCH (s:Store) WHERE NOT s._removed = true "
        "AND EXISTS { MATCH (sup:Supplier)-[:SHIPS_TO|FEEDS|DELIVERS_TO*..6]->(s) "
        "WHERE NOT any(n IN nodes((sup)-[:SHIPS_TO|FEEDS|DELIVERS_TO*..6]->(s)) WHERE n._removed = true) } "
        "RETURN count(DISTINCT s) AS count"
    )
    metrics["reachable_stores"] = reachable[0]["count"] if reachable else 0

    avg_cost = client.execute_read(
        "MATCH ()-[r:DELIVERS_TO]->() WHERE NOT r._removed = true RETURN avg(r.cost) AS avg_cost"
    )
    metrics["avg_path_cost"] = avg_cost[0]["avg_cost"] if avg_cost and avg_cost[0]["avg_cost"] else 0

    if metrics["total_stores"] > 0:
        metrics["coverage_pct"] = round(metrics["reachable_stores"] / metrics["total_stores"] * 100, 1)
    else:
        metrics["coverage_pct"] = 0

    return metrics


def _cleanup_scenario(client: GraphClient, scenario_id: str) -> None:
    """Remove all scenario-tagged modifications."""
    # Delete added nodes and edges
    client.execute_write(
        "MATCH (n) WHERE n._scenario_id = $sid DETACH DELETE n",
        {"sid": scenario_id},
    )
    # Remove scenario tags and _removed flags from existing nodes
    client.execute_write(
        "MATCH (n) WHERE n._scenario_id = $sid REMOVE n._scenario_id, n._removed",
        {"sid": scenario_id},
    )
    # Remove scenario tags from existing edges
    client.execute_write(
        "MATCH ()-[r]->() WHERE r._scenario_id = $sid REMOVE r._scenario_id, r._removed",
        {"sid": scenario_id},
    )


def run_scenario(client: GraphClient, scenario: Scenario) -> SimulationResult:
    scenario_id = f"sc-{uuid.uuid4().hex[:8]}"

    # Baseline
    baseline = _collect_metrics(client)

    # Apply + measure
    _apply_modifications(client, scenario, scenario_id)
    scenario_metrics = _collect_metrics(client)

    # Cleanup
    _cleanup_scenario(client, scenario_id)

    # Deltas
    deltas = {k: round(scenario_metrics[k] - baseline[k], 2) for k in baseline}

    return SimulationResult(
        scenario_name=scenario.name,
        baseline_metrics=baseline,
        scenario_metrics=scenario_metrics,
        deltas=deltas,
    )


def compare_scenarios(client: GraphClient, scenarios: list[Scenario]) -> ComparisonMatrix:
    results: list[SimulationResult] = []
    for scenario in scenarios:
        results.append(run_scenario(client, scenario))

    metric_names = list(results[0].deltas.keys()) if results else []
    return ComparisonMatrix(
        scenario_names=[r.scenario_name for r in results],
        metrics=metric_names,
        values=[r.deltas for r in results],
    )
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
cd ~/supply-chain-kg && python -m pytest tests/test_simulation.py -v
```

Expected: 12 PASSED

- [ ] **Step 5: Commit**

```bash
git add supply_chain_kg/algorithms/simulation.py tests/test_simulation.py
git commit -m "feat: add graph simulation with dual-projection approach"
```

---

## Chunk 4: Streamlit UI (Task 9)

### Task 9: Streamlit application

**Files:**
- Create: `supply_chain_kg/ui/i18n.py`
- Create: `supply_chain_kg/ui/app.py`
- Create: `supply_chain_kg/ui/tabs/explorer.py`
- Create: `supply_chain_kg/ui/tabs/routes.py`
- Create: `supply_chain_kg/ui/tabs/risk.py`
- Create: `supply_chain_kg/ui/tabs/simulator.py`

- [ ] **Step 1: Write i18n.py**

```python
# supply_chain_kg/ui/i18n.py
TRANSLATIONS = {
    "en": {
        "title": "Supply Chain Graph Analytics",
        "tab_explorer": "Network Explorer",
        "tab_routes": "Route Optimizer",
        "tab_risk": "Risk Analysis",
        "tab_simulator": "What-If Simulator",
        "language": "Language",
        "stats": "Network Statistics",
        "node_type": "Node Type",
        "count": "Count",
        "source": "Source",
        "target": "Target",
        "weight": "Optimize by",
        "find_route": "Find Route",
        "compare_weights": "Compare All Weights",
        "k_routes": "Alternative Routes (K)",
        "pagerank": "PageRank — Most Influential Nodes",
        "betweenness": "Betweenness — Bottleneck Nodes",
        "spof": "Single Point of Failure Detection",
        "scenario_type": "Scenario Type",
        "run_simulation": "Run Simulation",
        "compare_scenarios": "Compare Scenarios",
        "before": "Before",
        "after": "After",
        "delta": "Delta",
        "no_data": "No data available. Load the graph first.",
        "load_graph": "Load Graph",
        "loading": "Loading...",
        "total_cost": "Total Cost",
        "total_time": "Total Time (days)",
        "total_distance": "Total Distance (km)",
        "total_carbon": "Total Carbon",
        "severity": "Severity",
        "stores_disconnected": "Stores Disconnected",
    },
    "ru": {
        "title": "Аналитика Supply Chain Графа",
        "tab_explorer": "Обзор сети",
        "tab_routes": "Оптимизация маршрутов",
        "tab_risk": "Анализ рисков",
        "tab_simulator": "What-If Симулятор",
        "language": "Язык",
        "stats": "Статистика сети",
        "node_type": "Тип узла",
        "count": "Количество",
        "source": "Источник",
        "target": "Назначение",
        "weight": "Оптимизировать по",
        "find_route": "Найти маршрут",
        "compare_weights": "Сравнить все веса",
        "k_routes": "Альтернативные маршруты (K)",
        "pagerank": "PageRank — Самые влиятельные узлы",
        "betweenness": "Betweenness — Узкие места",
        "spof": "Обнаружение единых точек отказа",
        "scenario_type": "Тип сценария",
        "run_simulation": "Запустить симуляцию",
        "compare_scenarios": "Сравнить сценарии",
        "before": "До",
        "after": "После",
        "delta": "Дельта",
        "no_data": "Нет данных. Сначала загрузите граф.",
        "load_graph": "Загрузить граф",
        "loading": "Загрузка...",
        "total_cost": "Общая стоимость",
        "total_time": "Общее время (дни)",
        "total_distance": "Общая дистанция (км)",
        "total_carbon": "Общий углерод",
        "severity": "Критичность",
        "stores_disconnected": "Отключённых магазинов",
    },
}


def get_translator(lang: str = "en"):
    t = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    return lambda key: t.get(key, key)
```

- [ ] **Step 2: Write app.py (entry point)**

```python
# supply_chain_kg/ui/app.py
import streamlit as st

from supply_chain_kg.config import settings
from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.ui.i18n import get_translator
from supply_chain_kg.ui.tabs import explorer, risk, routes, simulator


@st.cache_resource
def get_client() -> GraphClient:
    return GraphClient(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)


def main() -> None:
    st.set_page_config(page_title="Supply Chain KG", layout="wide")

    lang = st.sidebar.selectbox("Language / Язык", ["en", "ru"])
    t = get_translator(lang)

    st.title(t("title"))

    client = get_client()

    tab1, tab2, tab3, tab4 = st.tabs([
        t("tab_explorer"), t("tab_routes"), t("tab_risk"), t("tab_simulator"),
    ])

    with tab1:
        explorer.render(client, t)
    with tab2:
        routes.render(client, t)
    with tab3:
        risk.render(client, t)
    with tab4:
        simulator.render(client, t)


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Write tabs/explorer.py**

The explorer tab shows network statistics, a PyVis graph, and top suppliers. Implementation: use `get_network_stats()` for stats table, `get_subgraph()` for PyVis, `get_nodes_by_label()` for top suppliers sorted by quality_score.

- [ ] **Step 4: Write tabs/routes.py**

The routes tab provides source/target selectboxes, weight radio, find_route button calling `find_shortest_path()`, compare button calling `compare_routes()`, K-routes slider calling `find_k_shortest_paths()`. Display results as path list + metrics table.

- [ ] **Step 5: Write tabs/risk.py**

The risk tab shows PageRank bar chart via `find_critical_nodes()`, Betweenness bar chart via `find_bottlenecks()`, and SPOF detector via `detect_single_points_of_failure()` with colored severity badges.

- [ ] **Step 6: Write tabs/simulator.py**

The simulator tab provides scenario type dropdown, parameter form, run button calling `run_scenario()`, before/after comparison table with colored deltas, multi-scenario comparison via `compare_scenarios()`.

- [ ] **Step 7: Commit**

```bash
git add supply_chain_kg/ui/
git commit -m "feat: add Streamlit UI with 4 tabs (explorer, routes, risk, simulator)"
```

---

## Chunk 5: Integration + CI (Task 10)

### Task 10: CI, README, final integration

**Files:**
- Create: `.github/workflows/ci.yml`
- Create: `README.md`

- [ ] **Step 1: Write CI workflow**

```yaml
# .github/workflows/ci.yml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12", "3.13"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - run: pip install -r requirements.txt && pip install pytest ruff
      - run: ruff check supply_chain_kg/ tests/
      - run: pytest tests/ -v --tb=short
```

- [ ] **Step 2: Run full test suite**

```bash
cd ~/supply-chain-kg && python -m pytest tests/ -v --tb=short
```

Expected: 70+ tests PASSED

- [ ] **Step 3: Run ruff lint**

```bash
cd ~/supply-chain-kg && ruff check supply_chain_kg/ tests/
```

Expected: no errors

- [ ] **Step 4: Write README.md**

Include: project description, architecture diagram (ASCII), quick start (docker-compose + streamlit), benchmarks section, comparison with Chandra article, link to spec.

- [ ] **Step 5: Commit and verify**

```bash
git add -A
git commit -m "feat: add CI, README, complete supply-chain-kg v1.0"
```

- [ ] **Step 6: Start Docker and test end-to-end**

```bash
cd ~/supply-chain-kg && docker-compose up -d
# Wait for healthcheck
sleep 30
# Load data
python -c "
from supply_chain_kg.config import settings
from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.graph.schema import create_schema, create_gds_projection
from supply_chain_kg.graph.loader import load_graph
from supply_chain_kg.data.generator import SupplyChainGenerator

client = GraphClient(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
create_schema(client)
gen = SupplyChainGenerator(settings)
data = gen.generate_all()
result = load_graph(client, data)
print(f'Loaded {result[\"nodes\"]} nodes, {result[\"edges\"]} edges')
create_gds_projection(client)
print('GDS projection created')
client.close()
"
# Run Streamlit
streamlit run supply_chain_kg/ui/app.py --server.port 8508
```

- [ ] **Step 7: Create GitHub repo and push**

```bash
cd ~/supply-chain-kg
gh repo create vpakspace/supply-chain-kg --public --source=. --push
```
