"""比较按整词截断时 save_order 对结果的影响。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


if __name__ == "__main__":
    title = "Python Programming Tips"
    for save_order in (False, True):
        result = slugify(title, max_length=11, word_boundary=True, save_order=save_order)
        print(f"save_order={save_order} -> {result}")
