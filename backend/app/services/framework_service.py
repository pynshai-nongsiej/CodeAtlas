from __future__ import annotations

import json
import re
from pathlib import Path

from app.services.repository_service import DiscoveredFile

FRAMEWORK_RULES: list[dict] = [
    # Python
    {"name": "FastAPI", "category": "Backend", "manifests": ["requirements.txt", "pyproject.toml", "Pipfile"], "tokens": ["fastapi"]},
    {"name": "Flask", "category": "Backend", "manifests": ["requirements.txt", "pyproject.toml", "Pipfile"], "tokens": ["flask"]},
    {"name": "Django", "category": "Backend", "manifests": ["requirements.txt", "pyproject.toml", "Pipfile", "manage.py"], "tokens": ["django", "django=="]},
    {"name": "SQLAlchemy", "category": "Data", "manifests": ["requirements.txt", "pyproject.toml", "Pipfile"], "tokens": ["sqlalchemy"]},
    {"name": "Alembic", "category": "Data", "manifests": ["alembic.ini"], "tokens": []},
    {"name": "Celery", "category": "Jobs", "manifests": ["requirements.txt", "pyproject.toml"], "tokens": ["celery"]},
    {"name": "Pydantic", "category": "Backend", "manifests": ["requirements.txt", "pyproject.toml"], "tokens": ["pydantic"]},
    {"name": "Pytest", "category": "Testing", "manifests": ["requirements.txt", "pyproject.toml", "pytest.ini"], "tokens": ["pytest"]},
    # JavaScript / TypeScript
    {"name": "React", "category": "Frontend", "manifests": ["package.json"], "tokens": ["react"]},
    {"name": "Next.js", "category": "Full stack", "manifests": ["package.json", "next.config.js", "next.config.mjs", "next.config.ts"], "tokens": ["next"]},
    {"name": "Vue", "category": "Frontend", "manifests": ["package.json"], "tokens": ["vue"]},
    {"name": "Nuxt", "category": "Full stack", "manifests": ["package.json"], "tokens": ["nuxt"]},
    {"name": "Svelte", "category": "Frontend", "manifests": ["package.json"], "tokens": ["svelte"]},
    {"name": "Express", "category": "Backend", "manifests": ["package.json"], "tokens": ["express"]},
    {"name": "NestJS", "category": "Backend", "manifests": ["package.json"], "tokens": ["@nestjs/core"]},
    {"name": "Fastify", "category": "Backend", "manifests": ["package.json"], "tokens": ["fastify"]},
    {"name": "Vite", "category": "Tooling", "manifests": ["vite.config.ts", "vite.config.js", "package.json"], "tokens": ["vite"]},
    {"name": "Tailwind CSS", "category": "Frontend", "manifests": ["tailwind.config.js", "tailwind.config.ts", "package.json"], "tokens": ["tailwindcss"]},
    {"name": "Prisma", "category": "Data", "manifests": ["prisma/schema.prisma", "package.json"], "tokens": ["@prisma/client", "prisma"]},
    {"name": "TypeORM", "category": "Data", "manifests": ["package.json"], "tokens": ["typeorm"]},
    {"name": "Sequelize", "category": "Data", "manifests": ["package.json"], "tokens": ["sequelize"]},
    {"name": "Jest", "category": "Testing", "manifests": ["package.json"], "tokens": ["jest"]},
    {"name": "Vitest", "category": "Testing", "manifests": ["package.json"], "tokens": ["vitest"]},
    {"name": "React Router", "category": "Frontend", "manifests": ["package.json"], "tokens": ["react-router-dom", "react-router"]},
    {"name": "React Flow", "category": "Frontend", "manifests": ["package.json"], "tokens": ["reactflow", "@xyflow/react"]},
    {"name": "TanStack Query", "category": "Frontend", "manifests": ["package.json"], "tokens": ["@tanstack/react-query"]},
    # Java
    {"name": "Spring Boot", "category": "Backend", "manifests": ["pom.xml", "build.gradle", "build.gradle.kts"], "tokens": ["spring-boot", "org.springframework.boot"]},
    {"name": "Hibernate", "category": "Data", "manifests": ["pom.xml", "build.gradle"], "tokens": ["hibernate"]},
    # PHP
    {"name": "Laravel", "category": "Backend", "manifests": ["composer.json", "artisan"], "tokens": ["laravel/framework"]},
    {"name": "Symfony", "category": "Backend", "manifests": ["composer.json"], "tokens": ["symfony/framework-bundle"]},
    # Go
    {"name": "Gin", "category": "Backend", "manifests": ["go.mod"], "tokens": ["gin-gonic/gin"]},
    {"name": "Echo", "category": "Backend", "manifests": ["go.mod"], "tokens": ["labstack/echo"]},
    {"name": "Fiber", "category": "Backend", "manifests": ["go.mod"], "tokens": ["gofiber/fiber"]},
    # Rust
    {"name": "Axum", "category": "Backend", "manifests": ["Cargo.toml"], "tokens": ["axum"]},
    {"name": "Actix Web", "category": "Backend", "manifests": ["Cargo.toml"], "tokens": ["actix-web"]},
    {"name": "Rocket", "category": "Backend", "manifests": ["Cargo.toml"], "tokens": ["rocket"]},
    # C#
    {"name": "ASP.NET Core", "category": "Backend", "manifests": ["*.csproj", "Program.cs"], "tokens": ["Microsoft.AspNetCore", "Microsoft.NET.Sdk.Web"]},
    {"name": "Entity Framework", "category": "Data", "manifests": ["*.csproj"], "tokens": ["EntityFrameworkCore", "Microsoft.EntityFrameworkCore"]},
]


def _manifest_text(files: list[DiscoveredFile]) -> dict[str, str]:
    result: dict[str, str] = {}
    for file in files:
        if file.content is None:
            continue
        name = file.name
        if name in {
            "requirements.txt",
            "pyproject.toml",
            "Pipfile",
            "package.json",
            "go.mod",
            "Cargo.toml",
            "composer.json",
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
            "next.config.js",
            "next.config.mjs",
            "next.config.ts",
            "vite.config.ts",
            "vite.config.js",
            "tailwind.config.js",
            "tailwind.config.ts",
            "alembic.ini",
            "artisan",
            "manage.py",
            "Program.cs",
        } or name.endswith(".csproj") or file.path.endswith("prisma/schema.prisma"):
            result[file.path] = file.content[:200_000]
            result.setdefault(name, file.content[:200_000])
    return result


def detect_frameworks(files: list[DiscoveredFile], root: Path) -> tuple[list[str], list[dict]]:
    manifests = _manifest_text(files)
    all_paths = {f.path for f in files}
    detected: dict[str, dict] = {}

    package_names: set[str] = set()
    package_json = manifests.get("package.json")
    if package_json:
        try:
            parsed = json.loads(package_json)
            for section in ("dependencies", "devDependencies", "peerDependencies"):
                package_names.update((parsed.get(section) or {}).keys())
        except (json.JSONDecodeError, AttributeError):
            pass

    for rule in FRAMEWORK_RULES:
        evidence: list[str] = []
        matched_token = None
        for manifest in rule["manifests"]:
            if manifest.startswith("*"):
                pattern = manifest[1:]
                if any(path.endswith(pattern) for path in all_paths):
                    evidence.append(f"found {pattern} project file")
                continue
            if manifest in all_paths or manifest in manifests:
                text = " ".join(
                    value.lower() for key, value in manifests.items() if key.endswith(manifest) or key == manifest
                )
                for token in rule["tokens"]:
                    token_l = token.lower()
                    if token_l in package_names or token_l in text:
                        matched_token = token
                        evidence.append(f"declared in {manifest}")
                        break
                if matched_token:
                    break
                if not rule["tokens"]:
                    evidence.append(f"found {manifest}")
                    break
        if evidence:
            detected[rule["name"]] = {
                "name": rule["name"],
                "category": rule["category"],
                "evidence": evidence,
                "matched": matched_token,
                "confidence": "confirmed" if matched_token else "inferred",
            }

    # Framework-specific structural evidence.
    structural = {
        "Django": any(p.endswith("settings.py") for p in all_paths) and any(p.endswith("urls.py") for p in all_paths),
        "FastAPI": any("FastAPI(" in (f.content or "") for f in files if f.language == "python"),
        "Express": any(".listen(" in (f.content or "") and "express" in (f.content or "") for f in files if f.language in ("javascript", "typescript")),
        "Prisma": "prisma/schema.prisma" in all_paths,
        "Laravel": "app/Http/Controllers" in {p.rsplit("/", 2)[0] for p in all_paths if "/" in p},
    }
    for name, found in structural.items():
        if found and name not in detected:
            detected[name] = {
                "name": name,
                "category": next((r["category"] for r in FRAMEWORK_RULES if r["name"] == name), "Other"),
                "evidence": ["detected from project structure and source patterns"],
                "matched": None,
                "confidence": "inferred",
            }
        elif found:
            detected[name]["confidence"] = "confirmed"

    ordered = sorted(detected.values(), key=lambda item: (item["category"], item["name"]))
    return [item["name"] for item in ordered], ordered
