from __future__ import annotations

from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_repository
from app.api.serializers import architecture_payload, database_model_payload, endpoint_payload, finding_payload
from app.database.session import get_db
from app.models import (
    AnalysisFinding,
    ApiEndpoint,
    ArchitectureComponent,
    DatabaseModel,
    DatabaseRelationship,
    Dependency,
    RepoFile,
)
from app.schemas.intelligence import (
    ArchitectureResponse,
    DatabaseSchema,
    EndpointListResponse,
    EndpointSummary,
    InsightsResponse,
)
from app.schemas.intelligence import EndpointOut

router = APIRouter(tags=["Intelligence"])


def _files(db: Session, repository_id: str) -> list[RepoFile]:
    return db.query(RepoFile).filter(RepoFile.repository_id == repository_id).all()


@router.get(
    "/repositories/{repository_id}/architecture",
    response_model=ArchitectureResponse,
)
def architecture(repository=Depends(get_repository), db: Session = Depends(get_db)):
    files = _files(db, repository.id)
    file_by_id = {file.id: file for file in files}
    components = (
        db.query(ArchitectureComponent)
        .filter(ArchitectureComponent.repository_id == repository.id)
        .all()
    )
    file_to_component: dict[str, str] = {}
    for component in components:
        for file_id in component.file_ids or []:
            file_to_component.setdefault(file_id, component.id)
    dependencies = (
        db.query(Dependency)
        .filter(Dependency.repository_id == repository.id)
        .all()
    )
    edge_weights: dict[tuple[str, str], int] = defaultdict(int)
    for dependency in dependencies:
        if not dependency.source_file_id or not dependency.target_file_id:
            continue
        source = file_to_component.get(dependency.source_file_id)
        target = file_to_component.get(dependency.target_file_id)
        if source and target and source != target:
            edge_weights[(source, target)] += dependency.weight or 1
    metadata = repository.import_metadata or {}
    notes = []
    if any(component.confidence == "inferred" for component in components):
        notes.append(
            "Components marked inferred are classified from path and file conventions, not from explicit module declarations."
        )
    notes.append(
        "Architecture edges aggregate internal import and inheritance relationships between component file sets."
    )
    return {
        "components": [architecture_payload(component, files) for component in components],
        "edges": [
            {"source": source, "target": target, "weight": weight}
            for (source, target), weight in sorted(
                edge_weights.items(), key=lambda item: item[1], reverse=True
            )
        ],
        "summary": repository.summary
        or "Run analysis to generate an architecture summary for this repository.",
        "detected_patterns": metadata.get("architecturePatterns", []),
        "entry_points": metadata.get("entryPoints", []),
        "confidence_notes": notes,
    }


@router.get(
    "/repositories/{repository_id}/endpoints",
    response_model=EndpointListResponse,
)
def list_endpoints(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=256),
    method: str | None = Query(default=None),
    framework: str | None = Query(default=None),
):
    query = (
        db.query(ApiEndpoint, RepoFile)
        .join(RepoFile, ApiEndpoint.file_id == RepoFile.id)
        .filter(ApiEndpoint.repository_id == repository.id)
    )
    if method:
        query = query.filter(ApiEndpoint.method == method.upper())
    if framework:
        query = query.filter(ApiEndpoint.framework == framework)
    if q:
        like = f"%{q}%"
        query = query.filter(
            ApiEndpoint.path.ilike(like) | ApiEndpoint.handler_name.ilike(like)
        )
    rows = query.order_by(ApiEndpoint.path, ApiEndpoint.method).all()
    endpoints = [endpoint_payload(endpoint, file) for endpoint, file in rows]
    method_counts = Counter(endpoint["method"] for endpoint in endpoints)
    framework_counts = Counter(endpoint["framework"] for endpoint in endpoints)
    return {
        "endpoints": endpoints,
        "summary": {
            "methods": [
                {"name": name, "count": count}
                for name, count in method_counts.most_common()
            ],
            "frameworks": [
                {"name": name, "count": count}
                for name, count in framework_counts.most_common()
            ],
            "total": len(endpoints),
        },
        "notes": [
            "Endpoints are detected statically from framework route declarations. Dynamically registered routes may be missing."
        ],
    }


@router.get(
    "/repositories/{repository_id}/database",
    response_model=DatabaseSchema,
)
def database_schema(repository=Depends(get_repository), db: Session = Depends(get_db)):
    files = _files(db, repository.id)
    file_by_id = {file.id: file for file in files}
    models = (
        db.query(DatabaseModel)
        .filter(DatabaseModel.repository_id == repository.id)
        .order_by(DatabaseModel.name)
        .all()
    )
    relationships = (
        db.query(DatabaseRelationship)
        .filter(DatabaseRelationship.repository_id == repository.id)
        .all()
    )
    payload_models = [
        database_model_payload(model, file_by_id.get(model.file_id)) for model in models
    ]
    model_by_id = {model["id"]: model for model in payload_models}
    relationship_payloads = []
    for relationship in relationships:
        entry = {
            "id": relationship.id,
            "source_model_id": relationship.source_model_id,
            "target_model_id": relationship.target_model_id,
            "target_name": relationship.target_name,
            "relationship_type": relationship.relationship_type,
            "field_name": relationship.field_name,
            "confidence": relationship.confidence,
        }
        relationship_payloads.append(entry)
        source = model_by_id.get(relationship.source_model_id)
        if source is not None:
            source["relationships"].append(
                {
                    "type": relationship.relationship_type,
                    "targetModelId": relationship.target_model_id,
                    "targetName": relationship.target_name,
                    "fieldName": relationship.field_name,
                    "confidence": relationship.confidence,
                }
            )
    orm_counts = Counter(model["orm"] for model in payload_models)
    notes = [
        "Models and fields are extracted statically from ORM declarations.",
        "Relationships marked inferred are derived from naming and type conventions rather than explicit foreign keys.",
    ]
    if not payload_models:
        notes.insert(
            0,
            "No supported ORM model declaration was detected. Supported: SQLAlchemy, Django ORM, Prisma, Sequelize, TypeORM, Hibernate/JPA and Laravel Eloquent.",
        )
    return {
        "models": payload_models,
        "relationships": relationship_payloads,
        "orms": [{"name": name, "count": count} for name, count in orm_counts.most_common()],
        "notes": notes,
    }


@router.get(
    "/repositories/{repository_id}/insights",
    response_model=InsightsResponse,
)
def insights(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    severity: str | None = Query(default=None),
    finding_type: str | None = Query(default=None),
):
    files = _files(db, repository.id)
    file_by_id = {file.id: file for file in files}
    query = db.query(AnalysisFinding).filter(
        AnalysisFinding.repository_id == repository.id
    )
    if severity:
        query = query.filter(AnalysisFinding.severity == severity)
    if finding_type:
        query = query.filter(AnalysisFinding.finding_type == finding_type)
    findings = query.all()
    severity_order = {"warning": 0, "info": 1}
    findings.sort(
        key=lambda finding: (
            severity_order.get(finding.severity, 2),
            finding.finding_type,
            -(finding.metric or 0),
        )
    )
    category_counts = Counter(finding.finding_type for finding in findings)
    severity_counts = Counter(finding.severity for finding in findings)
    cycle_findings = category_counts.get("circular_dependency", 0)
    warning_count = severity_counts.get("warning", 0)
    metadata = repository.import_metadata or {}
    stats = metadata.get("stats", {})
    summary = {
        "totalFindings": len(findings),
        "warnings": warning_count,
        "info": severity_counts.get("info", 0),
        "circularDependencies": cycle_findings,
        "unresolvedCalls": max(
            (stats.get("totalCalls", 0) or 0) - (stats.get("resolvedCalls", 0) or 0), 0
        ),
        "unusedImports": category_counts.get("unused_import", 0),
        "complexFunctions": category_counts.get("complex_function", 0),
        "largeFiles": category_counts.get("large_file", 0),
    }
    limitations = [
        "Complexity is estimated from branch keywords and nesting depth, not a full control-flow analysis.",
        "Unused imports are textual heuristics and may flag symbols used dynamically or re-exported.",
        "Circular dependencies are derived from resolved internal imports; unresolved imports are excluded.",
    ]
    return {
        "findings": [
            finding_payload(finding, file_by_id.get(finding.file_id))
            for finding in findings
        ],
        "summary": summary,
        "category_counts": [
            {"name": name, "count": count}
            for name, count in category_counts.most_common()
        ],
        "severity_counts": [
            {"name": name, "count": count}
            for name, count in severity_counts.most_common()
        ],
        "limitations": limitations,
    }


@router.get(
    "/repositories/{repository_id}/findings/{finding_id}",
)
def finding_detail(
    finding_id: str,
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
):
    from fastapi import HTTPException

    finding = (
        db.query(AnalysisFinding)
        .filter(
            AnalysisFinding.id == finding_id,
            AnalysisFinding.repository_id == repository.id,
        )
        .first()
    )
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found.")
    file = db.query(RepoFile).filter(RepoFile.id == finding.file_id).first()
    return finding_payload(finding, file)
