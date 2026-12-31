"""用 Maybe 处理缺省数量，用 Result 校验数量并计算小计。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.io import impure
from returns.maybe import Maybe
from returns.result import Failure, Result, Success


def check_quantity(quantity: int) -> Result[int, str]:
    if quantity <= 0:
        return Failure('数量必须大于 0')
    return Success(quantity)


@impure
def show_order(raw: int | None) -> None:
    quantity = Maybe.from_optional(raw)
    # 缺省时买 1 件，每件 10 元。只有校验成功才计算小计。
    checked = check_quantity(quantity.value_or(1))
    subtotal = checked.map(lambda count: count * 10)
    print(f'数量 {quantity} → 小计 {subtotal}')


if __name__ == '__main__':
    for value in (3, None, 0):
        show_order(value)
