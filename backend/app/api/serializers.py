from __future__ import annotations

from pathlib import PurePosixPath


def file_payload(file, *, include_metadata: bool = True) -> dict:
    payload = {
        "id": file.id,
        "path": file.path,
        "name": file.name,
        "directory": file.directory,
        "extension": file.extension,
        "language": file.language,
        "size_bytes": file.size_bytes,
        "line_count": file.line_count,
        "is_binary": file.is_binary,
        "is_secret": file.is_secret,
        "parse_status": file.parse_status,
    }
    if include_metadata:
        payload["metadata"] = file.metadata_json or {}
    return payload


def file_ref(file) -> dict:
    return {
        "id": file.id,
        "path": file.path,
        "language": file.language,
    }


def symbol_ref(symbol, file=None) -> dict:
    return {
        "id": symbol.id,
        "name": symbol.name,
        "qualified_name": symbol.qualified_name,
        "symbol_type": symbol.symbol_type,
        "file_id": symbol.file_id,
        "file_path": file.path if file is not None else None,
        "start_line": symbol.start_line,
        "end_line": symbol.end_line,
    }


def symbol_payload(symbol, file=None, parent=None) -> dict:
    return {
        "id": symbol.id,
        "name": symbol.name,
        "qualified_name": symbol.qualified_name,
        "symbol_type": symbol.symbol_type,
        "language": symbol.language,
        "file_id": symbol.file_id,
        "file_path": file.path if file is not None else None,
        "start_line": symbol.start_line,
        "end_line": symbol.end_line,
        "signature": symbol.signature,
        "docstring": symbol.docstring,
        "parent_symbol_id": symbol.parent_symbol_id,
        "parent_name": parent.name if parent is not None else None,
        "decorators": symbol.decorators or [],
        "parameters": symbol.parameters or [],
        "return_type": symbol.return_type,
        "modifiers": symbol.modifiers or [],
        "bases": symbol.bases or [],
        "confidence": symbol.confidence,
    }


def endpoint_payload(endpoint, file=None) -> dict:
    evidence = endpoint.evidence or {}
    return {
        "id": endpoint.id,
        "method": endpoint.method,
        "path": endpoint.path,
        "framework": endpoint.framework,
        "file_id": endpoint.file_id,
        "file_path": file.path if file is not None else None,
        "line": endpoint.line,
        "handler_name": endpoint.handler_name,
        "handler_symbol_id": endpoint.handler_symbol_id,
        "parameters": endpoint.parameters or [],
        "request_model": endpoint.request_model,
        "response_model": endpoint.response_model,
        "auth_required": endpoint.auth_required,
        "summary": endpoint.summary,
        "confidence": endpoint.confidence,
        "related_models": evidence.get("relatedModels", []),
        "related_services": evidence.get("relatedServices", []),
    }


def database_model_payload(model, file=None) -> dict:
    return {
        "id": model.id,
        "name": model.name,
        "table_name": model.table_name,
        "orm": model.orm,
        "file_id": model.file_id,
        "file_path": file.path if file is not None else None,
        "symbol_id": model.symbol_id,
        "line": model.line,
        "fields": model.fields or [],
        "confidence": model.confidence,
        "relationships": [],
    }


def finding_payload(finding, file=None) -> dict:
    return {
        "id": finding.id,
        "finding_type": finding.finding_type,
        "severity": finding.severity,
        "title": finding.title,
        "description": finding.description,
        "file_id": finding.file_id,
        "file_path": file.path if file is not None else None,
        "symbol_id": finding.symbol_id,
        "line": finding.line,
        "metric": finding.metric,
        "evidence": finding.evidence or {},
    }


def architecture_payload(component, files: list) -> dict:
    by_id = {file.id: file for file in files}
    entries = []
    for file_id in (component.file_ids or [])[:50]:
        file = by_id.get(file_id)
        if file is not None:
            entries.append(file_ref(file))
    return {
        "id": component.id,
        "name": component.name,
        "component_type": component.component_type,
        "layer": component.layer,
        "description": component.description,
        "file_count": len(component.file_ids or []),
        "symbol_count": len(component.symbol_ids or []),
        "files": entries,
        "confidence": component.confidence,
        "evidence": component.evidence or {},
    }


def repository_payload(repository) -> dict:
    return {
        "id": repository.id,
        "name": repository.name,
        "source_type": repository.source_type,
        "source_url": repository.source_url,
        "status": repository.status,
        "primary_language": repository.primary_language,
        "languages": repository.languages or {},
        "frameworks": repository.frameworks or [],
        "file_count": repository.file_count,
        "directory_count": repository.directory_count,
        "line_count": repository.line_count,
        "symbol_count": repository.symbol_count,
        "endpoint_count": repository.endpoint_count,
        "dependency_count": repository.dependency_count,
        "summary": repository.summary,
        "description": repository.description,
        "excluded_patterns": repository.excluded_patterns or [],
        "import_metadata": repository.import_metadata or {},
        "last_analysis_id": repository.last_analysis_id,
        "last_analyzed_at": repository.last_analyzed_at,
        "created_at": repository.created_at,
        "updated_at": repository.updated_at,
    }


def extension_label(path: str) -> str:
    suffix = PurePosixPath(path).suffix
    return suffix.lstrip(".") or "file"
