"""用 Requests、csv 和 decimal 从离线报价单计算文具补货预算。"""

import csv
import sys
from decimal import Decimal
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import requests

QUOTE_CSV = """商品,数量,单价
铅笔,12,0.80
橡皮,6,1.30
"""


def print_budget(response):
    response.raise_for_status()
    # 小块读取时，一个汉字的 UTF-8 字节可能分布在两块中。
    lines = response.iter_lines(chunk_size=8, decode_unicode=True)
    total = Decimal("0.00")
    for row in csv.DictReader(lines):
        quantity = int(row["数量"])
        price = Decimal(row["单价"])
        subtotal = price * quantity
        print(f"{row['商品']}  {quantity} 件 × {price:.2f} 元 = {subtotal:.2f} 元")
        total += subtotal
    print(f"补货预算合计 {total:.2f} 元")


def main():
    # 用内存中的虚构报价单模拟 CSV 响应，不发起请求。
    with BytesIO(QUOTE_CSV.encode("utf-8")) as stream:
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Type"] = "text/csv; charset=utf-8"
        response.encoding = requests.utils.get_encoding_from_headers(response.headers)
        response.raw = stream
        print_budget(response)


if __name__ == "__main__":
    main()
