"""汇总模拟订单的实收金额，用 -v 查看逐单处理过程。"""

import argparse
import logging
import sys
from decimal import Decimal
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verboselogs


# 模拟导出的订单明细，每行包含订单号、付款状态和金额（元）。
ORDERS = [
    ("A001", "已付款", "19.90"),
    ("A002", "待付款", "12.00"),
    ("A001", "已付款", "19.90"),
    ("A003", "已付款", "35.50"),
]


def summarize(orders, logger):
    counted = set()
    total = Decimal("0.00")
    for order_id, status, amount in orders:
        if status != "已付款":
            logger.verbose("跳过订单 %s（%s）", order_id, status)
            continue
        if order_id in counted:
            logger.notice("跳过重复订单 %s", order_id)
            continue
        counted.add(order_id)
        total += Decimal(amount)
        logger.verbose("计入订单 %s，金额 %s 元", order_id, amount)
    return len(counted), total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="显示逐单处理过程")
    args = parser.parse_args()

    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    logger = verboselogs.VerboseLogger("demo.sales")
    logger.setLevel(verboselogs.VERBOSE if args.verbose else logging.INFO)

    count, total = summarize(ORDERS, logger)
    logger.success("共计入 %d 笔订单，实收 %s 元", count, total)


if __name__ == "__main__":
    main()
