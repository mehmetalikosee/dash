"""Database adapter — SQLite for local dev, PostgreSQL for production."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger
from sqlalchemy import Column, DateTime, Float, String, Text, select, update
from sqlalchemy import JSON
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.core.config import settings
from src.repository.ports import OrderRecord, OrderRepositoryPort


class Base(DeclarativeBase):
    pass


class OrderTable(Base):
    __tablename__ = "orders"

    order_id = Column(String(64), primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="pending")
    items = Column(JSON, default=list)
    tracking_url = Column(Text, nullable=True)
    estimated_delivery = Column(String(32), nullable=True)
    total_amount = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class PostgresAdapter(OrderRepositoryPort):
    def __init__(self) -> None:
        self._engine = create_async_engine(
            settings.database_url,
            echo=not settings.is_production,
        )
        self._session_factory = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def init_tables(self) -> None:
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized")

    async def get_order(self, order_id: str) -> OrderRecord | None:
        async with self._session_factory() as session:
            stmt = select(OrderTable).where(OrderTable.order_id == order_id)
            result = await session.execute(stmt)
            row = result.scalar_one_or_none()
            return self._to_record(row) if row else None

    async def get_user_orders(self, user_id: str, limit: int = 10) -> list[OrderRecord]:
        async with self._session_factory() as session:
            stmt = (
                select(OrderTable)
                .where(OrderTable.user_id == user_id)
                .order_by(OrderTable.created_at.desc())
                .limit(limit)
            )
            result = await session.execute(stmt)
            return [self._to_record(row) for row in result.scalars().all()]

    async def update_order_status(self, order_id: str, status: str) -> OrderRecord | None:
        async with self._session_factory() as session:
            row = await session.get(OrderTable, order_id)
            if row is None:
                return None
            row.status = status
            await session.commit()
            await session.refresh(row)
            return self._to_record(row)

    @staticmethod
    def _to_record(row: OrderTable) -> OrderRecord:
        return OrderRecord(
            order_id=row.order_id,
            user_id=row.user_id,
            status=row.status,
            items=row.items or [],
            tracking_url=row.tracking_url,
            estimated_delivery=row.estimated_delivery,
            total_amount=row.total_amount,
            created_at=str(row.created_at) if row.created_at else "",
        )

    async def close(self) -> None:
        await self._engine.dispose()
