"""把库存 CSV 转成使用下划线字段名的 JSON。"""

import csv
import io
import json
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


def inventory_to_json(csv_text: str) -> str:
    """统一表头格式，将库存量转为整数，保留商品编码的前导零。"""
    rows = csv.DictReader(io.StringIO(csv_text))
    items = []
    for row in rows:
        item = {inflection.underscore(key): value for key, value in row.items()}
        item["stock_count"] = int(item["stock_count"])
        items.append(item)
    return json.dumps(items, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    inventory = """ProductCode,productName,stock-count
001,陶瓷杯,12
002,"笔记本, A5",0
"""
    print(inventory_to_json(inventory))
