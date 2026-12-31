"""用标准库读取虚构的 CSV 库存并计算金额，再用 Jinja 生成补货单。"""

import csv
import sys
from decimal import Decimal
from io import StringIO
from pathlib import Path

INVENTORY = """name,stock,target,unit_price
蓝色中性笔,4,12,2.50
便签纸,10,10,3.00
"文件夹, A4",2,5,4.20
"""

ORDER = """文具补货单
{% for row in rows %}
{{ loop.index }}. {{ row.name }} × {{ row.quantity }} 件，小计 {{ row.subtotal|money }} 元
{% else %}
库存充足，无需补货。
{% endfor %}
合计 {{ rows|sum(attribute="subtotal")|money }} 元"""


def read_order(csv_text):
    rows = []
    for item in csv.DictReader(StringIO(csv_text, newline="")):
        quantity = int(item["target"]) - int(item["stock"])
        if quantity > 0:
            rows.append(
                {
                    "name": item["name"],
                    "quantity": quantity,
                    "subtotal": Decimal(item["unit_price"]) * quantity,
                }
            )
    return rows


if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import Environment, StrictUndefined

    env = Environment(undefined=StrictUndefined, trim_blocks=True)
    env.filters["money"] = lambda amount: f"{amount:.2f}"
    template = env.from_string(ORDER)
    order = template.render(rows=read_order(INVENTORY))

    assert "便签纸" not in order
    assert "文件夹, A4 × 3 件，小计 12.60 元" in order
    assert order.endswith("合计 32.60 元")
    print(order)
