"""把虚构的 JSON Lines 订单按日期汇总，单独报告无效行。"""

import json
import sys
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.methods import partition
from returns.pipeline import pipe
from returns.pointfree import alt, bind
from returns.result import Failure, Result, safe


@safe(exceptions=(ValueError, InvalidOperation))
def decode(line: str) -> object:
    # JSON 整数和小数都直接解析为 Decimal，避免经过浮点数。
    return json.loads(line, parse_int=Decimal, parse_float=Decimal)


def validate(row: object) -> Result[tuple[date, Decimal], str]:
    if not isinstance(row, dict):
        return Failure('订单应为 JSON 对象')
    day, amount = row.get('date'), row.get('amount')
    if not isinstance(day, str):
        return Failure('缺少日期或日期类型错误')
    if not isinstance(amount, Decimal) or amount <= 0:
        return Failure('金额必须是正数')
    if amount.as_tuple().exponent < -2:
        return Failure('金额最多保留两位小数')
    return (
        safe(date.fromisoformat)(day)
        .alt(lambda _: '日期无效')
        .map(lambda parsed: (parsed, amount))
    )


parse_order = pipe(decode, alt(lambda _: 'JSON 解析失败'), bind(validate))


def summarize(lines: Iterable[str]) -> tuple[dict[date, Decimal], list[str]]:
    orders, errors = partition(
        parse_order(line).alt(lambda reason: f'第 {number} 行  {reason}')
        for number, line in enumerate(lines, start=1)
    )
    totals = defaultdict(Decimal)
    for day, amount in orders:
        totals[day] += amount
    return dict(totals), errors


if __name__ == '__main__':
    sample = [
        '{"date":"2024-03-01","amount":12}',
        '{"date":"2024-02-29","amount":0.10}',
        '{"date":"2024-02-30","amount":9.99}',
        '{"date":"2024-03-01","amount":-5}',
        '{"date":"2024-03-01","amount":}',
        '{"date":"2024-02-29","amount":0.20}',
    ]
    totals, errors = summarize(sample)
    for day, total in sorted(totals.items()):
        print(f'{day}  {total:.2f} 元')
    for error in errors:
        print(error)
