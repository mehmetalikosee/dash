"""ChromaDB adapter — implements VectorStorePort for policy document retrieval."""

from __future__ import annotations

import asyncio
from typing import Any

import chromadb
from langchain_openai import OpenAIEmbeddings
from loguru import logger

from src.core.config import settings
from src.repository.ports import PolicyDocument, SearchResult, VectorStorePort


class ChromaAdapter(VectorStorePort):
    def __init__(self) -> None:
        if settings.chroma_mode == "http":
            self._client = chromadb.HttpClient(
                host=settings.chroma_host,
                port=settings.chroma_port,
            )
        else:
            self._client = chromadb.PersistentClient(
                path=settings.chroma_persist_dir,
            )

        self._collection = self._client.get_or_create_collection(
            name=settings.chroma_collection,
            metadata={"hnsw:space": "cosine"},
        )
        self._embeddings = OpenAIEmbeddings(
            model=settings.openai_embedding_model,
            openai_api_key=settings.openai_api_key,
        )

    async def _embed(self, text: str) -> list[float]:
        return await self._embeddings.aembed_query(text)

    async def similarity_search(self, query: str, k: int = 5) -> list[PolicyDocument]:
        logger.debug("ChromaDB semantic search: query={!r}, k={}", query, k)
        embedding = await self._embed(query)

        results = await asyncio.to_thread(
            self._collection.query,
            query_embeddings=[embedding],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        return self._parse_results(results)

    async def keyword_search(self, query: str, k: int = 5) -> list[PolicyDocument]:
        """Keyword search using our own embedding model (avoids ChromaDB default embedder mismatch)."""
        logger.debug("ChromaDB keyword search: query={!r}, k={}", query, k)
        embedding = await self._embed(query)
        results = await asyncio.to_thread(
            self._collection.query,
            query_embeddings=[embedding],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        return self._parse_results(results)

    async def hybrid_search(self, query: str, k: int = 5) -> SearchResult:
        """Hybrid search: merge semantic + keyword results, deduplicate, re-rank by RRF."""
        logger.info("ChromaDB hybrid search: query={!r}, k={}", query, k)

        semantic_task = self.similarity_search(query, k=k)
        keyword_task = self.keyword_search(query, k=k)
        semantic_docs, keyword_docs = await asyncio.gather(semantic_task, keyword_task)

        seen: dict[str, PolicyDocument] = {}
        for rank, doc in enumerate(semantic_docs):
            doc.score = 1.0 / (rank + 1)
            seen[doc.id] = doc

        for rank, doc in enumerate(keyword_docs):
            rrf_score = 1.0 / (rank + 1)
            if doc.id in seen:
                seen[doc.id].score += rrf_score
            else:
                doc.score = rrf_score
                seen[doc.id] = doc

        merged = sorted(seen.values(), key=lambda d: d.score, reverse=True)[:k]
        logger.info("Hybrid search returned {} documents", len(merged))
        return SearchResult(documents=merged, query=query)

    async def add_documents(self, documents: list[PolicyDocument]) -> None:
        if not documents:
            return

        texts = [d.content for d in documents]
        embeddings = await self._embeddings.aembed_documents(texts)

        await asyncio.to_thread(
            self._collection.upsert,
            ids=[d.id for d in documents],
            documents=texts,
            embeddings=embeddings,
            metadatas=[d.metadata for d in documents],
        )
        logger.info("Upserted {} documents into ChromaDB", len(documents))

    @staticmethod
    def _parse_results(raw: dict[str, Any]) -> list[PolicyDocument]:
        docs: list[PolicyDocument] = []
        if not raw.get("ids") or not raw["ids"][0]:
            return docs

        for i, doc_id in enumerate(raw["ids"][0]):
            distance = raw["distances"][0][i] if raw.get("distances") else 0.0
            docs.append(
                PolicyDocument(
                    id=doc_id,
                    content=raw["documents"][0][i] if raw.get("documents") else "",
                    metadata=raw["metadatas"][0][i] if raw.get("metadatas") else {},
                    score=1.0 - distance,
                )
            )
        return docs
