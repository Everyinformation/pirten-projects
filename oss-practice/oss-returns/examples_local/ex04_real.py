"""批量审核虚构订单，按商品目录计价，分别列出通过与拒绝的订单。"""

import sys
from csv import DictReader
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import NamedTuple

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.context import ReaderResult
from returns.methods import partition
from returns.result import Failure, Result, Success, safe


class Product(NamedTuple):
    price: Decimal
    limit: int

    def subtotal(self, count: int) -> Result[Decimal, str]:
        if count <= 0:
            return Failure('数量必须大于 0')
        if count > self.limit:
            return Failure(f'每单限购 {self.limit} 件')
        return Success(self.price * count)


Catalog = dict[str, Product]
Receipt = tuple[str, Decimal]


@safe(exceptions=(ValueError,))
def parse_quantity(text: str) -> int:
    return int(text)


def review_order(
    order_id: str,
    sku: str,
    quantity: str,
) -> ReaderResult[Receipt, str, Catalog]:
    def calculate(catalog: Catalog) -> Result[Decimal, str]:
        product = catalog.get(sku)
        if product is None:
            return Failure(f'未知商品 {sku}')
        return (
            parse_quantity(quantity)
            .alt(lambda _: '数量必须是整数')
            .bind(product.subtotal)
        )

    # 成功和失败都带上订单号，方便分组后核对原始记录。
    return (
        ReaderResult(calculate)
        .map(lambda amount: (order_id, amount))
        .alt(lambda reason: f'{order_id}  {reason}')
    )


def review_batch(
    csv_text: str,
    catalog: Catalog,
) -> tuple[list[Receipt], list[str]]:
    # 行末缺少数量时补空字符串，交由 parse_quantity 统一处理。
    rows = DictReader(StringIO(csv_text), restval='')
    return partition(
        review_order(row['order_id'], row['sku'], row['quantity'])(catalog)
        for row in rows
    )


if __name__ == '__main__':
    catalog = {
        'PEN': Product(Decimal('2.50'), limit=10),
        'BOOK': Product(Decimal('12.80'), limit=3),
    }
    orders = """order_id,sku,quantity
D01,PEN,4
D02,BOOK,5
D03,PEN,两支
D04,BOOK,3
D05,BOX,1
D06,PEN,0
"""
    accepted, rejected = review_batch(orders, catalog)
    total = sum((amount for _, amount in accepted), Decimal('0.00'))

    print(f'通过 {len(accepted)} 单，合计 {total:.2f} 元')
    for order_id, amount in accepted:
        print(f'  {order_id}  {amount:.2f} 元')
    print(f'拒绝 {len(rejected)} 单')
    for error in rejected:
        print(f'  {error}')
