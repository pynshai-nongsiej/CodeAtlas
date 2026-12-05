from __future__ import annotations

from app.schemas.common import CamelModel, NamedCount


class GraphNode(CamelModel):
    id: str
    label: str
    type: str
    language: str | None = None
    path: str | None = None
    file_id: str | None = None
    symbol_id: str | None = None
    degree: int = 0
    metadata: dict = {}


class GraphEdge(CamelModel):
    id: str
    source: str
    target: str
    type: str = "import"
    confidence: str = "confirmed"
    weight: int = 1
    label: str | None = None


class GraphStats(CamelModel):
    node_count: int
    edge_count: int
    total_nodes: int
    truncated: bool
    cycle_count: int = 0
    external_count: int = 0
    density: float | None = None
    highest_degree: list[dict] = []


class DependencyGraph(CamelModel):
    view: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    stats: GraphStats
    cycles: list[list[str]] = []
    external: list[NamedCount] = []


class CallGraph(CamelModel):
    root_symbol_id: str | None = None
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    truncated: bool = False
    unresolved: list[dict] = []
    depth: int = 2
    direction: str = "both"
