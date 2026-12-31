"""导入模拟入库单，累加有效数量，并按 CSV 行号汇总校验错误。"""

import csv
import sys
from io import StringIO
from pathlib import Path
from types import ModuleType

RECEIPTS = """sku,quantity
A001,12
,-2
B002,abc
A001,3
C003,8
"""


def import_receipts(stream, stock):
    from exceptiongroup import ExceptionGroup

    rejected = []
    rows = csv.DictReader(stream)
    for row in rows:
        errors = []
        sku = (row["sku"] or "").strip()
        if not sku:
            errors.append(ValueError("商品编码不能为空"))

        try:
            quantity = int(row["quantity"] or "")
        except ValueError:
            errors.append(ValueError("数量必须是整数"))
        else:
            if quantity <= 0:
                errors.append(ValueError("数量必须大于 0"))

        if errors:
            rejected.append(ExceptionGroup(f"第 {rows.line_num} 行", errors))
            continue

        stock[sku] = stock.get(sku, 0) + quantity

    # 有效行已入库，整批读完后再一次性报告所有问题。
    if rejected:
        raise ExceptionGroup("未入库的记录", rejected)


def main():
    from exceptiongroup import ExceptionGroup

    stock = {}
    try:
        import_receipts(StringIO(RECEIPTS), stock)
    except ExceptionGroup as batch:
        print(f"{batch.message}（共 {len(batch.exceptions)} 行）")
        for row in batch.exceptions:
            reasons = "、".join(str(error) for error in row.exceptions)
            print(f"- {row.message}：{reasons}")

    print("入库后库存")
    for sku, quantity in sorted(stock.items()):
        print(f"- {sku}：{quantity} 件")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
