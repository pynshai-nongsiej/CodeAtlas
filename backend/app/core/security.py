from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path, PurePosixPath

from fastapi import HTTPException, status

from app.core.config import settings

GIT_URL_RE = re.compile(
    r"^(https?://[^\s]+|git@[A-Za-z0-9._-]+:[A-Za-z0-9._/-]+|ssh://[^\s]+|git://[^\s]+)$"
)
GITHUB_REPO_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
DISALLOWED_URL_SCHEMES = ("file://", "ftp://", "gopher://", "data:")


class UnsafePathError(ValueError):
    pass


def validate_git_url(url: str) -> str:
    url = (url or "").strip()
    if not url or len(url) > 2048:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A valid Git repository URL is required.",
        )
    if any(url.lower().startswith(scheme) for scheme in DISALLOWED_URL_SCHEMES):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unsupported Git URL scheme.",
        )
    if "\n" in url or "\r" in url or " " in url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Git URL contains invalid characters.",
        )
    github = GITHUB_REPO_RE.match(url)
    if github:
        owner, repo = github.groups()
        return f"https://github.com/{owner}/{repo}.git"
    if not GIT_URL_RE.match(url):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Git URL must be an https, ssh or git address.",
        )
    return url


def repository_name_from_url(url: str) -> str:
    cleaned = url.rstrip("/").removesuffix(".git")
    name = re.split(r"[/:]", cleaned)[-1] or "repository"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")[:80] or "repository"


def safe_join(root: Path, relative_path: str) -> Path:
    """Resolve a repository-relative path, rejecting traversal and absolute paths."""
    if relative_path is None:
        raise UnsafePathError("Path is required")
    raw = relative_path.replace("\\", "/")
    if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        raise UnsafePathError("Absolute paths are not allowed")
    raw = raw.lstrip("/")
    if "\x00" in raw:
        raise UnsafePathError("Invalid path")
    pure = PurePosixPath(raw)
    if pure.is_absolute() or any(part == ".." for part in pure.parts):
        raise UnsafePathError("Path traversal is not allowed")
    root_resolved = root.resolve()
    candidate = (root_resolved / PurePosixPath(*pure.parts)).resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise UnsafePathError("Path escapes the repository root")
    return candidate


def ensure_safe_zip(fileobj, destination: Path) -> None:
    """Validate and extract a ZIP archive with traversal, size and symlink checks."""
    destination.mkdir(parents=True, exist_ok=True)
    try:
        archive = zipfile.ZipFile(fileobj)
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded file is not a valid ZIP archive.",
        ) from exc

    with archive:
        infos = archive.infolist()
        if not infos:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The ZIP archive is empty.",
            )
        if len(infos) > settings.max_zip_entries:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"ZIP archive contains more than {settings.max_zip_entries} entries.",
            )
        total_uncompressed = 0
        for info in infos:
            name = info.filename
            pure = PurePosixPath(name)
            if pure.is_absolute() or any(part == ".." for part in pure.parts):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="ZIP archive contains an unsafe path.",
                )
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:  # symlink
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="ZIP archive contains symbolic links, which are not supported.",
                )
            total_uncompressed += info.file_size
            if total_uncompressed > settings.max_extracted_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="ZIP archive expands beyond the allowed size.",
                )
            target = safe_join(destination, name)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, open(target, "wb") as output:
                shutil.copyfileobj(source, output, length=1024 * 1024)


def detect_repo_root(base: Path) -> Path:
    """Pick the actual project root for archives/Git clones that wrap a folder."""
    entries = [p for p in base.iterdir() if p.name not in (".DS_Store",)]
    if len(entries) == 1 and entries[0].is_dir() and not entries[0].is_symlink():
        nested = entries[0]
        nested_entries = [p for p in nested.iterdir() if p.name != ".DS_Store"]
        if nested_entries:
            return nested
    return base


def is_secret_path(path: str) -> bool:
    lowered = path.lower()
    name = lowered.rsplit("/", 1)[-1]
    if name.startswith(".env") and name not in (".env.example", ".env.sample", ".env.template"):
        return True
    return name in {
        ".npmrc",
        ".pypirc",
        "id_rsa",
        "id_ed25519",
        "credentials",
        "credentials.json",
    } or name.endswith((".pem", ".key", ".p12")) or "secrets." in name
