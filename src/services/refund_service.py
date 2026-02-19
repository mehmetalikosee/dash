"""Business logic for refund processing."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from src.repository.ports import OrderRecord, OrderRepositoryPort

REFUND_WINDOW_DAYS = 14


class RefundService:
    def __init__(self, repo: OrderRepositoryPort) -> None:
        self._repo = repo

    async def request_refund(self, order_id: str, reason: str) -> dict[str, str]:
        logger.info("Refund request for order {}: {}", order_id, reason)
        order = await self._repo.get_order(order_id)

        if order is None:
            return {"status": "error", "message": f"Order {order_id} not found."}

        if order.status == "refunded":
            return {"status": "error", "message": "This order has already been refunded."}

        if not self._within_refund_window(order):
            return {
                "status": "denied",
                "message": (
                    f"The {REFUND_WINDOW_DAYS}-day refund window has passed for this order. "
                    "Please contact support for exceptions."
                ),
            }

        await self._repo.update_order_status(order_id, "refund_pending")
        logger.info("Refund approved for order {}", order_id)
        return {
            "status": "approved",
            "message": (
                f"Refund for order {order_id} has been approved. "
                f"Amount ${order.total_amount:.2f} will be returned within 5-7 business days."
            ),
        }

    @staticmethod
    def _within_refund_window(order: OrderRecord) -> bool:
        if not order.created_at:
            return False
        try:
            created = datetime.fromisoformat(order.created_at)
            elapsed = (datetime.now(timezone.utc) - created).days
            return elapsed <= REFUND_WINDOW_DAYS
        except (ValueError, TypeError):
            logger.warning("Could not parse created_at for order {}", order.order_id)
            return False
