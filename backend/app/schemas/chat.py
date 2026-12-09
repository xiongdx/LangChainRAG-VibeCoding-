"""聊天相关 Pydantic Schemas"""

from typing import Optional
from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200, description="会话标题")


class ConversationUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200, description="新标题")
    status: Optional[str] = Field(default=None, pattern="^(active|archived)$", description="状态")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4096, description="用户问题")


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    citations: str
    token_count: int
    created_at: str | None = None
    refused: bool = False
    refusal_reason: str | None = None
    action: str = "answer"
    clarification_question: str | None = None
    missing_fields: list[str] = Field(default_factory=list)


class ConversationResponse(BaseModel):
    id: str
    title: str
    status: str
    message_count: int
    total_tokens: int
    created_at: str | None = None
    updated_at: str | None = None


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int
    size: int


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    total: int
    page: int
    size: int
