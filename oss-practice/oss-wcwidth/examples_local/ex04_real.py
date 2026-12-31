"""用虚构的商品数据生成中英文混排的终端库存表。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


NAME_WIDTH = 16


def format_row(name, stock, price):
    if w.width(name) > NAME_WIDTH:
        # 为省略号留出空间，去掉裁剪到半个汉字时产生的占位空格。
        marker = "..."
        name = w.clip(name, 0, NAME_WIDTH - w.width(marker)).rstrip() + marker
    return " | ".join((
        w.ljust(name, NAME_WIDTH),
        w.rjust(stock, 6),
        w.rjust(price, 10),
    ))


def main():
    products = [
        ("USB-C 充电线", 128, 19.90),
        ("蓝牙耳机", 7, 249.00),
        ("HDMI 线 2m", 36, 35.50),
        ("无线机械键盘限量版 Pro", 3, 1099.00),
    ]
    header = format_row("商品名", "库存", "单价(元)")
    print(header)
    print("-" * w.width(header))
    for name, stock, price in products:
        print(format_row(name, str(stock), f"{price:.2f}"))


if __name__ == "__main__":
    main()
