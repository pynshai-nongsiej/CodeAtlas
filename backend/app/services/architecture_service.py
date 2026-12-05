from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath

COMPONENT_META = {
    "frontend": {
        "label": "Frontend UI",
        "type": "frontend",
        "layer": "presentation",
        "description": "User interface components, pages and view logic identified from file types and directory structure.",
    },
    "api": {
        "label": "API Layer",
        "type": "api",
        "layer": "api",
        "description": "HTTP route handlers and controllers backed by detected endpoint declarations.",
    },
    "services": {
        "label": "Services / Domain",
        "type": "services",
        "layer": "domain",
        "description": "Business logic and orchestration modules identified from service/domain naming conventions.",
    },
    "data_models": {
        "label": "Data Models",
        "type": "data_models",
        "layer": "data",
        "description": "ORM entities and database models detected from framework-specific declarations.",
    },
    "data_access": {
        "label": "Data Access",
        "type": "data_access",
        "layer": "data",
        "description": "Repositories, DAOs, migrations and database access code.",
    },
    "auth": {
        "label": "Authentication",
        "type": "auth",
        "layer": "cross-cutting",
        "description": "Authentication, authorization and session handling modules.",
    },
    "config": {
        "label": "Configuration",
        "type": "config",
        "layer": "infrastructure",
        "description": "Application configuration, environment and build configuration files.",
    },
    "jobs": {
        "label": "Background Jobs",
        "type": "jobs",
        "layer": "infrastructure",
        "description": "Task queues, workers, scheduled jobs and asynchronous processing.",
    },
    "integrations": {
        "label": "External Integrations",
        "type": "integrations",
        "layer": "infrastructure",
        "description": "Clients and adapters that communicate with external services.",
    },
    "utilities": {
        "label": "Utilities",
        "type": "utilities",
        "layer": "cross-cutting",
        "description": "Shared helpers, utility functions and common libraries.",
    },
    "tests": {
        "label": "Tests",
        "type": "tests",
        "layer": "quality",
        "description": "Automated test suites and fixtures.",
    },
    "core": {
        "label": "Application Modules",
        "type": "core",
        "layer": "application",
        "description": "Source modules that do not match a more specific architectural role.",
    },
}

FRONTEND_EXTENSIONS = {".tsx", ".jsx", ".vue", ".svelte"}
CONFIG_NAMES = {
    "package.json", "tsconfig.json", "vite.config.ts", "vite.config.js", "webpack.config.js",
    "next.config.js", "next.config.mjs", "tailwind.config.js", "tailwind.config.ts",
    "dockerfile", "docker-compose.yml", "docker-compose.yaml", ".env.example", "alembic.ini",
    "pytest.ini", "setup.cfg", "tox.ini", ".eslintrc", ".eslintrc.json", ".prettierrc",
    "composer.json", "go.mod", "cargo.toml", "pom.xml", "build.gradle", "makefile",
}
CONFIG_SUFFIXES = (".config.js", ".config.ts", ".config.mjs", ".properties", ".toml", ".yaml", ".yml", ".ini")
ENTRY_NAMES = {
    "main.py", "__main__.py", "app.py", "server.py", "manage.py", "artisan",
    "index.js", "index.ts", "server.js", "server.ts", "main.go", "main.rs",
    "main.java", "program.cs", "startup.cs", "app.js", "app.ts", "wsgi.py", "asgi.py",
}
ENTRY_MARKERS = {
    'if __name__ == "__main__"': "Python module entry point",
    "app.listen(": "HTTP server bootstrap",
    "func main()": "Go program entry point",
    "public static void main": "Java application entry point",
    "static void main": "C# application entry point",
    "fn main()": "Rust program entry point",
    "createApp(": "Vue application bootstrap",
    "ReactDOM.createRoot": "React application bootstrap",
}


@dataclass
class ArchitectureComponentData:
    key: str
    name: str
    component_type: str
    layer: str
    description: str
    file_ids: list[str]
    files: list[tuple[str, str]]
    confidence: str = "inferred"
    evidence: dict = field(default_factory=dict)


def _path_parts(path: str) -> set[str]:
    return {part.lower() for part in PurePosixPath(path).parts[:-1]}


def classify_file(path: str, language: str | None, endpoint_file_ids: set[str], model_file_ids: set[str], file_id: str) -> str:
    lower = path.lower()
    name = PurePosixPath(lower).name
    parts = _path_parts(path)
    extension = PurePosixPath(lower).suffix

    if "test" in parts or "tests" in parts or "__tests__" in parts or name.startswith("test_") or name.endswith((".test.ts", ".test.js", ".spec.ts", ".spec.js", "_test.py")):
        return "tests"
    if file_id in model_file_ids:
        return "data_models"
    if {"migrations", "migration", "alembic", "database", "db"} & parts and any(
        token in lower for token in ("migration", "repository", "dao", "database", "db")
    ):
        return "data_access"
    if {"repositories", "repository", "dao", "repos"} & parts or name.endswith(("_repository.py", "_repo.py", "repository.ts", "repository.js", "Repository.java")):
        return "data_access"
    if file_id in endpoint_file_ids or {"routes", "route", "controllers", "controller", "api", "handlers"} & parts or name.endswith(("_controller.py", "controller.ts", "controller.js", "Controller.java", "Controller.cs", "Controller.php")):
        return "api"
    if {"auth", "authentication", "security", "middleware", "guards"} & parts or any(token in name for token in ("auth", "security", "session", "permission")):
        return "auth"
    if extension in FRONTEND_EXTENSIONS or {"components", "pages", "views", "ui", "frontend", "client"} & parts:
        return "frontend"
    if any(token in name for token in ("celery", "worker", "tasks", "jobs", "queue", "scheduler")):
        return "jobs"
    if {"workers", "jobs", "tasks", "queues"} & parts:
        return "jobs"
    if {"config", "configs", "settings", "configuration"} & parts or name in CONFIG_NAMES or name.endswith(CONFIG_SUFFIXES) or name.startswith(".env"):
        return "config"
    if {"services", "service", "usecases", "domain", "core"} & parts or name.endswith(("_service.py", "service.ts", "service.js", "Service.java", "Service.cs", "Service.php")):
        return "services"
    if {"integrations", "integration", "clients", "client", "providers", "webhooks", "external"} & parts:
        return "integrations"
    if {"utils", "util", "helpers", "helper", "common", "shared", "lib", "libs"} & parts:
        return "utilities"
    if {"models", "model", "entities", "entity", "schema", "schemas"} & parts:
        return "data_access"
    return "core"


def detect_entry_points(files, contents: dict[str, str]) -> list[dict]:
    entries: list[dict] = []
    for file in files:
        name = PurePosixPath(file.path.lower()).name
        content = contents.get(file.path, "")
        reason = None
        confidence = "inferred"
        entry_type = "application"
        if name in ENTRY_NAMES:
            reason = "Conventional entry-point filename"
            confidence = "confirmed"
        else:
            for marker, description in ENTRY_MARKERS.items():
                if marker in content:
                    reason = description
                    confidence = "confirmed"
                    break
        if reason is None and name in ("manage.py", "artisan"):
            reason = name
        if reason:
            if name in ("manage.py", "artisan", "wsgi.py", "asgi.py"):
                entry_type = "web-server"
            elif name in ("index.js", "index.ts", "app.js", "app.ts"):
                entry_type = "frontend"
            entries.append(
                {
                    "fileId": file.id,
                    "path": file.path,
                    "type": entry_type,
                    "reason": reason,
                    "confidence": confidence,
                }
            )
    entries.sort(key=lambda item: (item["confidence"] != "confirmed", item["path"]))
    return entries[:50]


def build_architecture(
    files,
    contents: dict[str, str],
    endpoint_file_ids: set[str],
    model_file_ids: set[str],
    frameworks: list[str],
) -> tuple[list[ArchitectureComponentData], list[dict], list[str]]:
    groups: dict[str, list] = {key: [] for key in COMPONENT_META}
    for file in files:
        if file.is_binary:
            continue
        category = classify_file(file.path, file.language, endpoint_file_ids, model_file_ids, file.id)
        groups[category].append(file)

    components: list[ArchitectureComponentData] = []
    for key, meta in COMPONENT_META.items():
        group = groups[key]
        if not group:
            continue
        if key == "core" and len(group) < 1:
            continue
        confidence = "inferred"
        if key == "api" and any(file.id in endpoint_file_ids for file in group):
            confidence = "confirmed"
        if key == "data_models" and any(file.id in model_file_ids for file in group):
            confidence = "confirmed"
        if key in ("tests",) and len(group) > 0:
            confidence = "confirmed"
        evidence = {"fileCount": len(group), "basis": "path and source classification"}
        if key == "api":
            evidence["basis"] = "API endpoint declarations and controller paths"
        elif key == "data_models":
            evidence["basis"] = "ORM model declarations"
        elif key == "frontend":
            evidence["basis"] = "frontend file extensions and UI directories"
        components.append(
            ArchitectureComponentData(
                key=key,
                name=meta["label"],
                component_type=meta["type"],
                layer=meta["layer"],
                description=meta["description"],
                file_ids=[file.id for file in group],
                files=[(file.id, file.path) for file in group[:200]],
                confidence=confidence,
                evidence=evidence,
            )
        )

    components.sort(key=lambda c: (-len(c.file_ids), c.name))
    entry_points = detect_entry_points(files, contents)
    patterns: list[str] = []
    types = {c.component_type for c in components}
    if {"api", "services", "data_models"} <= types or {"api", "services"} <= types:
        patterns.append("Layered request flow: API → service → data")
    if "frontend" in types and "api" in types:
        patterns.append("Separated frontend and API surfaces")
    if "data_models" in types and "data_access" in types:
        patterns.append("ORM-backed persistence layer")
    if "jobs" in types:
        patterns.append("Asynchronous/background job processing")
    if "auth" in types:
        patterns.append("Dedicated authentication module")
    if not patterns:
        patterns.append("General application structure (no dominant architectural pattern detected)")
    return components, entry_points, patterns
