from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., description="用户输入问题")
    session_id: str = Field(..., description="会话ID，用于LangGraph checkpoint")
    history: list[dict[str, str]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    file_path: str | None = Field(default=None)
    image_path: str | None = Field(default=None)


class ChatResponse(BaseModel):
    session_id: str
    rewritten_query: str
    intent: str
    answer: str
    hallucination_report: dict[str, Any] | None = None
    retrieval_context: str | None = None
    error: str | None = None
