"""PolicyRetriever tool — Hybrid search over ChromaDB policy documents."""

from __future__ import annotations

from langchain_core.tools import tool
from loguru import logger

from src.repository.chroma_adapter import ChromaAdapter

_adapter: ChromaAdapter | None = None


def get_chroma_adapter() -> ChromaAdapter:
    global _adapter
    if _adapter is None:
        _adapter = ChromaAdapter()
    return _adapter


@tool
async def search_policies(query: str) -> str:
    """Search the company's shipping, refund, and return policy documents.

    Use this tool when the user asks about policies, shipping times,
    return windows, refund eligibility, or any company rules.

    Args:
        query: Natural language question about policies.

    Returns:
        Relevant policy excerpts or a user-friendly error.
    """
    try:
        adapter = get_chroma_adapter()
        result = await adapter.hybrid_search(query, k=5)

        if not result.documents:
            return "No relevant policy documents found. Please try rephrasing your question."

        excerpts = []
        for i, doc in enumerate(result.documents, 1):
            source = doc.metadata.get("source", "Policy Document")
            excerpts.append(f"[{i}] ({source}) {doc.content}")

        return "\n\n".join(excerpts)

    except Exception as exc:
        logger.exception("Policy search failed for query={!r}", query)
        return (
            f"I encountered an issue searching our policy documents: {exc}. "
            "Let me try to help you with what I know, or I can connect you with a human agent."
        )
