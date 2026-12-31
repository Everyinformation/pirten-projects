"""创建一棵优先级树，观察两个等权重流的调度顺序。"""

import sys
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import PriorityTree


def main():
    tree = PriorityTree()
    tree.insert_stream(stream_id=1)
    tree.insert_stream(stream_id=3)

    # 流可以被反复选中，这里只取前 6 次调度结果。
    print([next(tree) for _ in range(6)])


if __name__ == "__main__":
    main()
