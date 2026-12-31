"""用 join 的两个默认值参数核对商品目录和库存表。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import join


def main():
    catalog = ["PEN", "RULER"]
    inventory = ["pen", "TAPE"]

    def match(**options):
        # 忽略商品编码的大小写，结果仍保留两侧的原始写法。
        return list(join(str.casefold, catalog, str.casefold, inventory, **options))

    inner = match()
    # 参数名指明用 None 填补哪一侧的空缺。
    left = match(right_default=None)
    right = match(left_default=None)
    full = match(left_default=None, right_default=None)

    assert inner == [("PEN", "pen")]
    assert left == [("PEN", "pen"), ("RULER", None)]
    assert right == [("PEN", "pen"), (None, "TAPE")]
    assert full == [("PEN", "pen"), (None, "TAPE"), ("RULER", None)]

    print("内连接（默认）", inner)
    print("左外连接（保留全部目录编码）", left)
    print("右外连接（保留全部库存编码）", right)
    print("全外连接（保留双方全部编码）", full)


if __name__ == "__main__":
    main()
