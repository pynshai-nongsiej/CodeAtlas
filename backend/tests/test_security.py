from __future__ import annotations

import zipfile
from io import BytesIO

import pytest
from fastapi import HTTPException

from app.core.security import (
    UnsafePathError,
    ensure_safe_zip,
    repository_name_from_url,
    safe_join,
    validate_git_url,
)


def test_safe_join_allows_nested_paths(tmp_path):
    target = safe_join(tmp_path, "src/app/main.py")
    assert str(target).startswith(str(tmp_path.resolve()))


@pytest.mark.parametrize(
    "path", ["../outside.py", "src/../../outside.py", "/etc/passwd", "src\\..\\..\\x"]
)
def test_safe_join_rejects_traversal(tmp_path, path):
    with pytest.raises(UnsafePathError):
        safe_join(tmp_path, path)


def test_repository_name_from_url():
    assert repository_name_from_url("https://github.com/owner/project.git") == "project"
    assert repository_name_from_url("git@github.com:owner/repo.git") == "repo"


def test_validate_git_url_normalizes_github():
    assert (
        validate_git_url("https://github.com/owner/repo")
        == "https://github.com/owner/repo.git"
    )


def test_validate_git_url_rejects_unsafe_schemes():
    with pytest.raises(HTTPException):
        validate_git_url("file:///etc/passwd")


def _zip_bytes(entries: dict[str, str]) -> BytesIO:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    buffer.seek(0)
    return buffer


def test_zip_extraction_accepts_safe_archive(tmp_path):
    ensure_safe_zip(_zip_bytes({"project/main.py": "print('ok')"}), tmp_path)
    assert (tmp_path / "project" / "main.py").exists()


def test_zip_extraction_rejects_traversal(tmp_path):
    with pytest.raises(HTTPException):
        ensure_safe_zip(_zip_bytes({"../escape.py": "bad"}), tmp_path)
    assert not (tmp_path.parent / "escape.py").exists()


def test_zip_extraction_rejects_invalid_archive(tmp_path):
    buffer = BytesIO(b"not a zip")
    with pytest.raises(HTTPException):
        ensure_safe_zip(buffer, tmp_path)
