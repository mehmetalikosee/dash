"""Agent state definitions for the LangGraph workflow."""

from __future__ import annotations

from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str
    current_order: dict[str, Any] | None
    needs_human_escalation: bool
    intent: str | None
    retry_count: int
