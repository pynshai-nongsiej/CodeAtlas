from __future__ import annotations

from app.schemas.common import CamelModel, Citation


class SearchResult(CamelModel):
    result_type: str  # file | symbol | code | endpoint
    title: str
    subtitle: str | None = None
    file_id: str | None = None
    file_path: str | None = None
    symbol_id: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    snippet: str | None = None
    score: float | None = None
    language: str | None = None
    symbol_type: str | None = None
    match: str | None = None


class SearchResponse(CamelModel):
    query: str
    mode: str
    results: list[SearchResult]
    total: int
    took_ms: int
    semantic_available: bool
    notice: str | None = None
    suggestions: list[str] = []


class SearchSuggestion(CamelModel):
    label: str
    kind: str
    value: str


class AssistantStatus(CamelModel):
    configured: bool
    provider: str
    model: str | None = None
    base_url: str | None = None
    embeddings_configured: bool
    embedding_model: str | None = None
    embedding_count: int = 0
    message: str


class AssistantContext(CamelModel):
    file_id: str | None = None
    symbol_id: str | None = None


class ChatRequest(CamelModel):
    message: str
    conversation_id: str | None = None
    context: AssistantContext | None = None


class ChatResponse(CamelModel):
    conversation_id: str
    message_id: str
    answer: str
    citations: list[Citation]
    uncertain: bool
    provider: str | None = None
    model: str | None = None
    context_sources: list[Citation] = []
    suggested_followups: list[str] = []
    grounded: bool = True


class ConversationOut(CamelModel):
    id: str
    title: str
    created_at: object
    updated_at: object
    message_count: int = 0
    last_message: str | None = None


class ConversationMessageOut(CamelModel):
    id: str
    role: str
    content: str
    citations: list[Citation] = []
    uncertain: bool = False
    created_at: object
    provider: str | None = None
    model: str | None = None


class ConversationDetail(ConversationOut):
    messages: list[ConversationMessageOut] = []
