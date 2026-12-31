"""Use aiosignal for an application-level order-created event."""

import asyncio
import sys
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


class OrderService:
    def __init__(self) -> None:
        self.order_created = Signal(self)

    async def create_order(self, order_id: str, *, item: str, quantity: int) -> None:
        print(f"created order {order_id}")
        await self.order_created.send(order_id, item=item, quantity=quantity)


async def main() -> None:
    service = OrderService()

    @service.order_created
    async def update_inventory(
        order_id: str, *, item: str, quantity: int
    ) -> None:
        print(f"inventory updated: {item} -{quantity} ({order_id})")

    @service.order_created
    async def notify_customer(
        order_id: str, *, item: str, quantity: int
    ) -> None:
        print(f"customer notified: {order_id} ({quantity} x {item})")

    service.order_created.freeze()
    await service.create_order("order-42", item="notebook", quantity=3)


if __name__ == "__main__":
    asyncio.run(main())
