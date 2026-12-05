from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Protocol

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


class UnitSymbol(Protocol):
    name: str
    qualified_name: str
    symbol_type: str
    start_line: int
    end_line: int
    decorators: list[str]
    parameters: list[dict]
    docstring: str | None


@dataclass
class SourceUnit:
    file_id: str
    path: str
    language: str | None
    content: str
    symbols: list[Any] = field(default_factory=list)
    package: str | None = None


@dataclass
class EndpointData:
    file_id: str
    method: str
    path: str
    framework: str
    line: int
    handler_name: str | None = None
    parameters: list[dict] = field(default_factory=list)
    request_model: str | None = None
    response_model: str | None = None
    auth_required: bool | None = None
    summary: str | None = None
    confidence: str = "confirmed"
    evidence: dict = field(default_factory=dict)


def join_paths(*parts: str | None) -> str:
    pieces = []
    for part in parts:
        if part is None:
            continue
        part = str(part).strip()
        if not part:
            continue
        pieces.append(part.strip("/"))
    joined = "/".join(piece for piece in pieces if piece)
    return "/" + joined if joined else "/"


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def first_sentence(text: str | None) -> str | None:
    if not text:
        return None
    cleaned = " ".join(text.strip().split())
    if not cleaned:
        return None
    return cleaned[:240]


def _looks_authenticated(text: str, decorators: list[str]) -> bool | None:
    haystack = (" ".join(decorators) + " " + text).lower()
    auth_tokens = (
        "auth", "login_required", "permission", "security", "jwt", "token",
        "current_user", "apikey", "api_key", "authenticate", "guard",
    )
    if any(token in haystack for token in auth_tokens):
        return True
    return None


def _find_symbol(symbols: list[Any], line: int | None = None, name: str | None = None):
    if name:
        for symbol in symbols:
            if symbol.name == name:
                return symbol
    if line is not None:
        for symbol in symbols:
            if symbol.start_line <= line <= symbol.end_line and symbol.symbol_type in (
                "function", "method", "constructor"
            ):
                return symbol
    return None


def _decorator_methods(decorator: str) -> tuple[str, str] | None:
    match = re.search(
        r"\.(get|post|put|patch|delete|options|head)\s*\(\s*[\"']([^\"']*)",
        decorator,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).upper(), match.group(2)
    return None


def detect_fastapi(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    if "FastAPI" not in frameworks:
        return []
    endpoints: list[EndpointData] = []
    all_source = "\n".join(unit.content for unit in units if unit.language == "python")
    router_prefixes: dict[str, str] = {}
    for match in re.finditer(
        r"(\w+)\s*=\s*(?:fastapi\.)?APIRouter\s*\(([^)]*)\)", all_source, re.DOTALL
    ):
        prefix_match = re.search(r"prefix\s*=\s*[\"']([^\"']*)", match.group(2))
        if prefix_match:
            router_prefixes[match.group(1)] = prefix_match.group(1)
    app_prefixes = {"app": "", "application": ""}

    for unit in units:
        if unit.language != "python":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type not in ("function", "method"):
                continue
            for decorator in symbol.decorators:
                methods_route = _decorator_methods(decorator)
                route_kind = None
                path = ""
                method = ""
                if methods_route:
                    method, path = methods_route
                    route_kind = "http"
                else:
                    api_route = re.search(
                        r"\.api_route\s*\(\s*[\"']([^\"']*)[\"']([^)]*)",
                        decorator,
                        re.DOTALL,
                    )
                    if api_route:
                        path = api_route.group(1)
                        methods_match = re.search(
                            r"methods\s*=\s*\[([^\]]*)\]", api_route.group(2)
                        )
                        if methods_match:
                            for m in re.findall(r"[\"'](\w+)[\"']", methods_match.group(1)):
                                if m.lower() in HTTP_METHODS:
                                    multi = _fastapi_endpoint(
                                        unit, symbol, decorator, m.upper(), path
                                    )
                                    endpoints.append(multi)
                        continue
                if route_kind is None:
                    continue
                prefix_match = re.match(r"@(\w+)\.", decorator)
                prefix = ""
                if prefix_match:
                    owner = prefix_match.group(1)
                    prefix = router_prefixes.get(owner) or app_prefixes.get(owner, "")
                full_path = join_paths(prefix, path)
                endpoints.append(
                    _fastapi_endpoint(unit, symbol, decorator, method, full_path)
                )
    return endpoints


def _fastapi_endpoint(unit: SourceUnit, symbol, decorator: str, method: str, path: str):
    response_match = re.search(r"response_model\s*=\s*([A-Za-z_][\w\.\[\], ]*)", decorator)
    request_model = None
    for param in symbol.parameters or []:
        param_type = (param.get("type") or "").strip()
        default = (param.get("default") or "").strip()
        if not param_type or param_type in ("str", "int", "float", "bool", "bytes", "dict", "list"):
            continue
        if param_type in ("Request", "Response", "BackgroundTasks", "UploadFile"):
            continue
        if default.startswith(("Depends(", "Security(", "Query(", "Path(", "Header(", "Body(")):
            continue
        request_model = param_type
        break
    return EndpointData(
        file_id=unit.file_id,
        method=method,
        path=path,
        framework="FastAPI",
        line=symbol.start_line,
        handler_name=symbol.name,
        parameters=symbol.parameters or [],
        request_model=request_model,
        response_model=response_match.group(1).strip() if response_match else None,
        auth_required=_looks_authenticated(
            " ".join(
                [decorator, " ".join(str(p.get("default") or "") for p in symbol.parameters or [])]
            ),
            [decorator],
        ),
        summary=first_sentence(symbol.docstring),
        confidence="confirmed",
        evidence={"decorator": decorator},
    )


def detect_flask(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    if "Flask" not in frameworks:
        return []
    endpoints: list[EndpointData] = []
    blueprints: dict[str, str] = {}
    for unit in units:
        if unit.language != "python":
            continue
        for match in re.finditer(
            r"(\w+)\s*=\s*(?:flask\.)?Blueprint\s*\(([^)]*)\)", unit.content, re.DOTALL
        ):
            prefix_match = re.search(r"url_prefix\s*=\s*[\"']([^\"']*)", match.group(2))
            if prefix_match:
                blueprints[match.group(1)] = prefix_match.group(1)
        for symbol in unit.symbols:
            if symbol.symbol_type not in ("function", "method"):
                continue
            for decorator in symbol.decorators:
                route = re.search(r"@(\w+)\.route\s*\(\s*[\"']([^\"']*)[\"']([^)]*)", decorator)
                if route:
                    owner, path, args = route.group(1), route.group(2), route.group(3)
                    methods = re.findall(r"[\"'](GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)[\"']", args, re.IGNORECASE)
                    if not methods:
                        methods = ["GET"]
                    prefix = blueprints.get(owner, "")
                    for method in methods:
                        endpoints.append(
                            _flask_endpoint(unit, symbol, decorator, method.upper(), join_paths(prefix, path))
                        )
                    continue
                shortcut = re.search(
                    r"@(\w+)\.(get|post|put|patch|delete)\s*\(\s*[\"']([^\"']*)[\"']", decorator, re.IGNORECASE
                )
                if shortcut:
                    owner, method, path = shortcut.group(1), shortcut.group(2), shortcut.group(3)
                    endpoints.append(
                        _flask_endpoint(
                            unit, symbol, decorator, method.upper(), join_paths(blueprints.get(owner, ""), path)
                        )
                    )
    return endpoints


def _flask_endpoint(unit: SourceUnit, symbol, decorator: str, method: str, path: str):
    request_model = next(
        (
            p.get("type")
            for p in symbol.parameters or []
            if p.get("type") and p.get("type") not in ("str", "int", "float", "bool", "dict")
        ),
        None,
    )
    return EndpointData(
        file_id=unit.file_id,
        method=method,
        path=path,
        framework="Flask",
        line=symbol.start_line,
        handler_name=symbol.name,
        parameters=symbol.parameters or [],
        request_model=request_model,
        auth_required=_looks_authenticated("", [decorator]),
        summary=first_sentence(symbol.docstring),
        confidence="confirmed",
        evidence={"decorator": decorator},
    )


DJANGO_PATTERN = re.compile(
    r"(?:path|re_path)\s*\(\s*[\"']([^\"']*)[\"']\s*,\s*([^,\n]+)",
)


def detect_django(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    if "Django" not in frameworks:
        return []
    urls_units = [u for u in units if u.path.endswith("urls.py")]
    if not urls_units:
        return []
    by_module: dict[str, SourceUnit] = {}
    for unit in units:
        module = unit.path[:-3].replace("/", ".")
        by_module[module] = unit
    endpoints: list[EndpointData] = []

    def expand(unit: SourceUnit, prefix: str, depth: int, seen: set[str]) -> None:
        if depth > 6 or unit.path in seen:
            return
        seen = seen | {unit.path}
        for match in DJANGO_PATTERN.finditer(unit.content):
            sub_path, target = match.group(1), match.group(2).strip()
            include_match = re.search(r"include\s*\(\s*[\"']([^\"']+)[\"']", target)
            if include_match:
                module = include_match.group(1)
                child = by_module.get(module)
                if child is None:
                    for candidate_module, candidate_unit in by_module.items():
                        if candidate_module.endswith("." + module) or candidate_module == module:
                            child = candidate_unit
                            break
                if child is not None:
                    expand(child, join_paths(prefix, sub_path), depth + 1, seen)
                continue
            if target.startswith("include"):
                continue
            handler = target.split(",")[0].strip()
            handler_name = handler.rsplit(".", 1)[-1].strip("()")
            line = line_of(unit.content, match.start())
            endpoints.append(
                EndpointData(
                    file_id=unit.file_id,
                    method="ANY",
                    path=join_paths(prefix, sub_path),
                    framework="Django",
                    line=line,
                    handler_name=handler_name,
                    auth_required=True if any(
                        token in handler.lower() for token in ("auth", "permission")
                    ) else None,
                    confidence="inferred",
                    evidence={
                        "pattern": match.group(0)[:200],
                        "note": "HTTP method cannot be determined statically from a Django URL pattern.",
                    },
                )
            )

    for unit in urls_units:
        expand(unit, "", 0, set())
    return endpoints


EXPRESS_ROUTE = re.compile(
    r"\b(?:app|router|server|api|routes?)\s*\.\s*(get|post|put|patch|delete|options|head|all)\s*\(\s*[\"'`]([^\"'`]+)[\"'`]",
    re.IGNORECASE,
)
EXPRESS_CHAINED = re.compile(
    r"\.route\s*\(\s*[\"'`]([^\"'`]+)[\"'`]\s*\)\s*((?:\.\s*(?:get|post|put|patch|delete|options|head|all)\s*\([^)]*\)\s*)+)",
    re.IGNORECASE,
)


def detect_express(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    evidence_exists = "Express" in frameworks or any(
        "from 'express'" in u.content
        or 'from "express"' in u.content
        or 'require("express")' in u.content
        or "require('express')" in u.content
        for u in units
    )
    if not evidence_exists:
        return []
    endpoints: list[EndpointData] = []
    for unit in units:
        if unit.language not in ("javascript", "typescript"):
            continue
        lines = unit.content.splitlines()
        for match in EXPRESS_ROUTE.finditer(unit.content):
            line_no = line_of(unit.content, match.start())
            line_text = lines[line_no - 1] if 0 <= line_no - 1 < len(lines) else ""
            stripped = line_text.lstrip()
            if stripped.startswith(("//", "*", "/*")):
                continue
            method = match.group(1).upper()
            path = match.group(2)
            remainder = unit.content[match.end() : match.end() + 400]
            handler_match = re.search(r",\s*(?:async\s*)?([A-Za-z_$][\w$]*)\s*(?:[,\)])", remainder)
            endpoints.append(
                EndpointData(
                    file_id=unit.file_id,
                    method="ANY" if method == "ALL" else method,
                    path=path,
                    framework="Express",
                    line=line_no,
                    handler_name=handler_match.group(1) if handler_match else None,
                    auth_required=_looks_authenticated(line_text, [line_text]),
                    confidence="confirmed" if "Express" in frameworks else "inferred",
                    evidence={"expression": match.group(0)[:200]},
                )
            )
        for match in EXPRESS_CHAINED.finditer(unit.content):
            path = match.group(1)
            for method in re.findall(
                r"\.\s*(get|post|put|patch|delete|options|head|all)\s*\(", match.group(2), re.IGNORECASE
            ):
                endpoints.append(
                    EndpointData(
                        file_id=unit.file_id,
                        method="ANY" if method.lower() == "all" else method.upper(),
                        path=path,
                        framework="Express",
                        line=line_of(unit.content, match.start()),
                        confidence="inferred",
                        evidence={"expression": match.group(0)[:200]},
                    )
                )
    return endpoints


def detect_nestjs(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    if "NestJS" not in frameworks:
        return []
    endpoints: list[EndpointData] = []
    for unit in units:
        if unit.language != "typescript":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            controller = None
            for decorator in symbol.decorators:
                match = re.search(r"@Controller\s*\(\s*[\"']?([^\"')]*)", decorator)
                if match:
                    controller = match.group(1)
                    break
            if controller is None and not any("@Controller" in d for d in symbol.decorators):
                continue
            prefix = controller or ""
            for child in [
                s for s in unit.symbols
                if s.symbol_type == "method" and s.parent_key == symbol.key
            ]:
                for decorator in child.decorators:
                    match = re.search(
                        r"@(Get|Post|Put|Patch|Delete|Options|Head)\s*\(\s*[\"']?([^\"')]*)",
                        decorator,
                    )
                    if not match:
                        continue
                    endpoints.append(
                        EndpointData(
                            file_id=unit.file_id,
                            method=match.group(1).upper(),
                            path=join_paths(prefix, match.group(2)),
                            framework="NestJS",
                            line=child.start_line,
                            handler_name=child.name,
                            parameters=child.parameters or [],
                            auth_required=_looks_authenticated(
                                " ".join(child.decorators + symbol.decorators), child.decorators
                            ),
                            summary=first_sentence(child.docstring),
                            confidence="confirmed",
                            evidence={"controller": symbol.name, "decorator": decorator},
                        )
                    )
    return endpoints


SPRING_MAPPING = {
    "GetMapping": "GET",
    "PostMapping": "POST",
    "PutMapping": "PUT",
    "PatchMapping": "PATCH",
    "DeleteMapping": "DELETE",
    "RequestMapping": None,
}


def detect_spring(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    if "Spring Boot" not in frameworks:
        return []
    endpoints: list[EndpointData] = []
    for unit in units:
        if unit.language != "java":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            decorators = " ".join(symbol.decorators)
            if not re.search(r"@(RestController|Controller)\b", decorators) and "@RequestMapping" not in decorators:
                continue
            prefix = ""
            prefix_match = re.search(r"@RequestMapping\s*\(\s*(?:value\s*=\s*)?[\"']([^\"']*)", decorators)
            if prefix_match:
                prefix = prefix_match.group(1)
            for method_symbol in [
                s for s in unit.symbols
                if s.symbol_type == "method" and s.parent_key == symbol.key
            ]:
                for decorator in method_symbol.decorators:
                    match = re.search(
                        r"@(GetMapping|PostMapping|PutMapping|PatchMapping|DeleteMapping|RequestMapping)\s*(?:\(\s*(?:value\s*=\s*)?[\"']([^\"']*)[\"'])?",
                        decorator,
                    )
                    if not match:
                        continue
                    route = match.group(2) or ""
                    http_method = SPRING_MAPPING.get(match.group(1))
                    if http_method is None:
                        method_match = re.search(r"RequestMethod\.(GET|POST|PUT|PATCH|DELETE)", decorator)
                        http_method = method_match.group(1) if method_match else "ANY"
                    endpoints.append(
                        EndpointData(
                            file_id=unit.file_id,
                            method=http_method,
                            path=join_paths(prefix, route),
                            framework="Spring Boot",
                            line=method_symbol.start_line,
                            handler_name=method_symbol.name,
                            parameters=method_symbol.parameters or [],
                            auth_required=_looks_authenticated(
                                " ".join(method_symbol.decorators + symbol.decorators),
                                method_symbol.decorators,
                            ),
                            summary=first_sentence(method_symbol.docstring),
                            confidence="confirmed",
                            evidence={"controller": symbol.name, "decorator": decorator},
                        )
                    )
    return endpoints


LARAVEL_ROUTE = re.compile(
    r"Route::(get|post|put|patch|delete|options|any)\s*\(\s*[\"']([^\"']+)[\"']\s*,\s*([^\)\]]+)",
    re.IGNORECASE,
)
LARAVEL_RESOURCE = re.compile(
    r"Route::resource\s*\(\s*[\"']([^\"']+)[\"']\s*,\s*([A-Za-z_\\]+)::class",
    re.IGNORECASE,
)
LARAVEL_GROUP_PREFIX = re.compile(r"Route::(?:prefix|group)\s*\(\s*[\"']([^\"']+)")


def detect_laravel(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    if "Laravel" not in frameworks:
        return []
    endpoints: list[EndpointData] = []
    for unit in units:
        if unit.language != "php" or not (
            "/routes/" in f"/{unit.path}" or unit.path.startswith("routes/")
        ):
            continue
        lines = unit.content.splitlines()
        prefix = ""
        for match in LARAVEL_ROUTE.finditer(unit.content):
            method = match.group(1).upper()
            path = join_paths(prefix, match.group(2))
            handler = match.group(3).strip()
            handler_name = None
            array_match = re.search(r"\[\s*([A-Za-z_\\]+)::class\s*,\s*[\"'](\w+)", handler)
            if array_match:
                handler_name = array_match.group(2)
            elif re.match(r"^[A-Za-z_\\]+::class", handler):
                handler_name = None
            elif re.match(r"^[A-Za-z_\\]+$", handler):
                handler_name = handler.rsplit("\\", 1)[-1]
            endpoints.append(
                EndpointData(
                    file_id=unit.file_id,
                    method="ANY" if method == "ANY" else method,
                    path=path,
                    framework="Laravel",
                    line=line_of(unit.content, match.start()),
                    handler_name=handler_name,
                    auth_required=True if "middleware" in unit.content[match.end(): match.end() + 300].lower() and "auth" in unit.content[match.end(): match.end() + 300].lower() else None,
                    confidence="confirmed",
                    evidence={"route": match.group(0)[:200]},
                )
            )
        for match in LARAVEL_RESOURCE.finditer(unit.content):
            path = join_paths(prefix, match.group(1))
            controller = match.group(2).rsplit("\\", 1)[-1]
            endpoints.append(
                EndpointData(
                    file_id=unit.file_id,
                    method="ANY",
                    path=join_paths(path, "{id}"),
                    framework="Laravel",
                    line=line_of(unit.content, match.start()),
                    handler_name=controller,
                    confidence="inferred",
                    evidence={"resource": match.group(0)[:200], "note": "Laravel resource route; methods are defined by the resource controller."},
                )
            )
    return endpoints


def detect_endpoints(units: list[SourceUnit], frameworks: list[str]) -> list[EndpointData]:
    endpoints: list[EndpointData] = []
    for detector in (
        detect_fastapi,
        detect_flask,
        detect_django,
        detect_express,
        detect_nestjs,
        detect_spring,
        detect_laravel,
    ):
        try:
            endpoints.extend(detector(units, frameworks))
        except Exception:
            continue
    deduped: dict[tuple, EndpointData] = {}
    for endpoint in endpoints:
        endpoint.path = endpoint.path or "/"
        if not endpoint.path.startswith("/"):
            endpoint.path = "/" + endpoint.path
        key = (endpoint.method, endpoint.path, endpoint.file_id, endpoint.line)
        deduped.setdefault(key, endpoint)
    return sorted(deduped.values(), key=lambda e: (e.path, e.method, e.file_id))
