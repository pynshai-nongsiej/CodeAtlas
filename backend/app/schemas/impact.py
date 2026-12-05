from __future__ import annotations

from app.schemas.common import CamelModel, FileRef, SymbolRef


class ImpactCaller(CamelModel):
    symbol: SymbolRef
    depth: int
    resolved: bool
    confidence: str


class ImpactResponse(CamelModel):
    target_type: str
    target: dict
    direct_callers: list[ImpactCaller] = []
    indirect_callers: list[ImpactCaller] = []
    dependent_files: list[FileRef] = []
    impacted_files: list[FileRef] = []
    related_endpoints: list[dict] = []
    related_models: list[dict] = []
    connected_components: list[dict] = []
    nodes: list[dict] = []
    edges: list[dict] = []
    total_affected: int = 0
    disclaimer: str = (
        "Static dependency analysis. Results reflect indexed relationships and may "
        "not capture dynamic dispatch, reflection, or runtime behavior."
    )
