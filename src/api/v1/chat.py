"""v1 Chat endpoint — bridges HTTP to the LangGraph agent."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.messages import HumanMessage
from loguru import logger

from src.api.v1.schemas import ChatRequest, ChatResponse
from src.core.security import verify_api_key

router = APIRouter(prefix="/v1", tags=["chat"])

_compiled_graph = None


async def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        from src.agents.graph import build_graph

        _compiled_graph = await build_graph()
    return _compiled_graph


@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    _api_key: str = Depends(verify_api_key),
) -> ChatResponse:
    session_id = req.session_id or str(uuid.uuid4())

    logger.info(
        "Chat request: user_id={}, session_id={}, msg_len={}",
        req.user_id,
        session_id,
        len(req.message),
    )

    try:
        graph = await get_graph()

        config = {"configurable": {"thread_id": session_id}}
        input_state = {
            "messages": [HumanMessage(content=req.message)],
            "user_id": req.user_id,
            "current_order": None,
            "needs_human_escalation": False,
            "intent": None,
            "retry_count": 0,
        }

        result = await graph.ainvoke(input_state, config=config)

        reply = ""
        for msg in reversed(result["messages"]):
            if msg.type == "ai" and msg.content:
                reply = msg.content
                break

        if result.get("needs_human_escalation") and not reply:
            reply = (
                "I understand this is important to you. I'm connecting you with a "
                "human support specialist who can better assist. Your conversation "
                "history will be shared so you won't need to repeat yourself. "
                "Please hold for a moment."
            )

        if not reply:
            reply = "I'm sorry, I couldn't generate a response. Please try again."

        return ChatResponse(
            reply=reply,
            session_id=session_id,
            needs_human_escalation=result.get("needs_human_escalation", False),
            intent=result.get("intent"),
        )

    except Exception as exc:
        logger.exception("Chat endpoint failed for session {}", session_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent processing error: {exc}",
        ) from exc
