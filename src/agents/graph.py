"""LangGraph state machine — full customer service cyclic graph."""

from __future__ import annotations

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from loguru import logger

from src.agents.nodes import (
    MAX_RETRIES,
    agent_node,
    escalation_node,
    rag_retriever_node,
    router_node,
    tool_executor_node,
)
from src.agents.state import AgentState
from src.core.config import settings

POLICY_INTENTS = {"policy_question"}
DIRECT_TOOL_INTENTS = {
    "product_inquiry", "order_management", "shipping_tracking",
    "payment_billing", "return_refund", "account_support",
}


def _route_after_classification(state: AgentState) -> str:
    intent = state.get("intent", "order_management")

    if state.get("needs_human_escalation"):
        return "escalate"
    if intent in POLICY_INTENTS:
        return "rag_retriever"
    return "agent"


def _should_continue_after_agent(state: AgentState) -> str:
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tool_executor"
    return END


def _route_after_tools(state: AgentState) -> str:
    last_messages = state["messages"]
    retry_count = state.get("retry_count", 0)

    has_error = any(
        hasattr(m, "content") and "error" in str(m.content).lower()
        for m in last_messages[-3:]
        if hasattr(m, "type") and m.type == "tool"
    )

    if has_error and retry_count < MAX_RETRIES:
        logger.warning("Tool error detected, retry {}", retry_count + 1)
        return "router"

    return "agent"


def _build_state_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("router", router_node)
    graph.add_node("rag_retriever", rag_retriever_node)
    graph.add_node("agent", agent_node)
    graph.add_node("tool_executor", tool_executor_node)
    graph.add_node("escalate", escalation_node)

    graph.set_entry_point("router")

    graph.add_conditional_edges(
        "router",
        _route_after_classification,
        {
            "rag_retriever": "rag_retriever",
            "agent": "agent",
            "escalate": "escalate",
        },
    )

    graph.add_edge("rag_retriever", "agent")

    graph.add_conditional_edges(
        "agent",
        _should_continue_after_agent,
        {"tool_executor": "tool_executor", END: END},
    )

    graph.add_conditional_edges(
        "tool_executor",
        _route_after_tools,
        {"router": "router", "agent": "agent"},
    )

    graph.add_edge("escalate", END)

    return graph


async def build_graph():
    graph = _build_state_graph()

    if settings.chroma_mode == "http" and settings.postgres_dsn_sync:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        checkpointer = AsyncPostgresSaver.from_conn_string(settings.postgres_dsn_sync)
        await checkpointer.setup()
        logger.info("Using PostgreSQL checkpointer")
    else:
        checkpointer = MemorySaver()
        logger.info("Using in-memory checkpointer")

    compiled = graph.compile(
        checkpointer=checkpointer,
        interrupt_before=["escalate"],
    )

    logger.info("LangGraph compiled with {} nodes", len(graph.nodes))
    return compiled
