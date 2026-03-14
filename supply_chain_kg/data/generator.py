"""Synthetic supply-chain graph generator with deterministic seeding."""

from __future__ import annotations

import math
import random
from typing import Any

from supply_chain_kg.config import Settings
from supply_chain_kg.data.seed_data import (
    CARRIER_TYPES,
    PRODUCT_CATEGORIES,
    REGIONS,
    STORE_SIZES,
    WAREHOUSE_TYPES,
)
from supply_chain_kg.models import (
    DC,
    Carrier,
    Product,
    Region,
    Store,
    Supplier,
    Warehouse,
)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in km between two lat/lon points."""
    R = 6371.0  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class SupplyChainGenerator:
    """Generate a complete synthetic supply-chain knowledge graph.

    Uses ``random.Random(seed)`` for fully deterministic output.
    """

    def __init__(self, settings: Settings, seed: int = 42) -> None:
        self.settings = settings
        self.rng = random.Random(seed)

        # Node stores (populated by generate_* methods)
        self.regions: list[Region] = []
        self.suppliers: list[Supplier] = []
        self.products: list[Product] = []
        self.warehouses: list[Warehouse] = []
        self.dcs: list[DC] = []
        self.stores: list[Store] = []
        self.carriers: list[Carrier] = []

    # ------------------------------------------------------------------
    # Node generators
    # ------------------------------------------------------------------

    def generate_regions(self) -> list[Region]:
        self.regions = [Region(**r) for r in REGIONS[: self.settings.num_regions]]
        return self.regions

    def generate_suppliers(self) -> list[Supplier]:
        """Generate suppliers with tier distribution: 40% T1, 35% T2, 25% T3."""
        suppliers: list[Supplier] = []
        for i in range(self.settings.num_suppliers):
            roll = self.rng.random()
            if roll < 0.40:
                tier = 1
            elif roll < 0.75:
                tier = 2
            else:
                tier = 3

            suppliers.append(
                Supplier(
                    name=f"Supplier-{i + 1:03d}",
                    tier=tier,
                    quality_score=round(self.rng.uniform(50, 100), 1),
                    financial_health=round(self.rng.uniform(40, 100), 1),
                    lead_time_days=self.rng.randint(1, 30),
                )
            )
        self.suppliers = suppliers
        return suppliers

    def generate_products(self) -> list[Product]:
        """Generate products with SKU format CAT-001."""
        products: list[Product] = []
        # Flatten all category products for selection
        all_products: list[tuple[str, str]] = []
        for cat, names in PRODUCT_CATEGORIES.items():
            for name in names:
                all_products.append((cat, name))

        self.rng.shuffle(all_products)
        selected = all_products[: self.settings.num_products]

        cat_counters: dict[str, int] = {}
        for cat, name in selected:
            cat_counters[cat] = cat_counters.get(cat, 0) + 1
            sku_prefix = cat.upper()[:3]
            if cat == "frozen":
                sku_prefix = "FRO"
            elif cat == "produce":
                sku_prefix = "PRO"
            elif cat == "dairy":
                sku_prefix = "DAI"
            elif cat == "meat":
                sku_prefix = "MEA"
            elif cat == "dry":
                sku_prefix = "DRY"
            sku = f"{sku_prefix}-{cat_counters[cat]:03d}"

            perishable = cat in {"produce", "dairy", "meat"}
            shelf_life = (
                self.rng.randint(3, 14) if perishable else self.rng.randint(30, 365)
            )

            products.append(
                Product(
                    name=name,
                    category=cat,
                    sku=sku,
                    perishable=perishable,
                    shelf_life_days=shelf_life,
                )
            )
        self.products = products
        return products

    def _random_coord_near(self, region: Region) -> tuple[float, float]:
        """Return a lat/lon near a region's center with small random offset."""
        lat = region.latitude + self.rng.uniform(-1.5, 1.5)
        lon = region.longitude + self.rng.uniform(-1.5, 1.5)
        lat = max(-90.0, min(90.0, lat))
        lon = max(-180.0, min(180.0, lon))
        return lat, lon

    def generate_warehouses(self) -> list[Warehouse]:
        if not self.regions:
            self.generate_regions()
        warehouses: list[Warehouse] = []
        for i in range(self.settings.num_warehouses):
            region = self.rng.choice(self.regions)
            lat, lon = self._random_coord_near(region)
            warehouses.append(
                Warehouse(
                    name=f"WH-{i + 1:03d}",
                    type=self.rng.choice(WAREHOUSE_TYPES),
                    capacity=self.rng.randint(5_000, 100_000),
                    current_utilization=round(self.rng.uniform(20, 95), 1),
                    latitude=lat,
                    longitude=lon,
                )
            )
        self.warehouses = warehouses
        return warehouses

    def generate_dcs(self) -> list[DC]:
        if not self.regions:
            self.generate_regions()
        dcs: list[DC] = []
        for i in range(self.settings.num_dcs):
            region = self.rng.choice(self.regions)
            lat, lon = self._random_coord_near(region)
            dcs.append(
                DC(
                    name=f"DC-{i + 1:03d}",
                    capacity=self.rng.randint(10_000, 200_000),
                    cold_chain=self.rng.random() < 0.4,
                    automation_level=self.rng.choice(["low", "medium", "high"]),
                    latitude=lat,
                    longitude=lon,
                )
            )
        self.dcs = dcs
        return dcs

    def generate_stores(self) -> list[Store]:
        if not self.regions:
            self.generate_regions()
        stores: list[Store] = []
        for i in range(self.settings.num_stores):
            region = self.rng.choice(self.regions)
            lat, lon = self._random_coord_near(region)
            stores.append(
                Store(
                    name=f"Store-{i + 1:03d}",
                    size=self.rng.choice(STORE_SIZES),
                    daily_demand=self.rng.randint(50, 2000),
                    latitude=lat,
                    longitude=lon,
                )
            )
        self.stores = stores
        return stores

    def generate_carriers(self) -> list[Carrier]:
        carriers: list[Carrier] = []
        for i in range(self.settings.num_carriers):
            ctype = self.rng.choice(CARRIER_TYPES)
            carbon_map = {"truck": (0.05, 0.15), "rail": (0.02, 0.06), "ocean": (0.01, 0.04), "air": (0.5, 1.5)}
            lo, hi = carbon_map[ctype]
            carriers.append(
                Carrier(
                    name=f"Carrier-{i + 1:03d}",
                    type=ctype,
                    capacity=self.rng.randint(1_000, 50_000),
                    reliability_score=round(self.rng.uniform(60, 100), 1),
                    carbon_per_km=round(self.rng.uniform(lo, hi), 4),
                )
            )
        self.carriers = carriers
        return carriers

    # ------------------------------------------------------------------
    # Bulk node generation
    # ------------------------------------------------------------------

    def generate_all_nodes(self) -> None:
        """Generate all node types in dependency order."""
        self.generate_regions()
        self.generate_suppliers()
        self.generate_products()
        self.generate_warehouses()
        self.generate_dcs()
        self.generate_stores()
        self.generate_carriers()

    # ------------------------------------------------------------------
    # Edge generation
    # ------------------------------------------------------------------

    def generate_edges(self) -> list[dict]:
        """Generate all relationship edges with weights and properties."""
        edges: list[dict] = []
        edges.extend(self._gen_supplies())
        edges.extend(self._gen_ships_to())
        edges.extend(self._gen_feeds())
        edges.extend(self._gen_delivers_to())
        edges.extend(self._gen_operated_by())
        edges.extend(self._gen_depends_on())
        edges.extend(self._gen_backup_for())
        edges.extend(self._gen_located_in())
        return edges

    def _gen_supplies(self) -> list[dict]:
        """SUPPLIES: each supplier -> 2-5 random products."""
        edges: list[dict] = []
        for s in self.suppliers:
            count = min(self.rng.randint(2, 5), len(self.products))
            targets = self.rng.sample(self.products, count)
            for p in targets:
                edges.append({
                    "source": s.name,
                    "target": p.name,
                    "type": "SUPPLIES",
                    "properties": {
                        "lead_time": self.rng.randint(1, 14),
                        "cost_per_unit": round(self.rng.uniform(0.5, 50.0), 2),
                        "min_order_qty": self.rng.randint(10, 500),
                    },
                })
        return edges

    def _gen_ships_to(self) -> list[dict]:
        """SHIPS_TO: supplier -> 1-3 warehouses (with haversine distance)."""
        edges: list[dict] = []
        for s in self.suppliers:
            count = min(self.rng.randint(1, 3), len(self.warehouses))
            targets = self.rng.sample(self.warehouses, count)
            # Use a proxy lat/lon for the supplier based on a random region
            region = self.rng.choice(self.regions)
            s_lat, s_lon = region.latitude, region.longitude
            for w in targets:
                dist = _haversine_km(s_lat, s_lon, w.latitude, w.longitude)
                carrier = self.rng.choice(self.carriers) if self.carriers else None
                carbon = round(dist * (carrier.carbon_per_km if carrier else 0.1), 2)
                edges.append({
                    "source": s.name,
                    "target": w.name,
                    "type": "SHIPS_TO",
                    "properties": {
                        "cost": round(self.rng.uniform(100, 5000), 2),
                        "transit_days": self.rng.randint(1, 14),
                        "distance_km": round(dist, 2),
                        "carbon": carbon,
                    },
                })
        return edges

    def _gen_feeds(self) -> list[dict]:
        """FEEDS: warehouse -> 1-3 DCs."""
        edges: list[dict] = []
        for w in self.warehouses:
            count = min(self.rng.randint(1, 3), len(self.dcs))
            targets = self.rng.sample(self.dcs, count)
            for dc in targets:
                dist = _haversine_km(w.latitude, w.longitude, dc.latitude, dc.longitude)
                edges.append({
                    "source": w.name,
                    "target": dc.name,
                    "type": "FEEDS",
                    "properties": {
                        "cost": round(self.rng.uniform(50, 2000), 2),
                        "transit_days": self.rng.randint(1, 7),
                        "distance_km": round(dist, 2),
                        "carbon": round(dist * self.rng.uniform(0.02, 0.15), 2),
                    },
                })
        return edges

    def _gen_delivers_to(self) -> list[dict]:
        """DELIVERS_TO: DC -> 5-20 stores."""
        edges: list[dict] = []
        for dc in self.dcs:
            count = min(self.rng.randint(5, 20), len(self.stores))
            targets = self.rng.sample(self.stores, count)
            for store in targets:
                dist = _haversine_km(dc.latitude, dc.longitude, store.latitude, store.longitude)
                edges.append({
                    "source": dc.name,
                    "target": store.name,
                    "type": "DELIVERS_TO",
                    "properties": {
                        "cost": round(self.rng.uniform(20, 500), 2),
                        "transit_days": self.rng.randint(1, 3),
                        "distance_km": round(dist, 2),
                        "carbon": round(dist * self.rng.uniform(0.03, 0.12), 2),
                    },
                })
        return edges

    def _gen_operated_by(self) -> list[dict]:
        """OPERATED_BY: warehouses/DCs -> 1-3 carriers."""
        edges: list[dict] = []
        entities = list(self.warehouses) + list(self.dcs)
        for entity in entities:
            count = min(self.rng.randint(1, 3), len(self.carriers))
            targets = self.rng.sample(self.carriers, count)
            for c in targets:
                edges.append({
                    "source": entity.name,
                    "target": c.name,
                    "type": "OPERATED_BY",
                    "properties": {
                        "cost_per_km": round(self.rng.uniform(0.5, 5.0), 2),
                        "speed": self.rng.randint(20, 100),
                        "reliability": round(c.reliability_score, 1),
                    },
                })
        return edges

    def _gen_depends_on(self) -> list[dict]:
        """DEPENDS_ON: tier-1 -> tier-2 -> tier-3 supplier chain."""
        edges: list[dict] = []
        by_tier: dict[int, list[Supplier]] = {1: [], 2: [], 3: []}
        for s in self.suppliers:
            by_tier[s.tier].append(s)

        # tier-1 depends on tier-2
        for s1 in by_tier[1]:
            if by_tier[2]:
                dep = self.rng.choice(by_tier[2])
                edges.append({
                    "source": s1.name,
                    "target": dep.name,
                    "type": "DEPENDS_ON",
                    "properties": {"dependency_type": "material"},
                })

        # tier-2 depends on tier-3
        for s2 in by_tier[2]:
            if by_tier[3]:
                dep = self.rng.choice(by_tier[3])
                edges.append({
                    "source": s2.name,
                    "target": dep.name,
                    "type": "DEPENDS_ON",
                    "properties": {"dependency_type": "raw_material"},
                })

        return edges

    def _gen_backup_for(self) -> list[dict]:
        """BACKUP_FOR: ~20% of suppliers have a backup from the same tier."""
        edges: list[dict] = []
        by_tier: dict[int, list[Supplier]] = {1: [], 2: [], 3: []}
        for s in self.suppliers:
            by_tier[s.tier].append(s)

        for tier, group in by_tier.items():
            if len(group) < 2:
                continue
            # ~20% of suppliers in this tier get a backup
            count = max(1, int(len(group) * 0.2))
            primaries = self.rng.sample(group, min(count, len(group)))
            for primary in primaries:
                candidates = [s for s in group if s.name != primary.name]
                if candidates:
                    backup = self.rng.choice(candidates)
                    edges.append({
                        "source": backup.name,
                        "target": primary.name,
                        "type": "BACKUP_FOR",
                        "properties": {"tier": tier},
                    })
        return edges

    def _gen_located_in(self) -> list[dict]:
        """LOCATED_IN: all entities -> region (assigned round-robin or random)."""
        edges: list[dict] = []
        if not self.regions:
            return edges

        all_entities: list[tuple[str, str]] = []
        for s in self.suppliers:
            all_entities.append((s.name, "Supplier"))
        for w in self.warehouses:
            all_entities.append((w.name, "Warehouse"))
        for dc in self.dcs:
            all_entities.append((dc.name, "DC"))
        for st in self.stores:
            all_entities.append((st.name, "Store"))
        for c in self.carriers:
            all_entities.append((c.name, "Carrier"))

        for name, _label in all_entities:
            region = self.rng.choice(self.regions)
            edges.append({
                "source": name,
                "target": region.name,
                "type": "LOCATED_IN",
                "properties": {},
            })

        return edges

    # ------------------------------------------------------------------
    # Full generation
    # ------------------------------------------------------------------

    def generate_all(self) -> dict[str, Any]:
        """Generate the complete supply-chain graph (nodes + edges)."""
        self.generate_all_nodes()
        edges = self.generate_edges()

        nodes: list[dict[str, Any]] = []
        for r in self.regions:
            nodes.append({"label": "Region", "name": r.name, **r.model_dump()})
        for s in self.suppliers:
            nodes.append({"label": "Supplier", "name": s.name, **s.model_dump()})
        for p in self.products:
            nodes.append({"label": "Product", "name": p.name, **p.model_dump()})
        for w in self.warehouses:
            nodes.append({"label": "Warehouse", "name": w.name, **w.model_dump()})
        for dc in self.dcs:
            nodes.append({"label": "DC", "name": dc.name, **dc.model_dump()})
        for st in self.stores:
            nodes.append({"label": "Store", "name": st.name, **st.model_dump()})
        for c in self.carriers:
            nodes.append({"label": "Carrier", "name": c.name, **c.model_dump()})

        return {"nodes": nodes, "edges": edges}
