# Supply Chain Graph Analytics

Supply chain knowledge graph with weighted shortest path, centrality analysis, and graph simulation powered by Neo4j GDS.

## Architecture

```
                    +-------------------+
                    | Synthetic Data    |
                    | Generator         |
                    | (seed + random)   |
                    +--------+----------+
                             |
                             v
                    +-------------------+
                    | Neo4j 5 Enterprise|
                    | + GDS Plugin      |
                    | (graph storage)   |
                    +--------+----------+
                             |
              +--------------+--------------+
              |              |              |
              v              v              v
     +--------+---+ +-------+----+ +-------+------+
     | Dijkstra / | | PageRank / | | What-If      |
     | Yen's K    | | Betweenness| | Simulation   |
     | Shortest   | | Centrality | | (add/remove/ |
     | Paths      | | + SPOF     | |  reweight)   |
     +--------+---+ +-------+----+ +-------+------+
              |              |              |
              +--------------+--------------+
                             |
                             v
                    +-------------------+
                    | Streamlit UI      |
                    | (4 tabs + PyVis)  |
                    +-------------------+
```

## Features

- **Route Optimization**: Dijkstra and Yen's K-shortest paths by cost, time, distance, or carbon footprint
- **Risk Analysis**: PageRank (influential nodes), Betweenness Centrality (bottlenecks), Single Point of Failure detection
- **What-If Simulation**: Remove nodes/edges, add virtual nodes, modify weights -- compare before/after metrics
- **Graph Explorer**: Interactive PyVis visualization with label filtering and neighbor expansion
- **Synthetic Data**: ~415 nodes, ~2000 edges across 7 entity types and 8 relationship types

## Quick Start

```bash
# 1. Start Neo4j with GDS plugin
docker compose up -d

# 2. Install dependencies
pip install -r requirements.txt

# 3. Load synthetic graph into Neo4j
python -c "
from supply_chain_kg.config import settings
from supply_chain_kg.graph.client import GraphClient
from supply_chain_kg.graph.schema import create_schema, create_gds_projection
from supply_chain_kg.graph.loader import load_graph
from supply_chain_kg.data.generator import SupplyChainGenerator

client = GraphClient(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
client.clear_database()
create_schema(client)
data = SupplyChainGenerator(settings).generate_all()
result = load_graph(client, data)
create_gds_projection(client)
print(f'Loaded {result[\"nodes\"]} nodes, {result[\"edges\"]} edges')
client.close()
"

# 4. Launch UI
streamlit run supply_chain_kg/ui/app.py --server.port 8508
```

## Data Model

### Node Types (7)

| Label | Count | Key Properties |
|-------|-------|----------------|
| Region | 10 | name, country, risk_level, climate, lat/lon |
| Supplier | 80 | name, tier (1-3), quality_score, lead_time_days, risk_level |
| Product | 50 | sku, name, category, unit_weight_kg, perishable |
| Warehouse | 30 | name, type, capacity, utilization_pct, lat/lon |
| DistributionCenter | 15 | name, automation_level, throughput, lat/lon |
| Store | 200 | name, size, daily_demand, lat/lon |
| Carrier | 30 | name, mode, max_load_kg, avg_speed_kph, carbon_per_km |

### Relationship Types (8)

| Type | From | To | Weight Properties |
|------|------|----|-------------------|
| SUPPLIES | Supplier | Warehouse | cost, transit_days, distance_km, carbon |
| SHIPS_TO | Warehouse | DC | cost, transit_days, distance_km, carbon |
| FEEDS | DC | DC | cost, transit_days, distance_km, carbon |
| DELIVERS_TO | DC | Store | cost, transit_days, distance_km, carbon |
| OPERATED_BY | (any logistics) | Carrier | -- |
| DEPENDS_ON | Supplier | Supplier | cost, transit_days, distance_km, carbon |
| BACKUP_FOR | Supplier | Supplier | cost, transit_days, distance_km, carbon |
| LOCATED_IN | (any entity) | Region | -- |

## Tech Stack

- **Language**: Python 3.12
- **Graph DB**: Neo4j 5 Enterprise + Graph Data Science (GDS) plugin
- **Models**: Pydantic v2 + Pydantic Settings
- **UI**: Streamlit + PyVis
- **Testing**: pytest (116 tests)
- **Linting**: ruff
- **CI**: GitHub Actions (Python 3.11 / 3.12 / 3.13)

## Tests

```bash
pytest tests/ -v --tb=short
```

116 tests across 8 test files covering models, config, generator, graph client/schema, queries, shortest path algorithms, centrality algorithms, and simulation engine. All tests run without a Neo4j instance (mocked).

## Configuration

All settings use the `SCKG_` environment prefix:

```bash
export SCKG_NEO4J_URI=bolt://localhost:7688
export SCKG_NEO4J_USER=neo4j
export SCKG_NEO4J_PASSWORD=password
```

Or create a `.env` file (see `.env.example`).

## Motivation

Closes two portfolio gaps identified from "How Graph Databases & Ontology Will Rewire Supply Chains Forever" (Saransh Chandra, Feb 2026):

1. **Weighted shortest path / route optimization** -- Dijkstra and Yen's K-shortest paths with four weight dimensions (cost, time, distance, carbon)
2. **Graph-based what-if simulation** -- scenario engine that applies modifications to a live graph, collects coverage/cost metrics, and compares against baseline

## License

MIT
