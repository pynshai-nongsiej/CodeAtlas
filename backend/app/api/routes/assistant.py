from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_repository
from app.api.serializers import symbol_ref
from app.database.session import get_db
from app.models import Conversation, ConversationMessage, RepoFile, Symbol
from app.schemas.search import (
    AssistantStatus,
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationOut,
)
from app.services.ai_service import (
    assistant_status,
    build_embeddings,
    chat as assistant_chat,
)

router = APIRouter(tags=["Assistant"])


@router.get(
    "/repositories/{repository_id}/assistant/status",
    response_model=AssistantStatus,
)
def assistant_status_endpoint(
    repository=Depends(get_repository), db: Session = Depends(get_db)
):
    return assistant_status(db, repository)


@router.post(
    "/repositories/{repository_id}/assistant/chat",
    response_model=ChatResponse,
)
async def assistant_chat_endpoint(
    payload: ChatRequest,
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="A message is required.")
    if len(message) > 8000:
        raise HTTPException(
            status_code=422, detail="Message is too long (maximum 8000 characters)."
        )
    context = payload.context
    if context and context.symbol_id:
        symbol = (
            db.query(Symbol)
            .filter(
                Symbol.id == context.symbol_id,
                Symbol.repository_id == repository.id,
            )
            .first()
        )
        if symbol is None:
            raise HTTPException(status_code=404, detail="Context symbol not found.")
    if context and context.file_id:
        file = (
            db.query(RepoFile)
            .filter(
                RepoFile.id == context.file_id,
                RepoFile.repository_id == repository.id,
            )
            .first()
        )
        if file is None:
            raise HTTPException(status_code=404, detail="Context file not found.")
    result = await assistant_chat(
        db,
        repository,
        message,
        payload.conversation_id,
        context.file_id if context else None,
        context.symbol_id if context else None,
    )
    return result


@router.get(
    "/repositories/{repository_id}/conversations",
    response_model=list[ConversationOut],
)
def list_conversations(
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
    limit: int = Query(default=30, ge=1, le=100),
):
    conversations = (
        db.query(Conversation)
        .filter(Conversation.repository_id == repository.id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .all()
    )
    payload = []
    for conversation in conversations:
        messages = (
            db.query(ConversationMessage)
            .filter(ConversationMessage.conversation_id == conversation.id)
            .order_by(ConversationMessage.created_at.desc())
            .all()
        )
        payload.append(
            {
                "id": conversation.id,
                "title": conversation.title,
                "created_at": conversation.created_at,
                "updated_at": conversation.updated_at,
                "message_count": len(messages),
                "last_message": messages[0].content[:160] if messages else None,
            }
        )
    return payload


@router.get(
    "/repositories/{repository_id}/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
def conversation_detail(
    conversation_id: str,
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
):
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.repository_id == repository.id,
        )
        .first()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.created_at)
        .all()
    )
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "message_count": len(messages),
        "last_message": messages[-1].content[:160] if messages else None,
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "citations": message.citations or [],
                "uncertain": message.uncertain,
                "created_at": message.created_at,
                "provider": message.provider,
                "model": message.model,
            }
            for message in messages
        ],
    }


@router.delete(
    "/repositories/{repository_id}/conversations/{conversation_id}",
    status_code=204,
)
def delete_conversation(
    conversation_id: str,
    repository=Depends(get_repository),
    db: Session = Depends(get_db),
):
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.repository_id == repository.id,
        )
        .first()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conversation)
    db.commit()
    return None


@router.post("/repositories/{repository_id}/embeddings")
async def build_semantic_index(
    repository=Depends(get_repository), db: Session = Depends(get_db)
):
    try:
        count, error = await build_embeddings(db, repository)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Semantic index build failed: {exc}",
        ) from exc
    if error and count == 0:
        raise HTTPException(status_code=400, detail=error)
    return {
        "embeddingCount": count,
        "message": error
        if error
        else f"Built {count} semantic chunks for this repository.",
    }
