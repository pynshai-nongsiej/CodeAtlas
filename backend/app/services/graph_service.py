from __future__ import annotations

from collections import defaultdict
from pathlib import PurePosixPath

import networkx as nx
from sqlalchemy.orm import Session

from app.models import Dependency, FunctionCall, RepoFile, Symbol


def _group_key(path: str, view: str) -> str:
    parts = PurePosixPath(path).parts
    if view == "module":
        return parts[0] if len(parts) > 1 else "(root)"
    if view == "package":
        if len(parts) > 2:
            return "/".join(parts[:2])
        return parts[0] if len(parts) > 1 else "(root)"
    return path


def _neighborhood(adjacency: dict[str, set[str]], focus: str, depth: int) -> set[str]:
    visited = {focus}
    frontier = {focus}
    for _ in range(max(1, depth)):
        next_frontier: set[str] = set()
        for node in frontier:
            for neighbor in adjacency.get(node, set()):
                if neighbor not in visited:
                    visited.add(neighbor)
                    next_frontier.add(neighbor)
        frontier = next_frontier
        if not frontier:
            break
    return visited


def build_dependency_graph(
    db: Session,
    repository_id: str,
    view: str = "file",
    focus: str | None = None,
    depth: int = 2,
    query: str | None = None,
    language: str | None = None,
    limit: int = 250,
    include_external: bool = False,
) -> dict:
    files = db.query(RepoFile).filter(RepoFile.repository_id == repository_id).all()
    file_by_id = {file.id: file for file in files}
    dependencies = (
        db.query(Dependency).filter(Dependency.repository_id == repository_id).all()
    )
    internal = [
        dependency
        for dependency in dependencies
        if dependency.source_file_id and dependency.target_file_id
    ]

    # File graph for cycle analysis.
    file_graph = nx.DiGraph()
    for file in files:
        file_graph.add_node(file.id, path=file.path)
    for dependency in internal:
        file_graph.add_edge(dependency.source_file_id, dependency.target_file_id)

    cycles: list[list[str]] = []
    seen_cycles: set[frozenset] = set()
    if view == "file":
        for cycle in nx.simple_cycles(file_graph):
            if len(cycle) < 2:
                continue
            key = frozenset(cycle)
            if key in seen_cycles:
                continue
            seen_cycles.add(key)
            cycles.append([file_by_id[node].path for node in cycle if node in file_by_id])
            if len(cycles) >= 15:
                break
    else:
        module_graph = nx.DiGraph()
        for dependency in internal:
            source = file_by_id.get(dependency.source_file_id)
            target = file_by_id.get(dependency.target_file_id)
            if not source or not target:
                continue
            source_key = _group_key(source.path, view)
            target_key = _group_key(target.path, view)
            if source_key != target_key:
                module_graph.add_edge(source_key, target_key)
        for cycle in nx.simple_cycles(module_graph):
            if len(cycle) < 2:
                continue
            key = frozenset(cycle)
            if key in seen_cycles:
                continue
            seen_cycles.add(key)
            cycles.append(cycle)
            if len(cycles) >= 15:
                break

    # Aggregate edges by group.
    edge_weights: dict[tuple[str, str], dict] = defaultdict(
        lambda: {"weight": 0, "confidence": "confirmed", "type": "import"}
    )
    for dependency in internal:
        source = file_by_id.get(dependency.source_file_id)
        target = file_by_id.get(dependency.target_file_id)
        if not source or not target:
            continue
        if language and source.language != language:
            continue
        source_key = (
            dependency.source_file_id
            if view == "file"
            else _group_key(source.path, view)
        )
        target_key = (
            dependency.target_file_id
            if view == "file"
            else _group_key(target.path, view)
        )
        if source_key == target_key:
            continue
        entry = edge_weights[(source_key, target_key)]
        entry["weight"] += dependency.weight or 1
        entry["type"] = dependency.dependency_type
        if dependency.confidence != "confirmed":
            entry["confidence"] = "inferred"

    external_weights: dict[str, dict] = defaultdict(lambda: {"weight": 0, "importers": set()})
    for dependency in dependencies:
        if dependency.is_external:
            entry = external_weights[dependency.target_module]
            entry["weight"] += dependency.weight or 1
            if dependency.source_file_id in file_by_id:
                entry["importers"].add(file_by_id[dependency.source_file_id].path)

    # Build candidate nodes.
    node_meta: dict[str, dict] = {}
    if view == "file":
        adjacency: dict[str, set[str]] = defaultdict(set)
        degrees: dict[str, int] = defaultdict(int)
        for (source, target), entry in edge_weights.items():
            adjacency[source].add(target)
            adjacency[target].add(source)
            degrees[source] += entry["weight"]
            degrees[target] += entry["weight"]
        candidate_ids = set(adjacency.keys())
        if query:
            lowered = query.lower()
            candidate_ids |= {
                file.id
                for file in files
                if lowered in file.path.lower() and not file.is_binary
            }
        if focus and focus in file_by_id:
            candidate_ids |= _neighborhood(adjacency, focus, depth)
        if not query and not focus:
            candidate_ids = set(
                sorted(candidate_ids, key=lambda node: degrees.get(node, 0), reverse=True)[:limit]
            )
        for file_id in candidate_ids:
            file = file_by_id.get(file_id)
            if file is None or file.is_binary:
                continue
            node_meta[file_id] = {
                "id": file_id,
                "label": PurePosixPath(file.path).name,
                "type": "file",
                "language": file.language,
                "path": file.path,
                "file_id": file_id,
                "degree": degrees.get(file_id, 0),
                "metadata": {
                    "directory": file.directory,
                    "lineCount": file.line_count,
                    "extension": file.extension,
                },
            }
    else:
        adjacency = defaultdict(set)
        degrees = defaultdict(int)
        file_counts = defaultdict(int)
        for (source, target), entry in edge_weights.items():
            adjacency[source].add(target)
            adjacency[target].add(source)
            degrees[source] += entry["weight"]
            degrees[target] += entry["weight"]
        for file in files:
            if file.is_binary:
                continue
            key = _group_key(file.path, view)
            file_counts[key] += 1
        candidate_ids = set(adjacency.keys())
        if query:
            lowered = query.lower()
            candidate_ids |= {key for key in file_counts if lowered in key.lower()}
        if focus and focus in file_counts:
            candidate_ids |= _neighborhood(adjacency, focus, depth)
        if not query and not focus:
            candidate_ids = set(
                sorted(candidate_ids, key=lambda node: degrees.get(node, 0), reverse=True)[:limit]
            )
        for key in candidate_ids:
            if key not in file_counts and key not in adjacency:
                continue
            node_meta[key] = {
                "id": key,
                "label": key,
                "type": view,
                "language": None,
                "path": None,
                "file_id": None,
                "degree": degrees.get(key, 0),
                "metadata": {"fileCount": file_counts.get(key, 0)},
            }

    # Focus neighborhood limit: prioritize by distance if focus given.
    if focus and len(node_meta) > limit:
        adjacency_undirected = adjacency
        ordered = sorted(
            node_meta.values(),
            key=lambda node: (
                0 if node["id"] == focus else 1,
                -node["degree"],
            ),
        )
        node_meta = {node["id"]: node for node in ordered[:limit]}

    selected = set(node_meta)
    nodes = list(node_meta.values())
    edges = []
    for index, ((source, target), entry) in enumerate(sorted(edge_weights.items())):
        if source not in selected or target not in selected:
            continue
        edges.append(
            {
                "id": f"e{index}",
                "source": source,
                "target": target,
                "type": entry["type"],
                "confidence": entry["confidence"],
                "weight": entry["weight"],
                "label": None,
            }
        )

    if include_external:
        external_sorted = sorted(
            external_weights.items(), key=lambda item: item[1]["weight"], reverse=True
        )[:30]
        for module, entry in external_sorted:
            node_id = f"external:{module}"
            nodes.append(
                {
                    "id": node_id,
                    "label": module,
                    "type": "external",
                    "language": None,
                    "path": None,
                    "file_id": None,
                    "degree": entry["weight"],
                    "metadata": {
                        "importers": sorted(entry["importers"])[:8],
                        "importerCount": len(entry["importers"]),
                    },
                }
            )
        if query or focus:
            selected_paths = {
                node["path"] for node in nodes if node.get("path")
            }
            for module, entry in external_sorted:
                importers = entry["importers"]
                if not importers or not any(path in selected_paths for path in importers):
                    continue
                for importer_path in list(importers)[:4]:
                    importer = next(
                        (f for f in files if f.path == importer_path), None
                    )
                    if importer is None:
                        continue
                    target_id = f"external:{module}"
                    importer_node = (
                        importer.id
                        if view == "file"
                        else _group_key(importer.path, view)
                    )
                    if importer_node not in selected:
                        continue
                    edges.append(
                        {
                            "id": f"ext-{len(edges)}",
                            "source": importer_node,
                            "target": target_id,
                            "type": "external",
                            "confidence": "confirmed",
                            "weight": 1,
                            "label": module,
                        }
                    )
        else:
            for module, entry in external_sorted[:15]:
                for importer_path in list(entry["importers"])[:3]:
                    importer = next((f for f in files if f.path == importer_path), None)
                    if importer is None:
                        continue
                    importer_node = (
                        importer.id
                        if view == "file"
                        else _group_key(importer.path, view)
                    )
                    if importer_node not in selected:
                        continue
                    edges.append(
                        {
                            "id": f"ext-{len(edges)}",
                            "source": importer_node,
                            "target": f"external:{module}",
                            "type": "external",
                            "confidence": "confirmed",
                            "weight": 1,
                            "label": module,
                        }
                    )

    total_nodes = len(files) if view == "file" else len(
        {_group_key(file.path, view) for file in files if not file.is_binary}
    )
    highest_degree = sorted(
        (
            {"id": node["id"], "label": node["label"], "degree": node["degree"]}
            for node in nodes
            if node["type"] != "external"
        ),
        key=lambda item: item["degree"],
        reverse=True,
    )[:8]
    density = None
    if len(selected) > 1:
        density = round(
            min(1.0, len(edges) / (len(selected) * (len(selected) - 1))), 4
        )
    external_list = [
        {
            "name": module,
            "count": entry["weight"],
        }
        for module, entry in sorted(
            external_weights.items(), key=lambda item: item[1]["weight"], reverse=True
        )[:20]
    ]
    return {
        "view": view,
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "total_nodes": total_nodes,
            "truncated": len(nodes) >= limit and not (query or focus),
            "cycle_count": len(cycles),
            "external_count": len(external_weights),
            "density": density,
            "highest_degree": highest_degree,
        },
        "cycles": cycles[:15],
        "external": external_list,
    }


def build_call_graph(
    db: Session,
    repository_id: str,
    root_symbol_id: str | None = None,
    depth: int = 2,
    direction: str = "both",
    limit: int = 200,
) -> dict:
    symbols = db.query(Symbol).filter(Symbol.repository_id == repository_id).all()
    symbol_by_id = {symbol.id: symbol for symbol in symbols}
    files = db.query(RepoFile).filter(RepoFile.repository_id == repository_id).all()
    file_by_id = {file.id: file for file in files}
    calls = db.query(FunctionCall).filter(FunctionCall.repository_id == repository_id).all()
    resolved = [call for call in calls if call.callee_symbol_id and call.caller_symbol_id]
    unresolved = [call for call in calls if call.caller_symbol_id and not call.callee_symbol_id]

    outgoing: dict[str, list] = defaultdict(list)
    incoming: dict[str, list] = defaultdict(list)
    for call in resolved:
        outgoing[call.caller_symbol_id].append(call)
        incoming[call.callee_symbol_id].append(call)

    if root_symbol_id is None:
        degree = defaultdict(int)
        for call in resolved:
            degree[call.caller_symbol_id] += 1
            degree[call.callee_symbol_id] += 1
        top = set(sorted(degree, key=lambda node: degree[node], reverse=True)[:30])
        selected_calls = [
            call
            for call in resolved
            if call.caller_symbol_id in top and call.callee_symbol_id in top
        ][: limit]
        node_ids = set()
        for call in selected_calls:
            node_ids.add(call.caller_symbol_id)
            node_ids.add(call.callee_symbol_id)
        nodes = []
        for symbol_id in node_ids:
            symbol = symbol_by_id.get(symbol_id)
            if symbol is None:
                continue
            file = file_by_id.get(symbol.file_id)
            nodes.append(
                {
                    "id": symbol.id,
                    "label": symbol.name,
                    "type": symbol.symbol_type,
                    "language": symbol.language,
                    "path": file.path if file else None,
                    "file_id": symbol.file_id,
                    "symbol_id": symbol.id,
                    "degree": degree[symbol_id],
                    "metadata": {
                        "qualifiedName": symbol.qualified_name,
                        "startLine": symbol.start_line,
                        "endLine": symbol.end_line,
                    },
                }
            )
        edges = [
            {
                "id": call.id,
                "source": call.caller_symbol_id,
                "target": call.callee_symbol_id,
                "type": "call",
                "confidence": call.confidence,
                "weight": 1,
                "label": None,
            }
            for call in selected_calls
        ]
        return {
            "root_symbol_id": None,
            "nodes": nodes,
            "edges": edges,
            "truncated": len(selected_calls) >= limit,
            "unresolved": [
                {
                    "callerId": call.caller_symbol_id,
                    "name": call.callee_name,
                    "line": call.line,
                    "fileId": call.file_id,
                }
                for call in unresolved[:25]
            ],
            "depth": depth,
            "direction": direction,
        }

    root = symbol_by_id.get(root_symbol_id)
    if root is None:
        return {
            "root_symbol_id": root_symbol_id,
            "nodes": [],
            "edges": [],
            "truncated": False,
            "unresolved": [],
            "depth": depth,
            "direction": direction,
        }

    visited = {root_symbol_id}
    frontier = {root_symbol_id}
    edges_by_id: dict[str, dict] = {}
    unresolved_items: list[dict] = []
    for _ in range(max(1, depth)):
        next_frontier: set[str] = set()
        for node in list(frontier):
            call_list = []
            if direction in ("both", "callees"):
                call_list.extend(outgoing.get(node, []))
            if direction in ("both", "callers"):
                call_list.extend(incoming.get(node, []))
            for call in call_list:
                if call.callee_symbol_id is None:
                    continue
                edge_key = f"{call.caller_symbol_id}->{call.callee_symbol_id}"
                edges_by_id.setdefault(
                    edge_key,
                    {
                        "id": call.id,
                        "source": call.caller_symbol_id,
                        "target": call.callee_symbol_id,
                        "type": "call",
                        "confidence": call.confidence,
                        "weight": 1,
                        "label": None,
                    },
                )
                other = (
                    call.callee_symbol_id
                    if call.caller_symbol_id == node
                    else call.caller_symbol_id
                )
                if other not in visited:
                    next_frontier.add(other)
                    visited.add(other)
        frontier = next_frontier
        if not frontier or len(visited) >= limit:
            break

    node_ids = set(visited)
    selected_edges = [
        edge for edge in edges_by_id.values() if edge["source"] in node_ids and edge["target"] in node_ids
    ][:limit]
    # Add unresolved direct callees for each visited caller.
    outgoing_unresolved = defaultdict(list)
    for call in unresolved:
        if call.caller_symbol_id in node_ids:
            outgoing_unresolved[call.caller_symbol_id].append(call)
    unresolved_nodes = []
    for caller_id, items in outgoing_unresolved.items():
        for call in items[:6]:
            node_id = f"unresolved:{call.id}"
            unresolved_nodes.append(
                {
                    "id": node_id,
                    "label": call.callee_name,
                    "type": "unresolved",
                    "language": (symbol_by_id.get(caller_id).language if symbol_by_id.get(caller_id) else None),
                    "path": file_by_id.get(call.file_id).path if file_by_id.get(call.file_id) else None,
                    "file_id": call.file_id,
                    "symbol_id": None,
                    "degree": 0,
                    "metadata": {
                        "line": call.line,
                        "confidence": call.confidence,
                        "note": "Callee could not be statically resolved.",
                    },
                }
            )
            selected_edges.append(
                {
                    "id": f"unres-{call.id}",
                    "source": caller_id,
                    "target": node_id,
                    "type": "unresolved",
                    "confidence": "inferred",
                    "weight": 1,
                    "label": call.callee_name,
                }
            )
            unresolved_items.append(
                {
                    "callerId": caller_id,
                    "name": call.callee_name,
                    "line": call.line,
                    "fileId": call.file_id,
                }
            )
    nodes = []
    for symbol_id in node_ids:
        symbol = symbol_by_id.get(symbol_id)
        if symbol is None:
            continue
        file = file_by_id.get(symbol.file_id)
        nodes.append(
            {
                "id": symbol.id,
                "label": symbol.name,
                "type": symbol.symbol_type,
                "language": symbol.language,
                "path": file.path if file else None,
                "file_id": symbol.file_id,
                "symbol_id": symbol.id,
                "degree": len(outgoing.get(symbol_id, [])) + len(incoming.get(symbol_id, [])),
                "metadata": {
                    "qualifiedName": symbol.qualified_name,
                    "startLine": symbol.start_line,
                    "endLine": symbol.end_line,
                    "isRoot": symbol_id == root_symbol_id,
                },
            }
        )
    nodes.extend(unresolved_nodes)
    return {
        "root_symbol_id": root_symbol_id,
        "nodes": nodes,
        "edges": selected_edges,
        "truncated": len(visited) >= limit,
        "unresolved": unresolved_items[:20],
        "depth": depth,
        "direction": direction,
    }


def build_impact(
    db: Session,
    repository_id: str,
    symbol_id: str | None = None,
    file_id: str | None = None,
    depth: int = 3,
) -> dict | None:
    symbol = None
    file = None
    if symbol_id:
        symbol = db.query(Symbol).filter(
            Symbol.id == symbol_id, Symbol.repository_id == repository_id
        ).first()
        if symbol is None:
            return None
        file = db.query(RepoFile).filter(RepoFile.id == symbol.file_id).first()
    elif file_id:
        file = db.query(RepoFile).filter(
            RepoFile.id == file_id, RepoFile.repository_id == repository_id
        ).first()
        if file is None:
            return None
    else:
        return None

    files = db.query(RepoFile).filter(RepoFile.repository_id == repository_id).all()
    file_by_id = {item.id: item for item in files}
    symbols = db.query(Symbol).filter(Symbol.repository_id == repository_id).all()
    symbol_by_id = {item.id: item for item in symbols}
    calls = db.query(FunctionCall).filter(FunctionCall.repository_id == repository_id).all()
    resolved_calls = [call for call in calls if call.callee_symbol_id and call.caller_symbol_id]
    incoming = defaultdict(list)
    for call in resolved_calls:
        incoming[call.callee_symbol_id].append(call)

    direct_callers: list[dict] = []
    indirect_callers: list[dict] = []
    nodes: list[dict] = []
    edges: list[dict] = []
    impacted_file_ids: set[str] = set()
    impacted_symbol_ids: set[str] = set()

    if symbol:
        direct_ids = set()
        queue = [(symbol.id, 0)]
        visited = {symbol.id}
        while queue:
            current_id, current_depth = queue.pop(0)
            if current_depth >= depth:
                continue
            for call in incoming.get(current_id, []):
                caller = symbol_by_id.get(call.caller_symbol_id)
                if caller is None:
                    continue
                entry = {
                    "symbol": _symbol_ref(caller, file_by_id),
                    "depth": current_depth + 1,
                    "resolved": True,
                    "confidence": call.confidence,
                }
                if current_depth == 0:
                    direct_callers.append(entry)
                    direct_ids.add(caller.id)
                else:
                    if caller.id not in direct_ids:
                        indirect_callers.append(entry)
                edges.append(
                    {
                        "id": call.id,
                        "source": caller.id,
                        "target": current_id,
                        "type": "call",
                        "confidence": call.confidence,
                    }
                )
                if caller.id not in visited:
                    visited.add(caller.id)
                    impacted_file_ids.add(caller.file_id)
                    impacted_symbol_ids.add(caller.id)
                    nodes.append(
                        _graph_symbol_node(caller, file_by_id, depth=current_depth + 1)
                    )
                    queue.append((caller.id, current_depth + 1))
        nodes.insert(0, _graph_symbol_node(symbol, file_by_id, depth=0))
        impacted_file_ids.add(symbol.file_id)
        impacted_symbol_ids.add(symbol.id)
        target_payload = _symbol_ref(symbol, file_by_id)
        target_type = "symbol"
    else:
        target_payload = {
            "fileId": file.id,
            "path": file.path,
            "language": file.language,
            "lineCount": file.line_count,
        }
        target_type = "file"
        impacted_file_ids.add(file.id)
        nodes.append(
            {
                "id": file.id,
                "label": PurePosixPath(file.path).name,
                "type": "file",
                "language": file.language,
                "path": file.path,
                "file_id": file.id,
                "degree": 0,
                "metadata": {"isTarget": True},
            }
        )

    # File-level reverse dependency traversal.
    dependencies = db.query(Dependency).filter(Dependency.repository_id == repository_id).all()
    reverse_deps = defaultdict(set)
    forward_deps = defaultdict(set)
    for dependency in dependencies:
        if dependency.source_file_id and dependency.target_file_id:
            reverse_deps[dependency.target_file_id].add(dependency.source_file_id)
            forward_deps[dependency.source_file_id].add(dependency.target_file_id)
    dependent_file_ids = set(reverse_deps.get(file.id, set())) if file else set()
    for caller in direct_callers + indirect_callers:
        caller_file_id = caller["symbol"]["fileId"]
        dependent_file_ids.add(caller_file_id)
    # Expand impacted files by reverse dependencies one more level.
    frontier = set(dependent_file_ids)
    for _ in range(max(1, depth - 1)):
        next_frontier = set()
        for current in frontier:
            for importer in reverse_deps.get(current, set()):
                if importer not in dependent_file_ids:
                    next_frontier.add(importer)
        dependent_file_ids |= next_frontier
        frontier = next_frontier
        if not frontier:
            break
    impacted_file_ids |= dependent_file_ids
    for impacted_file in impacted_file_ids:
        if impacted_file not in file_by_id:
            continue
        if symbol is None and impacted_file == file.id:
            continue
        nodes.append(
            {
                "id": impacted_file,
                "label": PurePosixPath(file_by_id[impacted_file].path).name,
                "type": "file",
                "language": file_by_id[impacted_file].language,
                "path": file_by_id[impacted_file].path,
                "file_id": impacted_file,
                "degree": 0,
                "metadata": {
                    "impacted": True,
                    "direct": impacted_file in dependent_file_ids,
                },
            }
        )
    if file:
        for source_id in reverse_deps.get(file.id, set()):
            edges.append(
                {
                    "id": f"impact-{source_id}-{file.id}",
                    "source": source_id,
                    "target": file.id,
                    "type": "dependency",
                    "confidence": "confirmed",
                }
            )

    related_endpoints = []
    endpoint_symbol_ids = set(impacted_symbol_ids)
    if symbol:
        endpoint_symbol_ids.add(symbol.id)
    if endpoint_symbol_ids or impacted_file_ids:
        from app.models import ApiEndpoint

        endpoints = (
            db.query(ApiEndpoint)
            .filter(ApiEndpoint.repository_id == repository_id)
            .all()
        )
        for endpoint in endpoints:
            if endpoint.file_id in impacted_file_ids or endpoint.handler_symbol_id in endpoint_symbol_ids:
                related_endpoints.append(
                    {
                        "id": endpoint.id,
                        "method": endpoint.method,
                        "path": endpoint.path,
                        "fileId": endpoint.file_id,
                        "filePath": file_by_id.get(endpoint.file_id).path
                        if file_by_id.get(endpoint.file_id)
                        else None,
                        "handler": endpoint.handler_name,
                    }
                )
    related_models = []
    from app.models import DatabaseModel

    models = (
        db.query(DatabaseModel)
        .filter(DatabaseModel.repository_id == repository_id)
        .all()
    )
    for model in models:
        if model.file_id in impacted_file_ids:
            related_models.append(
                {
                    "id": model.id,
                    "name": model.name,
                    "tableName": model.table_name,
                    "orm": model.orm,
                    "fileId": model.file_id,
                    "filePath": file_by_id.get(model.file_id).path
                    if file_by_id.get(model.file_id)
                    else None,
                }
            )
    from app.models import ArchitectureComponent

    components = (
        db.query(ArchitectureComponent)
        .filter(ArchitectureComponent.repository_id == repository_id)
        .all()
    )
    connected_components = [
        {
            "id": component.id,
            "name": component.name,
            "type": component.component_type,
            "fileCount": len(
                [item for item in component.file_ids or [] if item in impacted_file_ids]
            ),
        }
        for component in components
        if set(component.file_ids or []) & impacted_file_ids
    ]

    dependent_files = [
        {
            "id": file_id_value,
            "path": file_by_id[file_id_value].path,
            "language": file_by_id[file_id_value].language,
        }
        for file_id_value in dependent_file_ids
        if file_id_value in file_by_id
    ]
    impacted_files = [
        {
            "id": file_id_value,
            "path": file_by_id[file_id_value].path,
            "language": file_by_id[file_id_value].language,
        }
        for file_id_value in impacted_file_ids
        if file_id_value in file_by_id
    ]
    total_affected = (
        len({caller["symbol"]["id"] for caller in direct_callers + indirect_callers})
        + len(impacted_files)
        + len(related_endpoints)
    )
    return {
        "target_type": target_type,
        "target": target_payload,
        "direct_callers": direct_callers,
        "indirect_callers": indirect_callers,
        "dependent_files": dependent_files,
        "impacted_files": impacted_files,
        "related_endpoints": related_endpoints,
        "related_models": related_models,
        "connected_components": connected_components,
        "nodes": nodes,
        "edges": edges,
        "total_affected": total_affected,
        "disclaimer": (
            "Static dependency analysis based on indexed imports and resolved call relationships. "
            "It does not guarantee runtime impact: dynamic dispatch, reflection, framework conventions, "
            "and external consumers are not fully observable."
        ),
    }


def _symbol_ref(symbol: Symbol, file_by_id: dict[str, RepoFile]) -> dict:
    file = file_by_id.get(symbol.file_id)
    return {
        "id": symbol.id,
        "name": symbol.name,
        "qualifiedName": symbol.qualified_name,
        "symbolType": symbol.symbol_type,
        "fileId": symbol.file_id,
        "filePath": file.path if file else None,
        "startLine": symbol.start_line,
        "endLine": symbol.end_line,
    }


def _graph_symbol_node(symbol: Symbol, file_by_id: dict[str, RepoFile], depth: int) -> dict:
    file = file_by_id.get(symbol.file_id)
    return {
        "id": symbol.id,
        "label": symbol.name,
        "type": symbol.symbol_type,
        "language": symbol.language,
        "path": file.path if file else None,
        "file_id": symbol.file_id,
        "symbol_id": symbol.id,
        "degree": 0,
        "metadata": {
            "qualifiedName": symbol.qualified_name,
            "isTarget": depth == 0,
            "hop": depth,
        },
    }
