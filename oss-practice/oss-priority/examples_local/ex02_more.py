"""观察父流的阻塞状态和子流权重如何影响调度。"""

import sys
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import PriorityTree


def main():
    tree = PriorityTree()
    tree.insert_stream(stream_id=1)
    tree.insert_stream(stream_id=3, depends_on=1, weight=32)
    tree.insert_stream(stream_id=5, depends_on=1, weight=16)

    print("父流可发送时", [next(tree) for _ in range(3)])

    tree.block(1)
    print("父流阻塞时", [next(tree) for _ in range(6)])

    tree.unblock(1)
    print("父流恢复后", [next(tree) for _ in range(3)])


if __name__ == "__main__":
    main()
