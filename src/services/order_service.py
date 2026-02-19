"""Business logic for order operations — decoupled from transport layer."""

from __future__ import annotations

from loguru import logger

from src.repository.ports import OrderRecord, OrderRepositoryPort


class OrderService:
    def __init__(self, repo: OrderRepositoryPort) -> None:
        self._repo = repo

    async def check_order_status(self, order_id: str) -> OrderRecord | None:
        logger.info("Checking order status for {}", order_id)
        return await self._repo.get_order(order_id)

    async def get_user_orders(self, user_id: str, limit: int = 10) -> list[OrderRecord]:
        logger.info("Fetching orders for user {}", user_id)
        return await self._repo.get_user_orders(user_id, limit=limit)

    async def cancel_order(self, order_id: str) -> OrderRecord | None:
        order = await self._repo.get_order(order_id)
        if order is None:
            return None

        if order.status in ("shipped", "delivered", "cancelled"):
            logger.warning(
                "Cannot cancel order {} — current status: {}", order_id, order.status
            )
            return order

        return await self._repo.update_order_status(order_id, "cancelled")
