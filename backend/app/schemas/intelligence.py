from __future__ import annotations

from app.schemas.common import CamelModel, FileRef, SymbolRef


class ArchitectureComponentOut(CamelModel):
    id: str
    name: str
    component_type: str
    layer: str
    description: str | None = None
    file_count: int
    symbol_count: int
    files: list[FileRef] = []
    confidence: str = "inferred"
    evidence: dict = {}


class ArchitectureEdge(CamelModel):
    source: str
    target: str
    weight: int


class ArchitectureResponse(CamelModel):
    components: list[ArchitectureComponentOut]
    edges: list[ArchitectureEdge]
    summary: str
    detected_patterns: list[str] = []
    entry_points: list[dict] = []
    confidence_notes: list[str] = []


class EndpointOut(CamelModel):
    id: str
    method: str
    path: str
    framework: str
    file_id: str
    file_path: str | None = None
    line: int
    handler_name: str | None = None
    handler_symbol_id: str | None = None
    parameters: list = []
    request_model: str | None = None
    response_model: str | None = None
    auth_required: bool | None = None
    summary: str | None = None
    confidence: str = "confirmed"
    related_models: list[str] = []
    related_services: list[str] = []


class EndpointSummary(CamelModel):
    methods: list[dict] = []
    frameworks: list[dict] = []
    total: int = 0


class EndpointListResponse(CamelModel):
    endpoints: list[EndpointOut]
    summary: EndpointSummary
    notes: list[str] = []


class DatabaseField(CamelModel):
    name: str
    type: str | None = None
    primary_key: bool = False
    foreign_key: str | None = None
    nullable: bool | None = None
    default: str | None = None


class DatabaseModelOut(CamelModel):
    id: str
    name: str
    table_name: str | None = None
    orm: str
    file_id: str
    file_path: str | None = None
    symbol_id: str | None = None
    line: int
    fields: list[DatabaseField] = []
    confidence: str = "confirmed"
    relationships: list[dict] = []


class DatabaseRelationshipOut(CamelModel):
    id: str
    source_model_id: str
    target_model_id: str | None = None
    target_name: str | None = None
    relationship_type: str
    field_name: str | None = None
    confidence: str = "inferred"


class DatabaseSchema(CamelModel):
    models: list[DatabaseModelOut]
    relationships: list[DatabaseRelationshipOut]
    orms: list[dict] = []
    notes: list[str] = []


class FindingOut(CamelModel):
    id: str
    finding_type: str
    severity: str
    title: str
    description: str | None = None
    file_id: str | None = None
    file_path: str | None = None
    symbol_id: str | None = None
    line: int | None = None
    metric: float | None = None
    evidence: dict = {}


class InsightsResponse(CamelModel):
    findings: list[FindingOut]
    summary: dict
    category_counts: list[dict] = []
    severity_counts: list[dict] = []
    limitations: list[str] = []
