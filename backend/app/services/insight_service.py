from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from collections import defaultdict

import networkx as nx


@dataclass
class FindingData:
    finding_type: str
    severity: str
    title: str
    description: str
    file_id: str | None = None
    symbol_id: str | None = None
    line: int | None = None
    metric: float | None = None
    evidence: dict = field(default_factory=dict)


BRANCH_PATTERN = re.compile(
    r"\b(if|elif|else\s+if|for|while|case|catch|except|when|guard|match)\b|&&|\|\||\?\?"
)


def estimate_complexity(content: str, start_line: int, end_line: int) -> tuple[int, int]:
    lines = content.splitlines()[start_line - 1 : end_line]
    body = "\n".join(lines)
    count = 1 + len(BRANCH_PATTERN.findall(body))
    return count, len(lines)


def max_indentation(content: str, start_line: int, end_line: int) -> int:
    lines = content.splitlines()[start_line - 1 : end_line]
    maximum = 0
    for line in lines:
        if not line.strip():
            continue
        expanded = line.replace("\t", "    ")
        indent = len(expanded) - len(expanded.lstrip(" "))
        maximum = max(maximum, indent // 4)
    return maximum


def _cycle_findings(
    file_items: dict[str, object], dependencies: list, limit: int = 15
) -> list[FindingData]:
    graph = nx.DiGraph()
    for file_id in file_items:
        graph.add_node(file_id)
    for dependency in dependencies:
        if dependency.source_file_id and dependency.target_file_id:
            graph.add_edge(dependency.source_file_id, dependency.target_file_id)
    findings: list[FindingData] = []
    seen: set[frozenset] = set()
    for cycle in nx.simple_cycles(graph):
        if len(cycle) < 2:
            continue
        key = frozenset(cycle)
        if key in seen:
            continue
        seen.add(key)
        first = file_items.get(cycle[0])
        paths = [getattr(file_items.get(node), "path", node) for node in cycle]
        findings.append(
            FindingData(
                finding_type="circular_dependency",
                severity="warning",
                title=f"Circular dependency across {len(cycle)} files",
                description=(
                    "These files import each other in a cycle, which can make changes harder "
                    "to reason about and complicate initialization order: "
                    + " → ".join(paths + [paths[0]])
                ),
                file_id=cycle[0],
                metric=float(len(cycle)),
                evidence={"cycle": paths + [paths[0]]},
            )
        )
        if len(findings) >= limit:
            break
    return findings


def generate_findings(
    files: list,
    contents: dict[str, str],
    symbols: list,
    dependencies: list,
    imports: list,
) -> list[FindingData]:
    findings: list[FindingData] = []
    file_items = {file.id: file for file in files}
    source_files = [file for file in files if not file.is_binary and file.language]

    findings.extend(_cycle_findings(file_items, dependencies))

    # Large source files
    large = sorted(
        [file for file in source_files if file.line_count >= 800],
        key=lambda f: f.line_count,
        reverse=True,
    )
    for file in large[:20]:
        findings.append(
            FindingData(
                finding_type="large_file",
                severity="warning" if file.line_count >= 1500 else "info",
                title=f"Large source file ({file.line_count:,} lines)",
                description=(
                    f"{file.path} is a large file. Large files often contain multiple "
                    "responsibilities and are good candidates for splitting."
                ),
                file_id=file.id,
                metric=float(file.line_count),
                evidence={"lineCount": file.line_count},
            )
        )

    callable_symbols = [s for s in symbols if s.symbol_type in ("function", "method")]
    complex_findings: list[FindingData] = []
    deep_findings: list[FindingData] = []
    for symbol in callable_symbols:
        content = contents.get(symbol.file_id)
        if not content:
            continue
        complexity, length = estimate_complexity(content, symbol.start_line, symbol.end_line)
        if complexity >= 15 and length >= 10:
            complex_findings.append(
                FindingData(
                    finding_type="complex_function",
                    severity="warning" if complexity >= 25 else "info",
                    title=f"High branching complexity in {symbol.name} ({complexity})",
                    description=(
                        f"{symbol.name} contains {complexity} branch points across {length} lines "
                        "(cyclomatic complexity estimate). Consider whether the function has a single responsibility."
                    ),
                    file_id=symbol.file_id,
                    symbol_id=symbol.id,
                    line=symbol.start_line,
                    metric=float(complexity),
                    evidence={"complexity": complexity, "lines": length},
                )
            )
        indentation = max_indentation(content, symbol.start_line, symbol.end_line)
        if indentation >= 6 and length >= 20:
            deep_findings.append(
                FindingData(
                    finding_type="deep_nesting",
                    severity="info",
                    title=f"Deeply nested code in {symbol.name} ({indentation} levels)",
                    description=(
                        f"{symbol.name} reaches {indentation} indentation levels. "
                        "Early returns or extracted helpers often improve readability."
                    ),
                    file_id=symbol.file_id,
                    symbol_id=symbol.id,
                    line=symbol.start_line,
                    metric=float(indentation),
                    evidence={"indentation": indentation},
                )
            )
    findings.extend(sorted(complex_findings, key=lambda f: f.metric or 0, reverse=True)[:25])
    findings.extend(sorted(deep_findings, key=lambda f: f.metric or 0, reverse=True)[:15])

    # Potentially unused imports (heuristic)
    import_groups: dict[str, list] = defaultdict(list)
    for record in imports:
        import_groups[record.file_id].append(record)
    unused = 0
    for file_id, records in import_groups.items():
        file = file_items.get(file_id)
        content = contents.get(file_id)
        if not file or not content or file.path.endswith("__init__.py"):
            continue
        lines = content.splitlines()
        import_lines = {record.line for record in records}
        searchable = "\n".join(
            line for index, line in enumerate(lines, start=1) if index not in import_lines
        )
        for record in records:
            if unused >= 30:
                break
            if "*" in (record.imported_names or []):
                continue
            if record.module.endswith((".css", ".scss", ".sass", ".less", ".svg", ".png")):
                continue
            candidates = list(record.imported_names or [])
            last = re.split(r"[/.]", record.module.replace("\\", "/"))[-1]
            if last and last not in ("index", "__init__"):
                candidates.append(last)
            if not candidates:
                continue
            if not any(
                re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", searchable)
                for name in candidates
                if name and len(name) > 1
            ):
                findings.append(
                    FindingData(
                        finding_type="unused_import",
                        severity="info",
                        title=f"Possibly unused import: {record.module}",
                        description=(
                            f"The imported symbol from '{record.module}' was not found elsewhere "
                            "in the file. This is a textual heuristic and may miss dynamic usage or re-exports."
                        ),
                        file_id=file_id,
                        line=record.line,
                        evidence={"module": record.module, "names": record.imported_names},
                    )
                )
                unused += 1

    # Duplicate function body candidates (normalized exact matches)
    hashes: dict[str, list] = defaultdict(list)
    for symbol in callable_symbols:
        content = contents.get(symbol.file_id)
        if not content:
            continue
        rows = content.splitlines()[symbol.start_line - 1 : symbol.end_line]
        normalized_rows = []
        for row in rows:
            stripped = row.strip()
            if not stripped or stripped.startswith(("#", "//", "/*", "*")):
                continue
            normalized_rows.append(re.sub(r"\s+", "", stripped))
        body = "\n".join(normalized_rows)
        if len(normalized_rows) < 8 or len(body) < 200:
            continue
        digest = hashlib.sha256(body.encode()).hexdigest()
        hashes[digest].append(symbol)
    duplicates = [group for group in hashes.values() if len(group) > 1]
    for group in duplicates[:10]:
        names = ", ".join(f"{s.name} ({s.start_line})" for s in group[:4])
        findings.append(
            FindingData(
                finding_type="duplicate_code",
                severity="info",
                title=f"Duplicate code candidate across {len(group)} functions",
                description=(
                    f"These functions have identical normalized bodies after removing whitespace and comments: {names}. "
                    "Verify whether shared logic should be extracted."
                ),
                file_id=group[0].file_id,
                symbol_id=group[0].id,
                line=group[0].start_line,
                metric=float(len(group)),
                evidence={"symbols": [s.qualified_name for s in group]},
            )
        )

    # High connectivity + bottlenecks
    graph = nx.DiGraph()
    for file in source_files:
        graph.add_node(file.id)
    for dependency in dependencies:
        if dependency.source_file_id and dependency.target_file_id:
            graph.add_edge(dependency.source_file_id, dependency.target_file_id)
    if graph.number_of_nodes() > 0:
        degree = sorted(graph.degree, key=lambda item: item[1], reverse=True)
        for file_id, value in degree[:5]:
            if value < 4:
                continue
            file = file_items.get(file_id)
            findings.append(
                FindingData(
                    finding_type="high_connectivity",
                    severity="info",
                    title=f"Highly connected module: {file.path if file else file_id}",
                    description=(
                        f"This file has {value} direct dependency connections. Highly connected "
                        "modules can become coordination bottlenecks and are often central to the architecture."
                    ),
                    file_id=file_id,
                    metric=float(value),
                    evidence={"degree": value},
                )
            )
        if graph.number_of_nodes() <= 400 and graph.number_of_edges() > 0:
            try:
                centrality = nx.betweenness_centrality(graph)
            except Exception:
                centrality = {}
            for file_id, value in sorted(centrality.items(), key=lambda item: item[1], reverse=True)[:3]:
                if value < 0.05:
                    continue
                file = file_items.get(file_id)
                findings.append(
                    FindingData(
                        finding_type="bottleneck",
                        severity="info",
                        title=f"Potential architectural bottleneck: {file.path if file else file_id}",
                        description=(
                            f"This module lies on many dependency paths (betweenness {value:.2f}). "
                            "Changes to it may have wide-reaching effects."
                        ),
                        file_id=file_id,
                        metric=round(value, 4),
                        evidence={"betweenness": round(value, 4)},
                    )
                )
    return findings
