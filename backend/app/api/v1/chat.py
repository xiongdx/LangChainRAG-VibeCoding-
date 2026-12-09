"""问答 API — 会话管理 + 流式问答"""

import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.models.user import User
from app.models.conversation import Conversation
from app.models.message import Message
from app.schemas.chat import (
    ConversationCreate, ConversationUpdate, AskRequest,
    ConversationResponse, ConversationListResponse,
    MessageResponse, MessageListResponse,
)
from app.dependencies import get_current_user

router = APIRouter()


def _conv_to_response(conv: Conversation) -> ConversationResponse:
    return ConversationResponse(
        id=conv.id,
        title=conv.title,
        status=conv.status,
        message_count=conv.message_count,
        total_tokens=conv.total_tokens,
        created_at=conv.created_at.isoformat() if conv.created_at else None,
        updated_at=conv.updated_at.isoformat() if conv.updated_at else None,
    )


def _msg_to_response(msg: Message) -> MessageResponse:
    try:
        metadata = json.loads(msg.metadata_json or "{}")
        if not isinstance(metadata, dict):
            metadata = {}
    except (TypeError, ValueError):
        metadata = {}
    return MessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        citations=msg.citations,
        token_count=msg.token_count,
        created_at=msg.created_at.isoformat() if msg.created_at else None,
        refused=metadata.get("refused") is True,
        refusal_reason=metadata.get("refusal_reason") if metadata.get("refused") is True else None,
        action=metadata.get("action") or ("refuse" if metadata.get("refused") is True else "answer"),
        clarification_question=metadata.get("clarification_question"),
        missing_fields=metadata.get("missing_fields") or [],
    )


# ==================== 会话管理 ====================

@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    status_filter: str = Query("active", alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的会话列表"""
    query = (
        select(Conversation)
        .where(Conversation.user_id == current_user.id, Conversation.status == status_filter)
    )
    count_query = (
        select(func.count(Conversation.id))
        .where(Conversation.user_id == current_user.id, Conversation.status == status_filter)
    )

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * size
    query = query.order_by(Conversation.updated_at.desc()).offset(offset).limit(size)
    result = await db.execute(query)
    convs = result.scalars().all()

    return ConversationListResponse(
        items=[_conv_to_response(c) for c in convs],
        total=total,
        page=page,
        size=size,
    )


@router.post("/conversations", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    req: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建新会话"""
    conv = Conversation(
        user_id=current_user.id,
        title=req.title or "新对话",
    )
    db.add(conv)
    await db.flush()
    return _conv_to_response(conv)


@router.patch("/conversations/{conv_id}", response_model=ConversationResponse)
async def update_conversation(
    conv_id: str,
    req: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新会话 (重命名/归档)"""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == current_user.id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    if req.title is not None:
        conv.title = req.title
    if req.status is not None:
        conv.status = req.status

    return _conv_to_response(conv)


@router.delete("/conversations/{conv_id}")
async def delete_conversation(
    conv_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除会话"""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == current_user.id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    await db.delete(conv)
    return {"message": "会话已删除"}


@router.get("/conversations/{conv_id}/messages", response_model=MessageListResponse)
async def get_messages(
    conv_id: str,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取会话历史消息"""
    # 验证会话归属
    conv_result = await db.execute(
        select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == current_user.id)
    )
    if not conv_result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    # 消息总数
    count_result = await db.execute(
        select(func.count(Message.id)).where(Message.conversation_id == conv_id)
    )
    total = count_result.scalar() or 0

    # 分页
    offset = (page - 1) * size
    msg_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at.asc())
        .offset(offset)
        .limit(size)
    )
    messages = msg_result.scalars().all()

    return MessageListResponse(
        items=[_msg_to_response(m) for m in messages],
        total=total,
        page=page,
        size=size,
    )


# ==================== 流式问答 ====================

@router.post("/conversations/{conv_id}/ask")
async def ask_question(
    conv_id: str,
    req: AskRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """核心: RAG 流式问答 (SSE)"""

    # 验证会话归属
    conv_result = await db.execute(
        select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == current_user.id)
    )
    conv = conv_result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在")

    # 保存用户消息
    user_msg = Message(
        conversation_id=conv_id,
        role="user",
        content=req.question,
        token_count=len(req.question),
    )
    db.add(user_msg)

    # 更新会话信息
    if conv.message_count == 0:
        conv.title = req.question[:30] + ("..." if len(req.question) > 30 else "")
    conv.message_count = (conv.message_count or 0) + 1

    # 加载历史消息 (最近6条用于上下文)
    history_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at.desc())
        .limit(6)
    )
    history_messages = []
    for msg in reversed(history_result.scalars().all()):
        try:
            message_metadata = json.loads(msg.metadata_json or "{}")
            if not isinstance(message_metadata, dict):
                message_metadata = {}
        except (TypeError, ValueError):
            message_metadata = {}
        history_messages.append({
            "role": msg.role,
            "content": msg.content,
            "action": message_metadata.get("action"),
        })

    # SSE 流式生成
    from app.agent.rag_chain import retrieve_and_generate

    async def generate():
        import time
        start_time = time.time()

        answer_tokens = []
        citations_list = []
        metadata_info = {}

        try:
            async for event_type, event_data in retrieve_and_generate(
                question=req.question,
                conversation_id=conv_id,
                history_messages=history_messages,
            ):
                if event_type == "token":
                    answer_tokens.append(event_data["token"])
                    yield f"event: token\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"

                elif event_type == "citation":
                    citations_list.append(event_data)
                    yield f"event: citation\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"

                elif event_type == "metadata":
                    metadata_info = event_data
                    elapsed = int((time.time() - start_time) * 1000)
                    metadata_info["latency_ms"] = elapsed
                    yield f"event: metadata\ndata: {json.dumps(metadata_info, ensure_ascii=False)}\n\n"

                elif event_type == "done":
                    full_answer = event_data.get("answer", "".join(answer_tokens))

                    # 保存 AI 回答到数据库
                    assistant_msg = Message(
                        conversation_id=conv_id,
                        role="assistant",
                        content=full_answer,
                        citations=json.dumps(citations_list, ensure_ascii=False),
                        token_count=len(full_answer),
                        metadata_json=json.dumps(metadata_info, ensure_ascii=False),
                    )
                    db.add(assistant_msg)
                    await db.flush()  # 触发生成 ID
                    conv.total_tokens = (conv.total_tokens or 0) + len(full_answer)

                    done_data = json.dumps({
                        "message_id": str(assistant_msg.id),
                        "total_tokens": len(full_answer),
                        "conversation_id": conv_id,
                        "action": event_data.get("action", metadata_info.get("action", "answer")),
                        "refused": bool(event_data.get("refused", metadata_info.get("refused", False))),
                        "refusal_reason": event_data.get(
                            "refusal_reason",
                            metadata_info.get("refusal_reason"),
                        ),
                        "clarification_question": event_data.get(
                            "clarification_question",
                            metadata_info.get("clarification_question"),
                        ),
                        "missing_fields": event_data.get(
                            "missing_fields",
                            metadata_info.get("missing_fields", []),
                        ),
                    }, ensure_ascii=False)
                    yield f"event: done\ndata: {done_data}\n\n"

                elif event_type == "error":
                    yield f"event: error\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"

        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'message': f'系统错误: {str(e)}'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
