"""用 csv 和 io 读取模拟库存，用 verboselogs 记录盘点结果。"""

import csv
import io
import logging
import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


INVENTORY = """商品,库存
铅笔,12
橡皮,3
直尺,待核实
笔记本,0
"""
RESTOCK_THRESHOLD = 5


def check_inventory(stream, logger):
    rows = csv.DictReader(stream)
    total = skipped = 0
    for row in rows:
        product = row["商品"]
        try:
            quantity = int(row["库存"] or "")
            if quantity < 0:
                raise ValueError("库存不能为负数")
        except ValueError:
            logger.warning("第 %d 行：%s的库存无效，已跳过", rows.line_num, product)
            skipped += 1
            continue

        total += quantity
        logger.verbose("%s库存 %d 件", product, quantity)
        if quantity < RESTOCK_THRESHOLD:
            logger.notice("%s需要补货", product)
    return total, skipped


def main():
    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    logger = verboselogs.VerboseLogger("demo.inventory")
    logger.setLevel(verboselogs.VERBOSE)

    with io.StringIO(INVENTORY, newline="") as stream:
        total, skipped = check_inventory(stream, logger)
    logger.success("盘点完成，有效库存共 %d 件，跳过 %d 行", total, skipped)


if __name__ == "__main__":
    main()
