from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


def to_camel(value: str) -> str:
    head, *tail = value.split("_")
    return head + "".join(word.capitalize() for word in tail)


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
        serialize_by_alias=True,
    )


class PageMeta(CamelModel):
    total: int
    page: int
    page_size: int
    has_next: bool


class Page(CamelModel, Generic[T]):
    items: list[T]
    meta: PageMeta


class Message(CamelModel):
    message: str


class ErrorResponse(CamelModel):
    detail: str
    code: str | None = None


class TimestampedOut(CamelModel):
    id: str
    created_at: datetime
    updated_at: datetime


class CountItem(CamelModel):
    name: str
    count: int
    percentage: float | None = None


class NamedCount(CamelModel):
    name: str
    count: int


class FileRef(CamelModel):
    id: str
    path: str
    language: str | None = None


class SymbolRef(CamelModel):
    id: str
    name: str
    qualified_name: str
    symbol_type: str
    file_id: str
    file_path: str | None = None
    start_line: int
    end_line: int


class Citation(CamelModel):
    file_id: str | None = None
    path: str
    start_line: int
    end_line: int
    symbol: str | None = None
    snippet: str | None = None


# Re-exported for route modules that need ad-hoc payloads.
JSONDict = dict[str, Any]
