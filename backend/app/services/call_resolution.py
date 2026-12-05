from __future__ import annotations

from collections import defaultdict


CALLABLE_TYPES = {"function", "method", "constructor", "class"}


def resolve_calls(symbols: list, calls: list, imports: list) -> dict[str, dict]:
    """Resolve statically detectable call targets.

    Returns a map of call id -> {callee_symbol_id, strategy, confidence, resolved}.
    Only resolves unambiguous, name-based relationships. All others remain unresolved
    rather than guessing.
    """
    symbol_by_id = {s.id: s for s in symbols}
    by_file: dict[str, list] = defaultdict(list)
    by_name: dict[str, list] = defaultdict(list)
    by_qualified: dict[str, list] = defaultdict(list)
    for symbol in symbols:
        by_file[symbol.file_id].append(symbol)
        by_name[symbol.name.lower()].append(symbol)
        by_qualified[symbol.qualified_name.lower()].append(symbol)

    imports_by_file: dict[str, set[str]] = defaultdict(set)
    for record in imports:
        if record.resolved_file_id:
            imports_by_file[record.file_id].add(record.resolved_file_id)

    callable_by_file: dict[str, list] = {}
    for file_id, items in by_file.items():
        callable_by_file[file_id] = [
            s for s in items if s.symbol_type in ("function", "method", "constructor")
        ]

    results: dict[str, dict] = {}
    for call in calls:
        if not call.caller_symbol_id:
            continue
        caller = symbol_by_id.get(call.caller_symbol_id)
        if caller is None:
            continue
        name = (call.callee_name or "").strip()
        if not name:
            continue
        name_lower = name.lower()
        candidates = [
            s
            for s in by_name.get(name_lower, [])
            if s.symbol_type in CALLABLE_TYPES and s.id != caller.id
        ]
        if call.kind == "construct":
            class_candidates = [s for s in candidates if s.symbol_type == "class"]
            if class_candidates:
                candidates = class_candidates
        if not candidates:
            results[call.id] = {
                "callee_symbol_id": None,
                "strategy": "unresolved",
                "confidence": "inferred",
                "resolved": False,
            }
            continue

        receiver = (call.receiver or "").strip()
        receiver_candidates = candidates
        if receiver in ("self", "this", "cls", "static"):
            parent_class = _find_parent_class(caller, symbol_by_id)
            if parent_class is not None:
                receiver_candidates = [
                    s for s in candidates if s.file_id == caller.file_id and s.parent_symbol_id in (parent_class.id, caller.parent_symbol_id)
                ]
        elif receiver and re_identifier(receiver):
            root_receiver = receiver.split(".")[-1].split("(")[0]
            class_symbols = [
                s for s in by_name.get(root_receiver.lower(), []) if s.symbol_type in ("class", "struct", "trait", "impl")
            ]
            if class_symbols:
                class_ids = {s.id for s in class_symbols}
                receiver_candidates = [
                    s for s in candidates if s.parent_symbol_id in class_ids
                ]

        strategy = None
        chosen = None
        if receiver_candidates:
            same_file = [s for s in receiver_candidates if s.file_id == caller.file_id]
            if len(same_file) == 1:
                chosen, strategy = same_file[0], "same-file"
            elif len({s.id for s in same_file}) == 1:
                chosen, strategy = same_file[0], "same-file"
            else:
                imported = [
                    s for s in receiver_candidates if s.file_id in imports_by_file.get(caller.file_id, set())
                ]
                if len(imported) == 1:
                    chosen, strategy = imported[0], "import"
                elif receiver_candidates and _distinct(receiver_candidates) == 1:
                    chosen, strategy = receiver_candidates[0], "receiver-type"
        if chosen is None:
            imported = [
                s for s in candidates if s.file_id in imports_by_file.get(caller.file_id, set())
            ]
            if _distinct(imported) == 1:
                chosen, strategy = imported[0], "import"
        if chosen is None:
            same_file = [s for s in candidates if s.file_id == caller.file_id]
            if _distinct(same_file) == 1:
                chosen, strategy = same_file[0], "same-file"
        if chosen is None and _distinct(candidates) == 1:
            chosen, strategy = candidates[0], "global-unique"

        if chosen is not None:
            results[call.id] = {
                "callee_symbol_id": chosen.id,
                "strategy": strategy or "global-unique",
                "confidence": "confirmed" if strategy in ("same-file", "import", "relative") else "inferred",
                "resolved": True,
            }
        else:
            results[call.id] = {
                "callee_symbol_id": None,
                "strategy": "ambiguous",
                "confidence": "inferred",
                "resolved": False,
            }
    return results


def _distinct(candidates: list) -> int:
    return len({candidate.id for candidate in candidates})


def _find_parent_class(caller, symbol_by_id: dict):
    current = caller
    depth = 0
    while current.parent_symbol_id and depth < 10:
        parent = symbol_by_id.get(current.parent_symbol_id)
        if parent is None:
            return None
        if parent.symbol_type in ("class", "struct", "trait", "impl", "interface"):
            return parent
        current = parent
        depth += 1
    return None


def re_identifier(value: str) -> bool:
    import re

    return bool(re.match(r"^[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)*$", value))
