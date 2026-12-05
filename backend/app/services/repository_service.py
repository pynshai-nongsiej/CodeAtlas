from __future__ import annotations

import fnmatch
import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.logging import logging
from app.core.security import (
    detect_repo_root,
    ensure_safe_zip,
    is_secret_path,
    repository_name_from_url,
    safe_join,
    validate_git_url,
)
from app.parsers.language_detection import detect_language

logger = logging.getLogger(__name__)

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".svgz", ".tiff",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".mp4", ".mov", ".avi",
    ".zip", ".gz", ".tar", ".bz2", ".7z", ".rar", ".pdf", ".exe", ".dll", ".so",
    ".dylib", ".class", ".jar", ".war", ".pyc", ".pyo", ".o", ".a", ".obj",
    ".db", ".sqlite", ".sqlite3", ".bin", ".dat", ".wasm", ".lockb", ".DS_Store",
}
IGNORE_FILE_NAMES = {".DS_Store", "Thumbs.db"}
MAX_INDEXED_TEXT_BYTES = 512 * 1024


@dataclass
class DiscoveredFile:
    path: str
    name: str
    directory: str
    extension: str
    size_bytes: int
    language: str | None
    is_binary: bool
    line_count: int
    content_hash: str | None
    content: str | None
    truncated: bool = False


@dataclass
class DiscoveryResult:
    files: list[DiscoveredFile]
    directory_count: int
    excluded_count: int
    secret_count: int
    symlink_count: int
    truncated: bool
    warnings: list[str]


def _is_excluded_dir(name: str, custom_patterns: list[str]) -> bool:
    if name in settings.excluded_dirs:
        return True
    return any(fnmatch.fnmatch(name.lower(), pattern.lower()) for pattern in custom_patterns)


def _matches_pattern(relative_path: str, patterns: list[str]) -> bool:
    lower = relative_path.lower()
    for pattern in patterns:
        pattern = pattern.strip().lower()
        if not pattern:
            continue
        if fnmatch.fnmatch(lower, pattern) or fnmatch.fnmatch(lower, f"*/{pattern}"):
            return True
        if "/" not in pattern and any(part == pattern for part in lower.split("/")):
            return True
    return False


def discover_files(
    root: Path,
    custom_patterns: list[str] | None = None,
    max_files: int | None = None,
) -> DiscoveryResult:
    root = root.resolve()
    custom_patterns = [p for p in (custom_patterns or []) if p.strip()]
    files: list[DiscoveredFile] = []
    directories: set[str] = set()
    excluded = 0
    secrets = 0
    symlinks = 0
    truncated = False
    warnings: list[str] = []
    limit = max_files or settings.max_files

    for current, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        relative_dir = os.path.relpath(current_path, root)
        relative_dir = "" if relative_dir == "." else relative_dir.replace(os.sep, "/")
        kept_dirs = []
        for dirname in sorted(dirnames):
            full = current_path / dirname
            rel = f"{relative_dir}/{dirname}".lstrip("/")
            if full.is_symlink():
                symlinks += 1
                continue
            if _is_excluded_dir(dirname, custom_patterns) or _matches_pattern(rel, custom_patterns):
                excluded += 1
                continue
            kept_dirs.append(dirname)
            directories.add(rel)
        dirnames[:] = kept_dirs
        for filename in sorted(filenames):
            if len(files) >= limit:
                truncated = True
                warnings.append(
                    f"File limit of {limit} reached; remaining files were not indexed."
                )
                break
            full = current_path / filename
            if filename in IGNORE_FILE_NAMES:
                continue
            relative = f"{relative_dir}/{filename}".lstrip("/")
            if _matches_pattern(relative, custom_patterns):
                excluded += 1
                continue
            try:
                link_info = full.lstat()
            except OSError:
                continue
            if stat.S_ISLNK(link_info.st_mode):
                symlinks += 1
                continue
            if not stat.S_ISREG(link_info.st_mode):
                continue
            if is_secret_path(relative):
                secrets += 1
                continue
            try:
                size = full.stat().st_size
            except OSError:
                continue
            if size == 0:
                files.append(
                    DiscoveredFile(
                        path=relative,
                        name=filename,
                        directory=relative_dir,
                        extension=Path(filename).suffix.lower(),
                        size_bytes=0,
                        language=detect_language(relative),
                        is_binary=False,
                        line_count=0,
                        content_hash=hashlib.sha256(b"").hexdigest(),
                        content="",
                    )
                )
                continue
            is_binary = Path(filename).suffix.lower() in BINARY_EXTENSIONS
            content: str | None = None
            content_hash = None
            line_count = 0
            file_truncated = False
            try:
                with open(full, "rb") as handle:
                    head = handle.read(8192)
                    if b"\x00" in head:
                        is_binary = True
                    if not is_binary and size <= MAX_INDEXED_TEXT_BYTES:
                        handle.seek(0)
                        raw = handle.read()
                        content_hash = hashlib.sha256(raw).hexdigest()
                        content = raw.decode("utf-8", errors="replace")
                        line_count = content.count("\n") + (1 if content else 0)
                    elif not is_binary:
                        handle.seek(0)
                        raw = handle.read(min(size, MAX_INDEXED_TEXT_BYTES))
                        content_hash = hashlib.sha256(raw).hexdigest()
                        content = raw.decode("utf-8", errors="replace")
                        line_count = content.count("\n") + (1 if content else 0)
                        file_truncated = size > MAX_INDEXED_TEXT_BYTES
            except OSError as exc:
                warnings.append(f"Could not read {relative}: {exc}")
                continue
            language = detect_language(relative, content)
            files.append(
                DiscoveredFile(
                    path=relative,
                    name=filename,
                    directory=relative_dir,
                    extension=Path(filename).suffix.lower(),
                    size_bytes=size,
                    language=language,
                    is_binary=is_binary,
                    line_count=line_count,
                    content_hash=content_hash,
                    content=content if not is_binary else None,
                    truncated=file_truncated,
                )
            )
        if truncated:
            break

    if secrets:
        warnings.append(
            f"{secrets} potential secret/credential file(s) were excluded from indexing."
        )
    if symlinks:
        warnings.append(f"{symlinks} symbolic link(s) were skipped for safety.")
    return DiscoveryResult(
        files=files,
        directory_count=len(directories),
        excluded_count=excluded,
        secret_count=secrets,
        symlink_count=symlinks,
        truncated=truncated,
        warnings=warnings,
    )


def _copy_ignore(_directory: str, names: list[str]) -> set[str]:
    ignored = set()
    for name in names:
        if name in settings.excluded_dirs or name == ".git" or is_secret_path(name):
            ignored.add(name)
        elif name in IGNORE_FILE_NAMES:
            ignored.add(name)
    return ignored


def copy_local_repository(source: Path, destination: Path) -> None:
    if not settings.allow_local_import:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local directory import is disabled by server policy.",
        )
    source = source.expanduser()
    try:
        source = source.resolve(strict=True)
    except (OSError, FileNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Local path does not exist or is not accessible: {exc}",
        ) from exc
    if not source.is_dir():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Local path must be a directory.",
        )
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            source,
            destination,
            ignore=_copy_ignore,
            symlinks=False,
            ignore_dangling_symlinks=True,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied while copying the local repository.",
        ) from exc
    except shutil.Error as exc:
        logger.warning("Partial local copy: %s", exc)
    if not any(destination.iterdir()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected directory is empty or contains only excluded files.",
        )


def clone_git_repository(url: str, destination: Path) -> dict:
    validated = validate_git_url(url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "true",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }
    temp_home = tempfile.mkdtemp(prefix="codeatlas-git-home-")
    env["HOME"] = temp_home
    command = [
        "git",
        "-c",
        "core.hooksPath=" + os.devnull,
        "-c",
        "protocol.ext.allow=never",
        "-c",
        "credential.helper=",
        "clone",
        "--depth",
        "1",
        "--single-branch",
        "--no-tags",
        validated,
        str(destination),
    ]
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=settings.git_clone_timeout_seconds,
            env=env,
            check=False,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Git is not installed on the server.",
        ) from exc
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail="Git clone timed out. The repository may be too large or unreachable.",
        ) from exc
    finally:
        shutil.rmtree(temp_home, ignore_errors=True)

    if completed.returncode != 0:
        shutil.rmtree(destination, ignore_errors=True)
        stderr = (completed.stderr or "").strip().splitlines()
        message = stderr[-1] if stderr else "Could not clone repository."
        if "Authentication failed" in message or "could not read Username" in message:
            detail = "The repository is private or requires authentication. Only public repositories are supported."
        elif "not found" in message.lower():
            detail = "Repository not found or not accessible."
        else:
            detail = f"Git clone failed: {message[:300]}"
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)

    branch = None
    try:
        branch_result = subprocess.run(
            ["git", "-C", str(destination), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        if branch_result.returncode == 0:
            branch = branch_result.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        branch = None
    finally:
        shutil.rmtree(destination / ".git", ignore_errors=True)

    if not any(p for p in destination.iterdir() if p.name != ".git"):
        shutil.rmtree(destination, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The repository is empty.",
        )
    return {
        "url": validated,
        "branch": branch,
        "clone_seconds": round(time.monotonic() - started, 2),
    }


def import_zip(fileobj, filename: str, repository_id: str, destination: Path) -> Path:
    if not filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only .zip archives are supported.",
        )
    ensure_safe_zip(fileobj, destination)
    extracted = detect_repo_root(destination)
    if not any(extracted.iterdir()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The ZIP archive does not contain any files.",
        )
    return extracted


def remove_repository_storage(storage_path: str) -> None:
    try:
        path = Path(storage_path).resolve()
        base = settings.repositories_dir.resolve()
        if path == base or base not in path.parents:
            logger.warning("Refusing to delete storage path outside repository root: %s", path)
            return
        shutil.rmtree(path, ignore_errors=True)
        parent = path.parent
        if parent.exists() and not any(parent.iterdir()):
            parent.rmdir()
    except OSError as exc:
        logger.warning("Could not remove repository storage: %s", exc)


def normalize_repository_name(value: str) -> str:
    clean = "".join(ch if ch.isalnum() or ch in "-_. " else "-" for ch in value).strip()
    return clean[:160] or "repository"


def read_repository_file(storage_path: str, relative_path: str, max_bytes: int | None = None) -> tuple[str, bool, int, int]:
    root = Path(storage_path)
    target = safe_join(root, relative_path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    if target.is_symlink():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Symbolic links are not readable.")
    size = target.stat().st_size
    limit = max_bytes or 600_000
    with open(target, "rb") as handle:
        raw = handle.read(limit + 1)
    truncated = len(raw) > limit
    raw = raw[:limit]
    if b"\x00" in raw[:8192]:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Binary files cannot be previewed.",
        )
    content = raw.decode("utf-8", errors="replace")
    line_count = content.count("\n") + (1 if content else 0)
    return content, truncated, size, line_count


def repository_storage_root(repository_id: str) -> Path:
    return settings.repositories_dir / repository_id / "source"


__all__ = [
    "DiscoveredFile",
    "DiscoveryResult",
    "discover_files",
    "copy_local_repository",
    "clone_git_repository",
    "import_zip",
    "remove_repository_storage",
    "normalize_repository_name",
    "read_repository_file",
    "repository_storage_root",
    "repository_name_from_url",
]
