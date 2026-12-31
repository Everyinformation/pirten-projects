"""用 flow 串联数量解析、限购校验和小计计算。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.curry import partial
from returns.pipeline import flow
from returns.pointfree import alt, bind, map_
from returns.result import Failure, Result, Success, safe


@safe(exceptions=(ValueError,))
def parse_quantity(text: str) -> int:
    return int(text)


def check_quantity(count: int, *, limit: int) -> Result[int, str]:
    if count <= 0:
        return Failure('数量必须大于 0')
    if count > limit:
        return Failure(f'每单限购 {limit} 件')
    return Success(count)


def subtotal(text: str, *, limit: int, unit_price: int) -> Result[int, str]:
    # 预先填入限购量，让 bind 的回调只接收解析后的数量。
    check = partial(check_quantity, limit=limit)
    return flow(
        text,
        parse_quantity,
        alt(lambda _: '数量必须是整数'),
        bind(check),
        map_(lambda count: count * unit_price),
    )


if __name__ == '__main__':
    cases = (
        ('3', 3, 10, Success(30)),
        ('3', 3, 8, Success(24)),
        ('3', 2, 8, Failure('每单限购 2 件')),
        ('0', 3, 8, Failure('数量必须大于 0')),
        ('abc', 3, 8, Failure('数量必须是整数')),
    )
    for text, limit, price, expected in cases:
        result = subtotal(text, limit=limit, unit_price=price)
        assert result == expected, (text, limit, price, result, expected)
        print(f'输入 {text!r}，限购 {limit} 件，单价 {price} 元 → {result}')
