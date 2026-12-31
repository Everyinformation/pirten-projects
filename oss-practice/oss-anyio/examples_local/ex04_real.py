from __future__ import annotations

import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio

# 模拟咖啡店已付款订单，每笔包含销售渠道和实收金额（元）。
Order = tuple[str, Decimal]
ORDERS: list[Order] = [
    ("堂食", Decimal("18.50")),
    ("外带", Decimal("12.00")),
    ("堂食", Decimal("24.00")),
    ("外带", Decimal("15.80")),
]


async def send_orders(sender: anyio.abc.ObjectSendStream[Order]) -> None:
    async with sender:
        for order in ORDERS:
            await sender.send(order)


async def print_report(receiver: anyio.abc.ObjectReceiveStream[Order]) -> None:
    totals: defaultdict[str, Decimal] = defaultdict(Decimal)
    count = 0
    async with receiver:
        async for channel, amount in receiver:
            totals[channel] += amount
            count += 1

    for channel, subtotal in totals.items():
        print(f"{channel}实收 {subtotal:.2f} 元")

    print(f"共 {count} 笔订单，合计 {sum(totals.values()):.2f} 元")


async def main() -> None:
    sender, receiver = anyio.create_memory_object_stream[Order](max_buffer_size=2)
    async with anyio.create_task_group() as tg:
        tg.start_soon(send_orders, sender)
        tg.start_soon(print_report, receiver)


if __name__ == "__main__":
    anyio.run(main)
