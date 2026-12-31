"""对比 reprioritize 的普通依赖和独占依赖。"""

import sys
from itertools import islice
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import PriorityTree


def demonstrate(exclusive):
    tree = PriorityTree()
    tree.insert_stream(1)
    tree.insert_stream(3, depends_on=1)
    tree.insert_stream(5, depends_on=1)
    tree.insert_stream(7)

    # 将流 7 移到流 1 下，阻塞流 1 以观察子流的调度顺序。
    tree.reprioritize(7, depends_on=1, exclusive=exclusive)
    tree.block(1)
    print(f"exclusive={exclusive}")
    print("流 7 可发送时", list(islice(tree, 6)))
    tree.block(7)
    print("流 7 阻塞后", list(islice(tree, 4)))


if __name__ == "__main__":
    demonstrate(exclusive=False)
    demonstrate(exclusive=True)
