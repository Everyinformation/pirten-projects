"""解析模拟库存记录，按整箱计算办公用品的补货量。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 pyparsing。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyparsing as pp


def field(name, number):
    return pp.Suppress(name) + pp.Suppress("=") + number(name)


pack_size = pp.common.integer.copy().add_condition(
    lambda tokens: tokens[0] > 0, message="每箱件数必须大于 0"
)
record = (
    pp.QuotedString('"')("product")
    + field("stock", pp.common.integer)
    + field("target", pp.common.integer)
    + field("pack", pack_size)
)


def restock_plan(lines):
    plan = []
    for line_no, line in enumerate(lines, start=1):
        try:
            item = record.parse_string(line, parse_all=True)
        except pp.ParseException as exc:
            raise ValueError(f"第 {line_no} 行，第 {exc.col} 列：{exc.msg}") from exc

        shortage = item.target - item.stock
        if shortage > 0:
            # 只按整箱采购，不足一箱的部分也需要订一箱。
            boxes = (shortage + item.pack - 1) // item.pack
            plan.append((item.product, shortage, item.pack, boxes))
    return plan


def main():
    inventory = [
        '"A4 复印纸" stock=3 target=10 pack=5',
        '"文件夹" stock=12 target=12 pack=6',
        '"订书机" stock=8 target=6 pack=2',
        '"中性笔" stock=0 target=24 pack=8',
    ]
    plan = restock_plan(inventory)
    total_boxes = 0
    print("办公用品补货清单")
    for product, shortage, pack, boxes in plan:
        print(f"{product}：缺 {shortage} 件，每箱 {pack} 件，订 {boxes} 箱")
        total_boxes += boxes
    print(f"合计 {len(plan)} 种商品，共 {total_boxes} 箱")


if __name__ == "__main__":
    main()
