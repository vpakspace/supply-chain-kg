"""Pydantic models for supply-chain knowledge graph nodes, algorithm results, and simulation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Union

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Node models
# ---------------------------------------------------------------------------

class Region(BaseModel):
    """Geographic region node."""

    name: str
    country: str
    risk_level: Literal["low", "medium", "high"]
    climate: str
    latitude: float
    longitude: float


class Supplier(BaseModel):
    """Supplier node (tier 1-3)."""

    name: str
    tier: Literal[1, 2, 3]
    quality_score: float = Field(ge=0, le=100)
    financial_health: float = Field(ge=0, le=100)
    lead_time_days: int = Field(ge=1)


class Product(BaseModel):
    """Product node with category and perishability."""

    name: str
    category: Literal["produce", "dairy", "meat", "frozen", "dry"]
    sku: str
    perishable: bool
    shelf_life_days: int = Field(ge=1)


class Warehouse(BaseModel):
    """Warehouse node (raw material or distribution)."""

    name: str
    type: Literal["raw_material", "distribution"]
    capacity: int = Field(ge=1)
    current_utilization: float = Field(ge=0, le=100)
    latitude: float
    longitude: float


class DC(BaseModel):
    """Distribution Center node."""

    name: str
    capacity: int = Field(ge=1)
    cold_chain: bool
    automation_level: Literal["low", "medium", "high"]
    latitude: float
    longitude: float


class Store(BaseModel):
    """Retail store node."""

    name: str
    size: Literal["small", "medium", "large"]
    daily_demand: int = Field(ge=1)
    latitude: float
    longitude: float


class Carrier(BaseModel):
    """Carrier / transport node."""

    name: str
    type: Literal["truck", "rail", "ocean", "air"]
    capacity: int = Field(ge=1)
    reliability_score: float = Field(ge=0, le=100)
    carbon_per_km: float = Field(ge=0)


# ---------------------------------------------------------------------------
# Algorithm result models
# ---------------------------------------------------------------------------

class PathResult(BaseModel):
    """Result of a shortest-path query."""

    nodes: list[str]
    total_cost: float
    total_distance: float
    total_time: int
    total_carbon: float


class ComparisonResult(BaseModel):
    """Multiple route options between source and target."""

    source: str
    target: str
    routes: dict[str, PathResult]


class CriticalNode(BaseModel):
    """Node ranked by PageRank score."""

    node_id: str
    label: str
    name: str
    pagerank_score: float


class BottleneckNode(BaseModel):
    """Node ranked by betweenness centrality."""

    node_id: str
    label: str
    name: str
    betweenness_score: float


class RiskAssessment(BaseModel):
    """Risk assessment for a node based on centrality and connectivity."""

    node_id: str
    label: str
    name: str
    betweenness_score: float
    stores_disconnected: int
    total_stores: int
    severity: Literal["CRITICAL", "WARNING", "OK"]


# ---------------------------------------------------------------------------
# Simulation models
# ---------------------------------------------------------------------------

# Type alias for edge specification: (target_node_id, rel_type, properties)
EdgeSpec = tuple[str, str, dict[str, Any]]


@dataclass
class RemoveNode:
    """Modification: remove a node by id."""

    node_id: str


@dataclass
class RemoveEdge:
    """Modification: remove an edge between two nodes."""

    source_id: str
    target_id: str


@dataclass
class AddNode:
    """Modification: add a new node and connect it."""

    label: str
    properties: dict[str, Any]
    connect_to: list[EdgeSpec] = field(default_factory=list)


@dataclass
class ModifyWeight:
    """Modification: scale an edge weight by a factor."""

    edge_filter: dict[str, Any]
    weight: str
    factor: float


# Union of all modification types
Modification = Union[RemoveNode, RemoveEdge, AddNode, ModifyWeight]


@dataclass
class Scenario:
    """A named simulation scenario with a list of graph modifications."""

    name: str
    modifications: list[Modification] = field(default_factory=list)


class SimulationResult(BaseModel):
    """Result of running a single scenario against the baseline."""

    scenario_name: str
    baseline_metrics: dict[str, float]
    scenario_metrics: dict[str, float]
    deltas: dict[str, float]


class ComparisonMatrix(BaseModel):
    """Matrix comparing multiple scenarios across multiple metrics."""

    scenario_names: list[str]
    metrics: list[str]
    values: list[dict[str, float]]
