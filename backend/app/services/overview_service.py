from __future__ import annotations

from collections import Counter, defaultdict

import networkx as nx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    AnalysisFinding,
    ApiEndpoint,
    ArchitectureComponent,
    Dependency,
    FunctionCall,
    RepoFile,
    Repository,
    Symbol,
)


def build_file_tree(files: list[RepoFile]) -> list[dict]:
    root: dict[str, dict] = {}
    for file in files:
        parts = file.path.split("/")
        current = root
        prefix = ""
        for index, part in enumerate(parts[:-1]):
            prefix = f"{prefix}/{part}" if prefix else part
            node = current.setdefault(
                part,
                {
                    "name": part,
                    "path": prefix,
                    "type": "directory",
                    "fileId": None,
                    "language": None,
                    "extension": None,
                    "sizeBytes": None,
                    "lineCount": None,
                    "children": {},
                },
            )
            current = node["children"]
        name = parts[-1]
        current[name] = {
            "name": name,
            "path": file.path,
            "type": "file",
            "fileId": file.id,
            "language": file.language,
            "extension": file.extension,
            "sizeBytes": file.size_bytes,
            "lineCount": file.line_count,
            "children": {},
        }

    def serialize(nodes: dict[str, dict]) -> list[dict]:
        output = []
        for node in nodes.values():
            node = {**node, "children": serialize(node["children"])}
            output.append(node)
        output.sort(key=lambda item: (item["type"] != "directory", item["name"].lower()))
        return output

    return serialize(root)


def count_tree(nodes: list[dict]) -> tuple[int, int]:
    files = 0
    directories = 0
    stack = list(nodes)
    while stack:
        node = stack.pop()
        if node["type"] == "directory":
            directories += 1
            stack.extend(node.get("children", []))
        else:
            files += 1
    return files, directories


def build_overview(db: Session, repository: Repository) -> dict:
    files = db.query(RepoFile).filter(RepoFile.repository_id == repository.id).all()
    symbols = db.query(Symbol).filter(Symbol.repository_id == repository.id).all()
    file_by_id = {file.id: file for file in files}
    language_counts = Counter(file.language for file in files if file.language)
    language_lines = Counter()
    for file in files:
        if file.language:
            language_lines[file.language] += file.line_count
    total_language_files = sum(language_counts.values()) or 1
    language_distribution = [
        {
            "name": name,
            "count": count,
            "percentage": round((count / total_language_files) * 100, 1),
        }
        for name, count in language_counts.most_common()
    ]

    # Module aggregation (top-level directory)
    modules: dict[str, dict] = defaultdict(
        lambda: {"files": 0, "symbols": 0, "lines": 0, "endpoints": 0, "languages": Counter()}
    )
    path_to_module: dict[str, str] = {}
    for file in files:
        if file.is_binary:
            continue
        module = file.path.split("/")[0] if "/" in file.path else "(root)"
        path_to_module[file.id] = module
        modules[module]["files"] += 1
        modules[module]["lines"] += file.line_count
        if file.language:
            modules[module]["languages"][file.language] += 1
    for symbol in symbols:
        module = path_to_module.get(symbol.file_id)
        if module:
            modules[module]["symbols"] += 1
    endpoints = db.query(ApiEndpoint).filter(ApiEndpoint.repository_id == repository.id).all()
    for endpoint in endpoints:
        module = path_to_module.get(endpoint.file_id)
        if module:
            modules[module]["endpoints"] += 1
    top_modules = [
        {
            "name": name,
            "files": data["files"],
            "symbols": data["symbols"],
            "lines": data["lines"],
            "endpoints": data["endpoints"],
            "primaryLanguage": data["languages"].most_common(1)[0][0]
            if data["languages"]
            else None,
        }
        for name, data in sorted(
            modules.items(), key=lambda item: item[1]["files"], reverse=True
        )[:8]
    ]

    # Important symbols ranked by resolved callers.
    caller_counts = dict(
        db.query(FunctionCall.callee_symbol_id, func.count(FunctionCall.id))
        .filter(
            FunctionCall.repository_id == repository.id,
            FunctionCall.callee_symbol_id.isnot(None),
        )
        .group_by(FunctionCall.callee_symbol_id)
        .all()
    )
    symbol_by_id = {symbol.id: symbol for symbol in symbols}
    important = []
    for symbol_id, count in sorted(caller_counts.items(), key=lambda item: item[1], reverse=True)[:8]:
        symbol = symbol_by_id.get(symbol_id)
        if symbol is None:
            continue
        file = file_by_id.get(symbol.file_id)
        important.append(
            {
                "id": symbol.id,
                "name": symbol.name,
                "qualifiedName": symbol.qualified_name,
                "symbolType": symbol.symbol_type,
                "fileId": symbol.file_id,
                "filePath": file.path if file else None,
                "startLine": symbol.start_line,
                "endLine": symbol.end_line,
                "reason": f"{count} resolved caller{'s' if count != 1 else ''}",
                "metric": count,
            }
        )
    if len(important) < 5:
        candidates = sorted(
            [symbol for symbol in symbols if symbol.symbol_type in ("class", "function", "method")],
            key=lambda symbol: (symbol.end_line - symbol.start_line),
            reverse=True,
        )
        existing = {item["id"] for item in important}
        for symbol in candidates:
            if symbol.id in existing:
                continue
            file = file_by_id.get(symbol.file_id)
            important.append(
                {
                    "id": symbol.id,
                    "name": symbol.name,
                    "qualifiedName": symbol.qualified_name,
                    "symbolType": symbol.symbol_type,
                    "fileId": symbol.file_id,
                    "filePath": file.path if file else None,
                    "startLine": symbol.start_line,
                    "endLine": symbol.end_line,
                    "reason": f"{symbol.end_line - symbol.start_line + 1} line symbol",
                    "metric": symbol.end_line - symbol.start_line + 1,
                }
            )
            if len(important) >= 8:
                break

    components = (
        db.query(ArchitectureComponent)
        .filter(ArchitectureComponent.repository_id == repository.id)
        .all()
    )
    architecture_preview = [
        {
            "id": component.id,
            "name": component.name,
            "type": component.component_type,
            "layer": component.layer,
            "fileCount": len(component.file_ids or []),
            "confidence": component.confidence,
        }
        for component in sorted(
            components, key=lambda component: len(component.file_ids or []), reverse=True
        )[:6]
    ]

    findings = (
        db.query(AnalysisFinding)
        .filter(AnalysisFinding.repository_id == repository.id)
        .all()
    )
    severity_order = {"warning": 0, "info": 1}
    findings_sorted = sorted(
        findings,
        key=lambda finding: (
            severity_order.get(finding.severity, 2),
            finding.finding_type,
        ),
    )[:8]
    findings_payload = []
    for finding in findings_sorted:
        file = file_by_id.get(finding.file_id) if finding.file_id else None
        findings_payload.append(
            {
                "id": finding.id,
                "type": finding.finding_type,
                "severity": finding.severity,
                "title": finding.title,
                "fileId": finding.file_id,
                "filePath": file.path if file else None,
                "line": finding.line,
            }
        )

    # Structure summary for top-level directories.
    structure = [
        {
            "name": name,
            "path": name,
            "type": "directory",
            "fileCount": data["files"],
            "lineCount": data["lines"],
            "languages": dict(data["languages"].most_common(3)),
        }
        for name, data in sorted(modules.items(), key=lambda item: item[1]["files"], reverse=True)[:10]
    ]

    dependencies = (
        db.query(Dependency).filter(Dependency.repository_id == repository.id).all()
    )
    internal = [
        dependency
        for dependency in dependencies
        if dependency.source_file_id and dependency.target_file_id
    ]
    graph = nx.DiGraph()
    for dependency in internal:
        graph.add_edge(dependency.source_file_id, dependency.target_file_id)
    cycle_count = 0
    seen = set()
    for cycle in nx.simple_cycles(graph):
        if len(cycle) >= 2:
            key = frozenset(cycle)
            if key not in seen:
                seen.add(key)
                cycle_count += 1
                if cycle_count >= 50:
                    break
    degrees = sorted(graph.degree, key=lambda item: item[1], reverse=True)
    dependency_summary = {
        "internalEdges": len(internal),
        "externalModules": len({dependency.target_module for dependency in dependencies if dependency.is_external}),
        "cycles": cycle_count,
        "highestDegree": [
            {
                "fileId": file_id,
                "path": file_by_id[file_id].path if file_id in file_by_id else None,
                "degree": degree,
            }
            for file_id, degree in degrees[:4]
        ],
    }

    method_counts = Counter(endpoint.method for endpoint in endpoints)
    endpoint_summary = [
        {"name": method, "count": count} for method, count in method_counts.most_common()
    ]
    recent_files = [
        {
            "id": file.id,
            "path": file.path,
            "language": file.language,
            "lineCount": file.line_count,
            "sizeBytes": file.size_bytes,
        }
        for file in sorted(
            [file for file in files if not file.is_binary],
            key=lambda file: file.line_count,
            reverse=True,
        )[:8]
    ]
    latest = None
    if repository.last_analysis_id:
        from app.models import AnalysisRun

        latest = db.get(AnalysisRun, repository.last_analysis_id)

    return {
        "repository": repository,
        "latest_analysis": latest,
        "language_distribution": language_distribution,
        "top_modules": top_modules,
        "important_symbols": important,
        "architecture_preview": architecture_preview,
        "findings": findings_payload,
        "structure": structure,
        "dependency_summary": dependency_summary,
        "endpoint_summary": endpoint_summary,
        "recent_files": recent_files,
    }
