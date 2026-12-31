"""用库存检查演示 default_error、error_value 和非空的 acc 参数。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.converters import maybe_to_result
from returns.iterables import Fold
from returns.maybe import Maybe
from returns.methods import cond
from returns.result import Result, Success


def check_stock(sku: str, stock: dict[str, int]) -> Result[str, str]:
    quantity = Maybe.from_optional(stock.get(sku))
    registered = maybe_to_result(quantity, default_error=f'{sku} 未登记')
    # 已登记的商品即使库存为 0，也会进入这一步。
    return registered.bind(
        lambda count: cond(
            Result,
            is_success=count > 0,
            success_value=sku,
            error_value=f'{sku} 缺货',
        ),
    )


if __name__ == '__main__':
    stock = {'PEN': 4, 'BOOK': 0, 'RULER': 2}
    missing = Maybe.from_optional(stock.get('BOX'))
    print('BOX 省略 default_error →', maybe_to_result(missing))

    results = []
    for sku in ('PEN', 'BOX', 'BOOK', 'RULER'):
        result = check_stock(sku, stock)
        results.append(result)
        print(f'{sku} 库存检查 → {result}')

    # 用同一批结果比较两种收集方式，再把有货商品追加到已有清单。
    complete = Fold.collect(results, acc=Success(()))
    available = Fold.collect_all(results, acc=Success(()))
    combined = Fold.collect_all(results, acc=Success(('BAG',)))
    print('要求全部有货 →', complete)
    print('只收集有货商品 →', available)
    print('追加到已有 BAG 的清单 →', combined)
