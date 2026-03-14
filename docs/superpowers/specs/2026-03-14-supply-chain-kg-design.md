# Supply Chain Graph Analytics — Design Spec

**Date**: 2026-03-14
**Status**: Reviewed (spec review passed)
**Author**: Vladislav Pak + Claude
**Motivation**: Close two portfolio gaps identified by comparing with Saransh Chandra's article "How Graph Databases & Ontology Will Rewire Supply Chains Forever" (Feb 2026)

---

## 1. Problem Statement

Two capabilities are missing from the current KG/RAG portfolio (8 projects):

1. **Weighted shortest path / route optimization** — no project uses Dijkstra, A*, or any cost-based graph algorithm. Existing `shortestPath` in ramayana-kg is unweighted (hop count only).
2. **Graph-based simulation** — no project supports "what-if" scenarios: temporarily modifying the graph, measuring impact, and rolling back.

Additionally, **centrality analysis** (PageRank, Betweenness) for detecting single points of failure is absent.

## 2. Solution

New standalone project: **supply-chain-kg** — a supply chain knowledge graph with graph analytics capabilities powered by Neo4j GDS (Graph Data Science).

### Why standalone (not extending existing projects)

- Supply chain domain naturally fits weighted paths (routes have cost/time/distance/carbon) and simulation (network disruptions)
- Avoids polluting literature (ramayana-kg) or temporal (temporal-kb) projects with unrelated domain logic
- Creates a direct, code-backed response to Chandra's conceptual article
- Becomes the 9th project in the portfolio, closing the last enterprise domain gap

## 3. Data Model (Ontology)

### 3.1 Node Types (~500 nodes)

| Node Label | Properties | Count |
|------------|-----------|-------|
| `Region` | name, country, risk_level (low/medium/high), climate, latitude, longitude | 10 |
| `Supplier` | name, region_id, tier (1/2/3), quality_score (0-100), financial_health (0-100), lead_time_days | 80 |
| `Product` | name, category (produce/dairy/meat/frozen/dry), sku, perishable (bool), shelf_life_days | 50 |
| `Warehouse` | name, type (raw_material/distribution), region_id, capacity, current_utilization (%), latitude, longitude | 30 |
| `DC` | name, region_id, capacity, cold_chain (bool), automation_level (low/medium/high), latitude, longitude | 15 |
| `Store` | name, region_id, size (small/medium/large), daily_demand, latitude, longitude | 200 |
| `Carrier` | name, type (truck/rail/ocean/air), capacity, reliability_score (0-100), carbon_per_km | 30 |

**Total**: 10 + 80 + 50 + 30 + 15 + 200 + 30 = ~415 nodes (combinatorial edge generation brings effective graph complexity to ~500-node equivalent)

### 3.2 Relationship Types (~2000 edges)

| Relationship | From → To | Weighted Properties |
|-------------|-----------|-------------------|
| `LOCATED_IN` | Supplier/Warehouse/DC/Store → Region | — |
| `SUPPLIES` | Supplier → Product | lead_time, cost_per_unit, min_order_qty |
| `SHIPS_TO` | Supplier → Warehouse | cost, transit_days, distance_km, carbon |
| `STORES` | Warehouse → Product | capacity_allocated |
| `FEEDS` | Warehouse → DC | cost, transit_days, distance_km, carbon |
| `DELIVERS_TO` | DC → Store | cost, transit_days, distance_km, carbon |
| `OPERATED_BY` | Warehouse/DC/Store → Carrier | cost_per_km, speed, reliability |
| `DEPENDS_ON` | Supplier → Supplier | tier relationship (Tier-1 → Tier-2 → Tier-3) |
| `COMPETES_WITH` | Supplier → Supplier | same product category |
| `BACKUP_FOR` | Supplier → Supplier | alternative supplier |

**Key design**: `SHIPS_TO`, `FEEDS`, `DELIVERS_TO` carry 4 weights — `cost`, `transit_days`, `distance_km`, `carbon`. This enables Dijkstra optimization by any weight (cheapest vs fastest vs greenest).

## 4. Algorithms

### 4.1 Shortest Path (`algorithms/shortest_path.py`)

| Algorithm | GDS Procedure | Purpose |
|----------|--------------|---------|
| Dijkstra | `gds.shortestPath.dijkstra` | Optimal path by single weight |
| A* | `gds.shortestPath.astar` | Dijkstra + geographic heuristic (lat/lon) |
| Yen's K-shortest | `gds.shortestPath.yens` | Top-K alternative routes |

**API**:
```python
def find_shortest_path(source: str, target: str, weight: str = "cost") -> PathResult
def find_k_shortest_paths(source: str, target: str, k: int = 3, weight: str = "cost") -> list[PathResult]
def compare_routes(source: str, target: str, weights: list[str] = ["cost", "transit_days", "carbon"]) -> ComparisonResult
```

`compare_routes` runs Dijkstra for each weight and returns a trade-off table.

### 4.2 Centrality (`algorithms/centrality.py`)

| Algorithm | GDS Procedure | Finds |
|----------|--------------|-------|
| PageRank | `gds.pageRank` | Most influential nodes — suppliers that affect the most chains |
| Betweenness | `gds.betweenness` | Bottleneck nodes — single points of failure |

**API**:
```python
def find_critical_nodes(node_labels: list[str] | None = None, top_k: int = 10) -> list[CriticalNode]
def find_bottlenecks(top_k: int = 10) -> list[BottleneckNode]
def detect_single_points_of_failure(product_sku: str | None = None) -> list[RiskAssessment]
```

`detect_single_points_of_failure` algorithm:
1. Run betweenness centrality to rank all nodes
2. For top-N candidates (highest betweenness), create a GDS projection **excluding** that node
3. Count connected components or run BFS from each Store to check Product reachability
4. Classify: >20% stores disconnected = CRITICAL, >5% = WARNING, else OK
5. Drop the temporary projection

This combines structural importance (betweenness) with actual impact analysis (reachability).

### 4.3 Simulation (`algorithms/simulation.py`)

**Mechanism**: dual GDS projections (baseline vs scenario)

GDS algorithms operate on in-memory graph projections, not the transactional store. Transaction rollback does NOT affect GDS projections. Therefore, simulation uses a **dual projection** approach:

| Step | Action |
|------|--------|
| **Baseline projection** | Create GDS projection of the full graph, run algorithms, collect baseline metrics |
| **Apply scenario** | Write scenario modifications to Neo4j (tagged with `scenario_id` property) |
| **Scenario projection** | Create a second GDS projection with Cypher filters that reflect the modifications (exclude removed nodes/edges, apply weight adjustments) |
| **Measure** | Run same algorithms on scenario projection |
| **Compare** | Diff: baseline vs scenario metrics (delta cost, delta coverage, new bottlenecks) |
| **Cleanup** | Drop both GDS projections, delete scenario-tagged nodes/edges from Neo4j |

**API**:
```python
def create_scenario(name: str, modifications: list[Modification]) -> Scenario
def run_scenario(scenario: Scenario) -> SimulationResult
def compare_scenarios(scenarios: list[Scenario]) -> ComparisonMatrix
```

`ComparisonMatrix`: rows = scenarios, columns = metrics (avg_path_cost, coverage_pct, bottleneck_count, spof_count). Scenarios run sequentially — each creates/drops its own projection and cleans up before the next.

**Modification types**:
```python
Modification = RemoveNode | RemoveEdge | AddNode | ModifyWeight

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
    connect_to: list[EdgeSpec]  # EdgeSpec = (target_id, rel_type, properties)

@dataclass
class ModifyWeight:
    edge_filter: dict[str, Any]  # e.g. {"rel_type": "SHIPS_TO", "region": "West"}
    weight: str                   # e.g. "cost"
    factor: float                 # multiplier, e.g. 1.3 for +30%
```

```python
EdgeSpec = tuple[str, str, dict[str, Any]]  # (target_id, relationship_type, properties)
```

**Cleanup strategy**: Scenario modifications are tagged with `_scenario_id` property. After measurement, all nodes/edges with that `_scenario_id` are deleted, and modified weights are restored from a saved snapshot dict. GDS projections are dropped via `gds.graph.drop`.

## 5. Project Structure

```
~/supply-chain-kg/
├── supply_chain_kg/
│   ├── __init__.py
│   ├── config.py              # Pydantic Settings
│   ├── models.py              # Pydantic models for all node/edge types
│   ├── data/
│   │   ├── generator.py       # Synthetic graph generation
│   │   └── seed_data.py       # Reference data (regions, product categories)
│   ├── graph/
│   │   ├── client.py          # Neo4j driver wrapper
│   │   ├── schema.py          # Constraints, indexes, GDS projections
│   │   ├── loader.py          # Load generated data into Neo4j
│   │   └── queries.py         # Base CRUD/traversal Cypher queries
│   ├── algorithms/
│   │   ├── shortest_path.py   # Dijkstra, A*, Yen's K-shortest
│   │   ├── centrality.py      # PageRank, Betweenness
│   │   └── simulation.py      # Snapshot → modify → compare → rollback
│   └── ui/
│       ├── app.py             # Streamlit entry point
│       ├── i18n.py            # EN/RU translations
│       └── tabs/
│           ├── explorer.py    # Network Explorer
│           ├── routes.py      # Route Optimizer
│           ├── risk.py        # Risk Analysis
│           └── simulator.py   # What-If Simulator
├── tests/
│   ├── conftest.py
│   ├── test_models.py         # ~10 tests
│   ├── test_generator.py      # ~12 tests
│   ├── test_client.py         # ~8 tests
│   ├── test_queries.py        # ~10 tests
│   ├── test_shortest_path.py  # ~15 tests
│   ├── test_centrality.py     # ~10 tests
│   └── test_simulation.py     # ~15 tests
├── docker-compose.yml
├── requirements.txt
├── pyproject.toml
├── .env.example
└── README.md
```

## 6. Infrastructure

### Docker

```yaml
services:
  neo4j:
    image: neo4j:5-enterprise
    container_name: supply-chain-neo4j
    ports:
      - "7475:7474"
      - "7688:7687"
    environment:
      - NEO4J_AUTH=${NEO4J_USER:-neo4j}/${NEO4J_PASSWORD:-password}
      - NEO4J_ACCEPT_LICENSE_AGREEMENT=yes  # Required for Enterprise (free for dev/eval)
      - NEO4J_PLUGINS=["graph-data-science"]
    volumes:
      - neo4j_supply_chain_data:/data
    healthcheck:
      test: ["CMD-SHELL", "cypher-shell -u ${NEO4J_USER:-neo4j} -p ${NEO4J_PASSWORD:-password} 'CALL gds.version()'"]
      interval: 10s
      timeout: 5s
      retries: 5
```

**Why Enterprise**: GDS plugin is not available in Community Edition. Enterprise is free for development/evaluation use. The healthcheck verifies GDS loaded successfully via `CALL gds.version()`.

Separate container on ports 7475/7688 (temporal-kb uses 7474/7687).

### Streamlit

Port 8508. Pattern from temporal-kb: `@st.cache_resource`, sidebar language selector, tab-based layout.

### UI Tabs

1. **Network Explorer** — stats, PyVis graph visualization, top suppliers table
2. **Route Optimizer** — source/target selection, weight picker, Dijkstra/Yen's results, trade-off table
3. **Risk Analysis** — PageRank bar chart, Betweenness bar chart, SPOF detector with CRITICAL/WARNING/OK colors
4. **What-If Simulator** — scenario builder (remove/add/modify), before/after comparison, multi-scenario matrix

## 7. Testing

~80 tests, 80%+ coverage target.

- Unit tests with mock Neo4j driver (no real DB in CI)
- Algorithm tests on small deterministic graphs (5-10 nodes) with known correct answers
- CI: Python 3.11/3.12/3.13 + pytest + ruff

## 8. Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.12 |
| Graph DB | Neo4j 5 Enterprise (free for dev/eval) |
| Graph Algorithms | Neo4j GDS (Graph Data Science) |
| Config | Pydantic Settings |
| UI | Streamlit |
| Visualization | PyVis |
| i18n | Custom (EN/RU) |
| Testing | pytest |
| Linting | ruff |
| CI | GitHub Actions |

## 9. Out of Scope

- RAG / vector search (proven in other projects)
- NL→Cypher / LLM integration (proven in UAC)
- Real-time IoT ingestion (streaming)
- Authentication / multi-tenancy
- Production deployment (Docker Compose only)

## 10. Success Criteria

1. Dijkstra finds optimal route by cost/time/distance/carbon with correct result on known test graph
2. Yen's returns K distinct alternative paths
3. PageRank identifies top-10 influential suppliers
4. Betweenness identifies bottleneck nodes (single points of failure)
5. Simulation: removing a critical DC increases avg path cost measurably, rollback leaves data unchanged
6. Streamlit UI renders all 4 tabs without errors
7. 80+ tests passing, 80%+ coverage
8. README with architecture diagram and benchmarks
