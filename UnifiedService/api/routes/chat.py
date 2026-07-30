# chat api
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
import asyncpg
from langchain_openai import ChatOpenAI
from uuid import UUID
from models.request import ActionResponse, ConversationCreate, ConversationUpdate, FeedbackCreate, MessageCreate
from repositories import IngestionRepository
from api.auth import get_current_user
from api.dependencies import get_classifier_llm, get_db, get_llm, get_summarizer_llm
from services.chat.data import conversations as conversation_service
from services.chat.data import feedback as feedback_service
from services.chat.data import messages as message_service
from services.chat import orchestrator as chat_orchestrator

router = APIRouter(prefix="", tags=["Chat"])


# Conversation
@router.post("/conversations", status_code=201)
async def create_conversation(
    data: ConversationCreate,
    conn: asyncpg.Connection = Depends(get_db),
    user_id: str = Depends(get_current_user),
):
    data.user_id = user_id
    return await conversation_service.create_conversation(conn, data)


@router.get("/conversations", status_code=200)
async def list_conversations(
    conn: asyncpg.Connection = Depends(get_db),
    user_id: str = Depends(get_current_user),
):
    return await conversation_service.list_conversations(conn, user_id)


@router.get("/conversations/{conversation_id}", status_code=200)
async def get_conversation(
    conversation_id: UUID,
    conn: asyncpg.Connection = Depends(get_db),
    _: str = Depends(get_current_user),
):
    return await conversation_service.get_conversation(conn, str(conversation_id))


@router.patch("/conversations/{conversation_id}", status_code=200)
async def update_conversation(
    conversation_id: UUID,
    data: ConversationUpdate,
    conn: asyncpg.Connection = Depends(get_db),
    _: str = Depends(get_current_user),
):
    return await conversation_service.update_conversation(conn, str(conversation_id), data)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID,
    conn: asyncpg.Connection = Depends(get_db),
    _: str = Depends(get_current_user),
):
    await conversation_service.delete_conversation(conn, str(conversation_id))


# Message
@router.post("/conversations/{conversation_id}/messages", status_code=201)
async def create_message(
    request: Request,
    conversation_id: UUID,
    data: MessageCreate,
    background_tasks: BackgroundTasks,
    conn: asyncpg.Connection = Depends(get_db),
    llm: ChatOpenAI = Depends(get_llm),
    classifier_llm: ChatOpenAI = Depends(get_classifier_llm),
    summarizer_llm: ChatOpenAI = Depends(get_summarizer_llm),
    _: str = Depends(get_current_user),
):
    return await chat_orchestrator.create_message(
        conn,
        request.app.state.pool,
        str(conversation_id),
        data,
        llm,
        classifier_llm,
        summarizer_llm,
        background_tasks,
        clinic_llm=request.app.state.clinic_llm,
    )


@router.get("/conversations/{conversation_id}/messages", status_code=200)
async def list_messages(
    conversation_id: UUID,
    conn: asyncpg.Connection = Depends(get_db),
    _: str = Depends(get_current_user),
):
    return await message_service.list_messages(conn, str(conversation_id))


@router.post("/conversations/{conversation_id}/interactions", status_code=200)
async def respond_to_action(
    conversation_id: UUID,
    data: ActionResponse,
    conn: asyncpg.Connection = Depends(get_db),
    user_id: str = Depends(get_current_user),
):
    repo = IngestionRepository(conn)
    result = await repo.resolve_confirmation_action(
        data.actionId,
        str(conversation_id),
        user_id,
        data.decision,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy yêu cầu xác nhận")

    await conn.execute(
        """
        UPDATE messages
        SET metadata = jsonb_set(
            metadata,
            '{actions}',
            (
                SELECT jsonb_agg(
                    CASE
                        WHEN action->>'id' = $1::text
                        THEN jsonb_set(action, '{status}', to_jsonb($2::text))
                        ELSE action
                    END
                )
                FROM jsonb_array_elements(metadata->'actions') AS action
            )
        )
        WHERE conversation_id = $3::uuid
          AND metadata->'actions' @> jsonb_build_array(
              jsonb_build_object('id', $1::text)
          )
        """,
        data.actionId,
        result["status"],
        str(conversation_id),
    )

    content = (
        "Đã xác nhận và lưu dữ liệu sức khỏe."
        if result["status"] == "accepted"
        else "Đã bỏ qua dữ liệu sức khỏe này."
    )
    message = await message_service.create_assistant_message(
        conn,
        str(conversation_id),
        content,
    )
    return {"messages": [message]}


# Feedback
@router.post("/messages/{message_id}/feedback", status_code=201)
async def create_feedback(
    message_id: UUID,
    data: FeedbackCreate,
    conn: asyncpg.Connection = Depends(get_db),
    _: str = Depends(get_current_user),
):
    return await feedback_service.create_feedback(conn, str(message_id), data)
