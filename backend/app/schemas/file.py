from __future__ import annotations

from app.schemas.common import CamelModel, FileRef, SymbolRef


class FileOut(CamelModel):
    id: str
    path: str
    name: str
    directory: str
    extension: str
    language: str | None = None
    size_bytes: int
    line_count: int
    is_binary: bool
    is_secret: bool
    parse_status: str
    metadata: dict = {}


class FileTreeNode(CamelModel):
    name: str
    path: str
    type: str  # directory | file
    file_id: str | None = None
    language: str | None = None
    extension: str | None = None
    size_bytes: int | None = None
    line_count: int | None = None
    children: list["FileTreeNode"] = []


class FileContent(CamelModel):
    id: str
    path: str
    language: str | None = None
    content: str
    line_count: int
    size_bytes: int
    truncated: bool
    is_binary: bool
    readme: bool = False


class FileDependencyItem(CamelModel):
    path: str
    file_id: str | None = None
    module: str | None = None
    external: bool = False
    line: int | None = None
    confidence: str = "confirmed"


class FileDetail(FileOut):
    imports: list[FileDependencyItem] = []
    imported_by: list[FileDependencyItem] = []
    symbols: list[SymbolRef] = []
    endpoint_count: int = 0
    findings: list[dict] = []
    first_lines: str | None = None


class FileTreeResponse(CamelModel):
    nodes: list[FileTreeNode]
    total_files: int
    total_directories: int
