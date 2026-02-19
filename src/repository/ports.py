"""Ports (interfaces) for the repository layer — the hexagonal boundary."""

from __future__ import annotations

import abc
from typing import Any

from pydantic import BaseModel


class PolicyDocument(BaseModel):
    id: str
    content: str
    metadata: dict[str, Any] = {}
    score: float = 0.0


class SearchResult(BaseModel):
    documents: list[PolicyDocument]
    query: str


class OrderRecord(BaseModel):
    order_id: str
    user_id: str
    status: str
    items: list[dict[str, Any]] = []
    tracking_url: str | None = None
    estimated_delivery: str | None = None
    total_amount: float = 0.0
    created_at: str = ""


class VectorStorePort(abc.ABC):
    """Port for vector-based document retrieval."""

    @abc.abstractmethod
    async def similarity_search(self, query: str, k: int = 5) -> list[PolicyDocument]:
        ...

    @abc.abstractmethod
    async def keyword_search(self, query: str, k: int = 5) -> list[PolicyDocument]:
        ...

    @abc.abstractmethod
    async def hybrid_search(self, query: str, k: int = 5) -> SearchResult:
        ...

    @abc.abstractmethod
    async def add_documents(self, documents: list[PolicyDocument]) -> None:
        ...


class OrderRepositoryPort(abc.ABC):
    """Port for order data persistence."""

    @abc.abstractmethod
    async def get_order(self, order_id: str) -> OrderRecord | None:
        ...

    @abc.abstractmethod
    async def get_user_orders(self, user_id: str, limit: int = 10) -> list[OrderRecord]:
        ...

    @abc.abstractmethod
    async def update_order_status(self, order_id: str, status: str) -> OrderRecord | None:
        ...
