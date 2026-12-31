"""用 tomli.load 读取二进制流，将浮点数解析为 Decimal。"""

from decimal import Decimal
from io import BytesIO
from pathlib import Path
import sys

# 优先导入本仓库 src 目录中的 tomli。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli


def main():
    with BytesIO(b"price = 0.10\nquantity = 3\n") as fp:
        order = tomli.load(fp, parse_float=Decimal)

    price = order["price"]
    quantity = order["quantity"]
    total = price * quantity
    assert isinstance(price, Decimal) and price == Decimal("0.10")
    assert isinstance(quantity, int) and quantity == 3
    assert total == Decimal("0.30")

    print(order)
    print("总价", total)


if __name__ == "__main__":
    main()
