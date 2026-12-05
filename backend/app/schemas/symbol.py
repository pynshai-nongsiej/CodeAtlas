from __future__ import annotations

from app.schemas.common import CamelModel, FileRef, SymbolRef


class SymbolOut(CamelModel):
    id: str
    name: str
    qualified_name: str
    symbol_type: str
    language: str
    file_id: str
    file_path: str | None = None
    start_line: int
    end_line: int
    signature: str | None = None
    docstring: str | None = None
    parent_symbol_id: str | None = None
    parent_name: str | None = None
    decorators: list = []
    parameters: list = []
    return_type: str | None = None
    modifiers: list = []
    bases: list = []
    confidence: str = "confirmed"


class CodeSnippet(CamelModel):
    content: str
    start_line: int
    end_line: int


class CallEdge(CamelModel):
    caller: SymbolRef | None = None
    callee: SymbolRef | None = None
    callee_name: str
    line: int
    file_path: str | None = None
    resolved: bool
    confidence: str
    strategy: str | None = None


class ReferenceOut(CamelModel):
    symbol_id: str
    caller: SymbolRef
    line: int
    file_path: str | None = None
    confidence: str


class SymbolDetail(SymbolOut):
    file_path: str | None = None
    code: CodeSnippet | None = None
    parent: SymbolRef | None = None
    children: list[SymbolRef] = []
    imports: list[dict] = []
    calls: list[CallEdge] = []
    called_by: list[CallEdge] = []
    related: list[SymbolRef] = []
    endpoint: dict | None = None
    database_model: dict | None = None


class SymbolFilterOptions(CamelModel):
    types: list[dict] = []
    languages: list[dict] = []
    total: int = 0
