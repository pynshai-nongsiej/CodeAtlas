from __future__ import annotations

from app.parsers.registry import registry

LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".hxx": "cpp",
    ".go": "go",
    ".php": "php",
    ".rs": "rust",
    ".cs": "csharp",
}

LANGUAGE_COLORS = {
    "python": "#6C91D8",
    "javascript": "#D6C15D",
    "typescript": "#6C91D8",
    "java": "#D49A6A",
    "c": "#9AA7B8",
    "cpp": "#C08585",
    "go": "#6FB3C8",
    "php": "#9B8BC4",
    "rust": "#C99A7B",
    "csharp": "#7FB894",
}


def detect_language(path: str, content: str | None = None) -> str | None:
    from pathlib import Path

    suffix = Path(path).suffix.lower()
    if suffix in LANGUAGE_BY_EXTENSION:
        return LANGUAGE_BY_EXTENSION[suffix]
    if content:
        first = content[:400]
        if first.startswith("#!"):
            if "python" in first:
                return "python"
            if "node" in first:
                return "javascript"
        if "<?php" in first[:20]:
            return "php"
    if Path(path).name in ("Jenkinsfile", "Dockerfile"):
        return None
    return None


def is_parseable(language: str | None) -> bool:
    return bool(language and registry.parser_for_language(language))
