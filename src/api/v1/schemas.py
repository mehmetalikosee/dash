"""Request / response schemas for the v1 chat API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4096)
    user_id: str = Field(..., min_length=1, max_length=128)
    session_id: str | None = Field(
        default=None,
        description="Optional session ID for conversation continuity",
    )


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    needs_human_escalation: bool = False
    intent: str | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"
