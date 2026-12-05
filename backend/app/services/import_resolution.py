from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

PY_STDLIB = {
    "os", "sys", "re", "json", "typing", "pathlib", "datetime", "collections",
    "itertools", "functools", "math", "time", "uuid", "hashlib", "logging",
    "subprocess", "threading", "asyncio", "dataclasses", "enum", "abc",
    "io", "csv", "sqlite3", "unittest", "http", "urllib", "email", "base64",
    "random", "shutil", "tempfile", "glob", "contextlib", "traceback",
}
JS_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json", ".vue", ".svelte")
GO_STDLIB = {
    "fmt", "os", "io", "net", "http", "time", "strings", "strconv", "context",
    "errors", "sync", "sort", "math", "encoding", "bytes", "bufio", "log",
    "path", "reflect", "regexp", "runtime", "database", "testing", "flag",
    "crypto", "hash", "html", "mime", "unicode", "compress", "archive",
}
RUST_STDLIB = {"std", "core", "alloc", "proc_macro", "test"}


@dataclass
class FileRow:
    id: str
    path: str
    language: str | None
    package: str | None = None


@dataclass
class ImportRow:
    id: str
    file_id: str
    module: str
    is_relative: bool
    names: list[str]
    line: int


@dataclass
class Resolution:
    resolved_file_id: str | None
    is_external: bool
    strategy: str  # exact | suffix | relative | package | unresolved | external


class ImportResolver:
    def __init__(self, files: list[FileRow], root: str | None = None):
        self.files = {f.id: f for f in files}
        self.by_path = {f.path: f for f in files}
        self.paths = sorted(f.path for f in files)
        self.by_language = {}
        for file in files:
            self.by_language.setdefault(file.language or "", []).append(file)
        self.package_files: dict[str, list[FileRow]] = {}
        for file in files:
            if file.package:
                self.package_files.setdefault(file.package.lower(), []).append(file)
        self.go_module = self._read_go_module(root)

    @staticmethod
    def _read_go_module(root: str | None) -> str | None:
        if not root:
            return None
        try:
            from pathlib import Path

            content = (Path(root) / "go.mod").read_text(errors="replace")[:5000]
        except OSError:
            return None
        for line in content.splitlines():
            line = line.strip()
            if line.startswith("module "):
                return line.split(None, 1)[1].strip()
        return None

    def resolve(self, importer: FileRow, record: ImportRow) -> Resolution:
        language = importer.language or ""
        module = (record.module or "").strip()
        if not module:
            return Resolution(None, False, "unresolved")
        if language == "python":
            return self._resolve_python(importer, module, record)
        if language in ("javascript", "typescript"):
            return self._resolve_js(importer, module)
        if language == "java":
            return self._resolve_java(module)
        if language in ("c", "cpp"):
            return self._resolve_c(importer, module, record)
        if language == "go":
            return self._resolve_go(module)
        if language == "php":
            return self._resolve_php(importer, module, record)
        if language == "rust":
            return self._resolve_rust(importer, module)
        if language == "csharp":
            return self._resolve_csharp(module)
        return Resolution(None, False, "unresolved")

    # -- Python -----------------------------------------------------------
    def _resolve_python(self, importer: FileRow, module: str, record: ImportRow) -> Resolution:
        base_dir = str(PurePosixPath(importer.path).parent)
        if base_dir == ".":
            base_dir = ""
        if module.startswith("."):
            dots = len(module) - len(module.lstrip("."))
            rest = module.lstrip(".").replace(".", "/")
            parts = base_dir.split("/") if base_dir else []
            for _ in range(max(0, dots - 1)):
                if parts:
                    parts.pop()
            target = "/".join(parts + ([rest] if rest else []))
            candidates = [target + ".py", f"{target}/__init__.py"] if target else []
            resolved = self._first_existing(candidates)
            if resolved:
                return Resolution(resolved.id, False, "relative")
            # from . import models -> resolve imported names as modules
            for name in record.names:
                sub = f"{target}/{name}" if target else name
                match = self._first_existing([f"{sub}.py", f"{sub}/__init__.py"])
                if match:
                    return Resolution(match.id, False, "relative")
            return Resolution(None, False, "unresolved")

        module_path = module.replace(".", "/")
        candidates = [f"{module_path}.py", f"{module_path}/__init__.py"]
        resolved = self._first_existing(candidates)
        if resolved:
            if resolved.path.endswith("__init__.py"):
                for name in record.names:
                    sub = f"{module_path}/{name}"
                    match = self._first_existing([f"{sub}.py", f"{sub}/__init__.py"])
                    if match:
                        return Resolution(match.id, False, "exact")
            return Resolution(resolved.id, False, "exact")
        for name in record.names:
            sub = f"{module_path}/{name}"
            match = self._first_existing([f"{sub}.py", f"{sub}/__init__.py"])
            if match:
                return Resolution(match.id, False, "exact")
        suffix = self._suffix_match([f"{module_path}.py", f"{module_path}/__init__.py"])
        if suffix:
            return Resolution(suffix.id, False, "suffix")
        root_parts = module.split(".")
        if root_parts and root_parts[0] in PY_STDLIB:
            return Resolution(None, True, "external")
        if self._package_has_module(module):
            return Resolution(None, True, "external")
        return Resolution(None, False, "unresolved")

    # -- JavaScript / TypeScript -----------------------------------------
    def _resolve_js(self, importer: FileRow, module: str) -> Resolution:
        if not module.startswith("."):
            if module.startswith(("@/", "~/", "src/")):
                relative = module.lstrip("@~")
                relative = relative.lstrip("/")
                candidates = self._js_candidates("", relative)
                match = self._first_existing(candidates) or self._suffix_match(candidates)
                return Resolution(match.id, False, "suffix") if match else Resolution(None, False, "unresolved")
            return Resolution(None, True, "external")
        base_dir = str(PurePosixPath(importer.path).parent)
        if base_dir == ".":
            base_dir = ""
        normalized = self._normalize_relative(base_dir, module)
        candidates = self._js_candidates("", normalized)
        match = self._first_existing(candidates)
        if match:
            return Resolution(match.id, False, "relative")
        # TypeScript NodeNext style: './x.js' -> './x.ts'
        for extension in (".js", ".jsx", ".mjs", ".cjs"):
            if normalized.endswith(extension):
                base = normalized[: -len(extension)]
                match = self._first_existing(self._js_candidates("", base))
                if match:
                    return Resolution(match.id, False, "relative")
        return Resolution(None, False, "unresolved")

    def _js_candidates(self, _unused: str, base: str) -> list[str]:
        candidates = [base]
        candidates.extend(base + extension for extension in JS_EXTENSIONS)
        candidates.extend(f"{base}/index{extension}" for extension in JS_EXTENSIONS)
        if base.endswith("/"):
            candidates.extend(f"{base}index{extension}" for extension in JS_EXTENSIONS)
        return candidates

    # -- Java -------------------------------------------------------------
    def _resolve_java(self, module: str) -> Resolution:
        if module.startswith(("java.", "javax.", "jakarta.", "sun.", "com.sun.")):
            return Resolution(None, True, "external")
        module = module.rstrip(".*").rstrip(".")
        path = module.replace(".", "/") + ".java"
        exact = self.by_path.get(path)
        if exact:
            return Resolution(exact.id, False, "exact")
        match = self._suffix_match([path])
        if match:
            return Resolution(match.id, False, "suffix")
        return Resolution(None, False, "unresolved")

    # -- C / C++ ----------------------------------------------------------
    def _resolve_c(self, importer: FileRow, module: str, record: ImportRow) -> Resolution:
        base_dir = str(PurePosixPath(importer.path).parent)
        if base_dir == ".":
            base_dir = ""
        normalized = self._normalize_relative(base_dir, module)
        match = self.by_path.get(normalized) or self.by_path.get(module)
        if match:
            return Resolution(match.id, False, "relative")
        match = self._suffix_match([module, normalized])
        if match:
            return Resolution(match.id, False, "suffix")
        if record.is_relative:
            return Resolution(None, False, "unresolved")
        return Resolution(None, True, "external")

    # -- Go ---------------------------------------------------------------
    def _resolve_go(self, module: str) -> Resolution:
        module = module.strip()
        is_local = bool(self.go_module and (module == self.go_module or module.startswith(self.go_module + "/")))
        if is_local:
            relative = module[len(self.go_module) :].lstrip("/") if self.go_module else module
            directory = relative
            candidates = [f for f in self.paths if f.startswith(directory + "/") and f.endswith(".go")] if directory else [f for f in self.paths if f.endswith(".go")]
            if candidates:
                return Resolution(self.by_path[sorted(candidates)[0]].id, False, "package")
        first = module.split("/")[0]
        if first in GO_STDLIB and "/" not in module:
            return Resolution(None, True, "external")
        if self.go_module and first == self.go_module.split("/")[0]:
            return Resolution(None, False, "unresolved")
        return Resolution(None, True, "external")

    # -- PHP --------------------------------------------------------------
    def _resolve_php(self, importer: FileRow, module: str, record: ImportRow) -> Resolution:
        base_dir = str(PurePosixPath(importer.path).parent)
        if base_dir == ".":
            base_dir = ""
        if module.startswith((".", "/")):
            normalized = self._normalize_relative(base_dir, module.lstrip("/"))
            match = self._first_existing([normalized, normalized + ".php"])
            return Resolution(match.id, False, "relative") if match else Resolution(None, False, "unresolved")
        path = module.lstrip("\\").replace("\\", "/") + ".php"
        exact = self.by_path.get(path)
        if exact:
            return Resolution(exact.id, False, "exact")
        lowered = path.lower()
        for candidate in self.paths:
            if candidate.lower() == lowered or candidate.lower().endswith("/" + lowered):
                return Resolution(self.by_path[candidate].id, False, "suffix")
        last = module.rsplit("\\", 1)[-1]
        matches = [
            f for f in self.files.values()
            if f.path.endswith("/" + last + ".php") or f.path == last + ".php"
        ]
        if len(matches) == 1:
            return Resolution(matches[0].id, False, "suffix")
        return Resolution(None, False, "unresolved")

    # -- Rust -------------------------------------------------------------
    def _resolve_rust(self, importer: FileRow, module: str) -> Resolution:
        parts = module.split("::")
        if not parts:
            return Resolution(None, False, "unresolved")
        if parts[0] in RUST_STDLIB:
            return Resolution(None, True, "external")
        base_dir = str(PurePosixPath(importer.path).parent)
        if base_dir == ".":
            base_dir = ""
        if module.startswith("mod::"):
            name = parts[-1]
            candidates = [
                f"{base_dir}/{name}.rs" if base_dir else f"{name}.rs",
                f"{base_dir}/{name}/mod.rs" if base_dir else f"{name}/mod.rs",
            ]
            match = self._first_existing(candidates)
            return Resolution(match.id, False, "relative") if match else Resolution(None, False, "unresolved")
        if parts[0] == "crate":
            path = "/".join(parts[1:])
            candidates = [
                f"src/{path}.rs",
                f"src/{path}/mod.rs",
                f"{path}.rs",
                f"{path}/mod.rs",
            ]
            match = self._first_existing(candidates) or self._suffix_match(candidates)
            return Resolution(match.id, False, "suffix") if match else Resolution(None, False, "unresolved")
        if parts[0] in ("super", "self"):
            relative = self._normalize_relative(base_dir, "/".join(parts[1:]))
            candidates = [f"{relative}.rs", f"{relative}/mod.rs"]
            match = self._first_existing(candidates)
            return Resolution(match.id, False, "relative") if match else Resolution(None, False, "unresolved")
        # Workspace-local modules by suffix, else external crate.
        path = "/".join(parts)
        candidates = [f"src/{path}.rs", f"src/{path}/mod.rs", f"{path}.rs", f"{path}/mod.rs"]
        match = self._first_existing(candidates)
        return Resolution(match.id, False, "suffix") if match else Resolution(None, True, "external")

    # -- C# ---------------------------------------------------------------
    def _resolve_csharp(self, module: str) -> Resolution:
        lowered = module.lower()
        if lowered.startswith(("system", "microsoft", "newtonsoft", "grpc")):
            return Resolution(None, True, "external")
        files = self.package_files.get(lowered)
        if files:
            return Resolution(sorted(files, key=lambda f: f.path)[0].id, False, "package")
        # Namespace prefix match: using App.Models matches namespace App.Models.User
        for package, package_files in self.package_files.items():
            if package.startswith(lowered + "."):
                return Resolution(sorted(package_files, key=lambda f: f.path)[0].id, False, "package")
        last = module.rsplit(".", 1)[-1]
        matches = [f for f in self.files.values() if PurePosixPath(f.path).stem == last and (f.language == "csharp")]
        if len(matches) == 1:
            return Resolution(matches[0].id, False, "suffix")
        return Resolution(None, False, "unresolved")

    # -- Helpers ----------------------------------------------------------
    def _first_existing(self, candidates: list[str]) -> FileRow | None:
        for candidate in candidates:
            candidate = candidate.strip()
            if not candidate:
                continue
            if candidate in self.by_path:
                return self.by_path[candidate]
        return None

    def _suffix_match(self, candidates: list[str]) -> FileRow | None:
        for candidate in candidates:
            candidate = candidate.strip().lstrip("/")
            if not candidate:
                continue
            matches = [path for path in self.paths if path.endswith("/" + candidate)]
            if len(matches) == 1:
                return self.by_path[matches[0]]
            if len(matches) > 1:
                shortest = sorted(matches, key=len)[0]
                return self.by_path[shortest]
        return None

    def _package_has_module(self, module: str) -> bool:
        top = module.split(".")[0]
        for path in self.paths:
            if path.startswith(top + "/") or path == top:
                return False
        return True

    @staticmethod
    def _normalize_relative(base_dir: str, module: str) -> str:
        parts = base_dir.split("/") if base_dir else []
        for part in module.replace("\\", "/").split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                if parts:
                    parts.pop()
            else:
                parts.append(part)
        return "/".join(parts)


def build_dependency_edges(resolutions: dict[str, Resolution]):
    """Group import resolutions into per-file dependency edges."""
    from collections import defaultdict

    grouped: dict[tuple, dict] = defaultdict(lambda: {"count": 0, "imports": [], "external": False})
    return grouped
