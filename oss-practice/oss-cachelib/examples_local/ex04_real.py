"""用 SimpleCache 缓存商品页的库存查询结果。"""

import sys
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


class Inventory:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = stock.copy()  # 用字典模拟库存表
        self.cache = SimpleCache(default_timeout=60)
        self.table_reads = 0

    def get_stock(self, sku: str) -> int:
        key = f"stock:{sku}"
        quantity = self.cache.get(key)
        # 库存为 0 也算命中。
        if quantity is None:
            quantity = self.stock[sku]
            self.table_reads += 1
            self.cache.set(key, quantity)
        return quantity

    def update_stock(self, sku: str, quantity: int) -> None:
        self.stock[sku] = quantity
        self.cache.delete(f"stock:{sku}")


def main() -> None:
    sku = "tea-50g"
    inventory = Inventory({sku: 12})

    def show_product() -> None:
        quantity = inventory.get_stock(sku)
        print(f"绿茶 50g 剩余 {quantity} 件，累计读取库存表 {inventory.table_reads} 次")

    show_product()
    show_product()
    print("商品售罄，更新库存并删除对应缓存")
    inventory.update_stock(sku, 0)
    show_product()
    show_product()


if __name__ == "__main__":
    main()
