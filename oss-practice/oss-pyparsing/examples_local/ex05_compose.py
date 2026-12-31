"""解析模拟采购记录，用 datetime 计算到货日期，再输出 JSON。"""

import json
import sys
from datetime import timedelta
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


order_date = pp.common.iso8601_date.copy().set_parse_action(pp.common.convert_to_date())
order = (
    pp.QuotedString('"')("product")
    + order_date("ordered")
    + pp.Suppress("+")
    + pp.common.integer("days")
    + pp.Suppress("d")
)


def delivery_info(text):
    item = order.parse_string(text, parse_all=True)
    arrival = item.ordered + timedelta(days=item.days)
    return {
        "商品": item.product,
        "下单日期": item.ordered.isoformat(),
        "运输天数": item.days,
        "预计到货日期": arrival.isoformat(),
    }


def main():
    orders = [
        '"A4 复印纸" 2027-12-30 +3d',
        '"中性笔" 2028-02-28 +2d',
    ]
    deliveries = [delivery_info(text) for text in orders]
    print(json.dumps(deliveries, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
